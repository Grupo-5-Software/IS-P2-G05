from io import BytesIO

import pandas as pd
import pytest

from src.acceso_datos.lectorCSV import LectorCSV
from conftest import CABECERA, T0, T1


def test_lectura_y_asociacion(muestra):
    datos = LectorCSV().leer(muestra, None)
    assert list(datos.columns) == ["ttc_id", "ttc_name", "time", "ttc_channel", "estado",
                                  "voltageReceiver1", "voltageReceiver2"]
    assert len(datos) == 2
    assert datos["ttc_id"].tolist() == ["7", "7"]
    assert datos["ttc_name"].tolist() == ["4", "4"]
    assert datos["estado"].tolist() == [1, 0]
    assert datos["ttc_channel"].tolist() == ["a", "b"]
    assert datos["voltageReceiver1"].tolist() == [1.776, 0.1]
    assert datos["voltageReceiver2"].tolist() == [1.588, 0.2]


def test_fechas_con_y_sin_fracciones(muestra):
    datos = LectorCSV().leer(muestra, None)
    assert datos["time"].tolist() == [pd.Timestamp(T0), pd.Timestamp(T1)]
    assert str(datos["time"].dt.tz) == "UTC"


def test_offset_equivalente(crear_csv, filas):
    filas[1] = ("voltageReceiver1", "2025-04-05T00:00:48.840+02:00", "a", "7", "4", 1.776)
    datos = LectorCSV().leer(crear_csv(filas), None)
    assert len(datos) == 2
    assert datos.iloc[0]["voltageReceiver1"] == 1.776


def test_dos_canales_en_un_instante(crear_csv, filas):
    filas += [("voltageReceiver1", T0, "b", "7", "4", 2.0),
              ("voltageReceiver2", T0, "b", "7", "4", 3.0)]
    datos = LectorCSV().leer(crear_csv(filas), None)
    mismo_tiempo = datos[datos.time == pd.Timestamp(T0)]
    assert mismo_tiempo["ttc_channel"].tolist() == ["a", "b"]
    assert mismo_tiempo["estado"].tolist() == [1, 1]
    assert mismo_tiempo["voltageReceiver1"].tolist() == [1.776, 2.0]
    assert mismo_tiempo["voltageReceiver2"].tolist() == [1.588, 3.0]


def test_no_cruza_circuitos(crear_csv, filas):
    filas += [("status", T0, "ALL", "8", "5", 0),
              ("voltageReceiver1", T0, "a", "8", "5", 4.0)]
    datos = LectorCSV().leer(crear_csv(filas), None)
    assert datos.loc[datos.ttc_id == "8", "estado"].tolist() == [0]
    assert datos.loc[datos.ttc_id == "7", "estado"].tolist() == [1, 0]
    assert pd.isna(datos.loc[datos.ttc_id == "8", "voltageReceiver2"].iloc[0])


def test_mediciones_incompletas(crear_csv):
    ruta = crear_csv([("status", T0, "ALL", "7", "4", 1),
                      ("voltageReceiver1", T1, "b", "7", "4", 1.2)])
    datos = LectorCSV().leer(ruta, None)
    assert len(datos) == 2
    assert datos.iloc[0].ttc_channel == "ALL"
    assert datos.iloc[0].estado == 1
    assert pd.isna(datos.iloc[0].voltageReceiver1)
    assert pd.isna(datos.iloc[0].voltageReceiver2)
    assert pd.isna(datos.iloc[1].estado)
    assert datos.iloc[1].voltageReceiver1 == 1.2
    assert pd.isna(datos.iloc[1].voltageReceiver2)


@pytest.mark.parametrize("fila", [("status", T0, "ALL", "7", "4", 0),
                                   ("voltageReceiver2", T0, "a", "7", "4", 2)])
def test_archivo_con_un_solo_tipo(crear_csv, fila):
    datos = LectorCSV().leer(crear_csv([fila]), None)
    assert len(datos) == 1
    if fila[0] == "status":
        assert datos.iloc[0].estado == 0
        assert pd.isna(datos.iloc[0].voltageReceiver2)
    else:
        assert datos.iloc[0].voltageReceiver2 == 2
        assert pd.isna(datos.iloc[0].estado)


@pytest.mark.parametrize("indice,valor,mensaje", [
    (0, "desconocido", "Tipo de medición"), (1, "sin fecha", "ISO 8601"),
    (1, "2025-04-04T22:00:00", "ISO 8601"), (1, "2025-02-31T22:00:00Z", "inválida"),
    (2, "a", "Canal incompatible"), (3, "", "campos vacíos"),
    (5, "texto", "números finitos"), (5, "inf", "números finitos"),
    (5, 2, "0 o 1"), (5, "", "campos vacíos"),
])
def test_registros_invalidos(crear_csv, filas, indice, valor, mensaje):
    fila = list(filas[0]); fila[indice] = valor; filas[0] = fila
    with pytest.raises(ValueError, match=mensaje):
        LectorCSV().leer(crear_csv(filas), None)


def test_columnas_faltantes(crear_csv):
    with pytest.raises(ValueError, match="exactamente"):
        LectorCSV().leer(crear_csv([], CABECERA[:-1]), None)


def test_columnas_extra(crear_csv):
    with pytest.raises(ValueError, match="exactamente"):
        LectorCSV().leer(crear_csv([], CABECERA + ["extra"]), None)


def test_fila_con_campo_extra(crear_csv, filas):
    with pytest.raises(ValueError, match="CSV"):
        LectorCSV().leer(crear_csv([list(filas[0]) + ["extra"]]), None)


def test_csv_vacio(crear_csv):
    with pytest.raises(ValueError, match="no contiene"):
        LectorCSV().leer(crear_csv([]), None)


def test_archivo_inexistente(tmp_path):
    with pytest.raises(ValueError, match="No se puede leer"):
        LectorCSV().leer(tmp_path / "no.csv", None)


def test_duplicados(crear_csv, filas):
    with pytest.raises(ValueError, match="duplicadas"):
        LectorCSV().leer(crear_csv(filas + [filas[0]]), None)


def test_nombre_inconsistente(crear_csv, filas):
    filas[0] = ("status", T0, "ALL", "7", "5", 1)
    with pytest.raises(ValueError, match="ttc_name"):
        LectorCSV().leer(crear_csv(filas), None)


def test_orden_y_flujo_de_bytes(muestra):
    datos = LectorCSV().leer(BytesIO(muestra.read_bytes()), None)
    assert datos.time.is_monotonic_increasing


def test_identificadores_con_ceros(crear_csv):
    datos = LectorCSV().leer(crear_csv([("status", T0, "ALL", "007", "04", 1)]), None)
    assert datos.iloc[0].ttc_id == "007"
    assert datos.iloc[0].ttc_name == "04"
