import pandas as pd
import pytest

from src.acceso_datos.lectorCSV import LectorCSV
from src.servidor.dispositivo import Dispositivo
from conftest import T0, T1


def test_registrar_y_consultar(muestra):
    d = Dispositivo()
    datos = LectorCSV().leer(muestra, None)
    d.registrarMediciones(datos)
    assert d.id == "7"
    assert d.idVia is None and d.posicionMetros is None
    pd.testing.assert_frame_equal(d.obtenerMediciones(None), datos)
    assert d.obtenerMediciones(T0)["estado"].tolist() == [1]
    assert d.obtenerMediciones((T0, T1))["estado"].tolist() == [1]


def test_copia_independiente(muestra):
    d = Dispositivo(); d.registrarMediciones(LectorCSV().leer(muestra, None))
    copia = d.obtenerMediciones(None)
    copia.loc[0, "estado"] = 0
    assert d.obtenerMediciones(None).iloc[0].estado == 1


def test_reimportacion_idempotente(muestra):
    d = Dispositivo(); datos = LectorCSV().leer(muestra, None)
    d.registrarMediciones(datos); d.registrarMediciones(datos)
    pd.testing.assert_frame_equal(d.obtenerMediciones(None), datos)


def test_rechaza_otro_dispositivo(muestra):
    d = Dispositivo(); datos = LectorCSV().leer(muestra, None)
    d.registrarMediciones(datos)
    otros = datos.copy(); otros["ttc_id"] = "8"
    with pytest.raises(ValueError, match="otro dispositivo"):
        d.registrarMediciones(otros)
    assert d.id == "7"


@pytest.mark.parametrize("tiempo", [(T1, T0), (T0,), "sin fecha", "2025-04-04"])
def test_seleccion_invalida(tiempo):
    with pytest.raises(ValueError):
        Dispositivo().obtenerMediciones(tiempo)


def test_registro_de_resultados_sin_ml():
    d = Dispositivo()
    assert d.consultarResultados(None) == {"detectadas": [], "predichas": []}
    # Datos sintéticos únicamente para verificar almacenamiento, no predicción.
    d.registrarResultados([{"momento": T0, "tipo": "salto"}],
                         [{"emitidaEn": T1, "tipo": "salto"}])
    resultado = d.consultarResultados((T0, T1))
    assert resultado["detectadas"][0]["momento"] == pd.Timestamp(T0)
    assert resultado["predichas"] == []
    assert len(d.consultarResultados(None)["predichas"]) == 1
    resultado["detectadas"][0]["tipo"] = "modificado"
    assert d.consultarResultados(None)["detectadas"][0]["tipo"] == "salto"


def test_resultados_invalidos_no_modifican():
    d = Dispositivo()
    with pytest.raises(ValueError, match="emitidaEn"):
        d.registrarResultados([{"momento": T0}], [{}])
    assert d.consultarResultados(None) == {"detectadas": [], "predichas": []}
