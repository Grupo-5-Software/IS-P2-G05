import pandas as pd
import pytest

from src.servidor.servicioMediciones import ServicioMediciones
from conftest import T0, T1


def test_importacion_e_identificacion(muestra):
    servicio = ServicioMediciones()
    assert servicio.importar(muestra, None) == ["7"]
    dispositivo = servicio.obtenerDispositivo("7")
    assert dispositivo.id == "7"
    assert dispositivo.idVia is None and dispositivo.posicionMetros is None
    assert len(dispositivo.obtenerMediciones(None)) == 2
    assert servicio.obtenerDispositivo(7) is dispositivo
    with pytest.raises(KeyError, match="inexistente"):
        servicio.obtenerDispositivo("8")


def test_contexto_explicito(muestra):
    servicio = ServicioMediciones()
    servicio.importar(muestra, {"7": {"idVia": "V1", "posicionMetros": 200}})
    d = servicio.obtenerDispositivo("7")
    assert d.idVia == "V1" and d.posicionMetros == 200
    servicio.importar(muestra, None)
    assert d.idVia == "V1" and len(d.mediciones) == 2


@pytest.mark.parametrize("contexto", [[], {"8": {}}, {"7": {"otro": 1}},
                                      {"7": {"idVia": 2}}, {"7": {"posicionMetros": "200"}}])
def test_contexto_invalido(muestra, contexto):
    servicio = ServicioMediciones()
    with pytest.raises(ValueError):
        servicio.importar(muestra, contexto)
    assert servicio.dispositivos == {}


def test_importa_varios_dispositivos(crear_csv, filas):
    filas += [("status", T0, "ALL", "8", "5", 0)]
    servicio = ServicioMediciones()
    assert servicio.importar(crear_csv(filas), None) == ["7", "8"]
    assert len(servicio.obtenerDispositivo("7").mediciones) == 2
    assert len(servicio.obtenerDispositivo("8").mediciones) == 1


def test_importaciones_disjuntas(crear_csv, filas):
    servicio = ServicioMediciones()
    servicio.importar(crear_csv(filas[3:], nombre="segundo.csv"), None)
    d = servicio.obtenerDispositivo("7")
    servicio.importar(crear_csv(filas[:3], nombre="primero.csv"), None)
    assert servicio.obtenerDispositivo("7") is d
    assert d.mediciones.time.tolist() == [pd.Timestamp(T0), pd.Timestamp(T1)]


def test_conflicto_importacion_atomica(crear_csv, filas):
    servicio = ServicioMediciones()
    servicio.importar(crear_csv(filas), None)
    d = servicio.obtenerDispositivo("7")
    antes = d.obtenerMediciones(None)
    filas[1] = ("voltageReceiver1", T0, "a", "7", "4", 5.0)
    filas += [("status", T0, "ALL", "1", "1", 1)]
    with pytest.raises(ValueError, match="incompatibles"):
        servicio.importar(crear_csv(filas, nombre="conflicto.csv"), None)
    assert list(servicio.dispositivos) == ["7"]
    pd.testing.assert_frame_equal(d.obtenerMediciones(None), antes)


def test_contexto_contradictorio(muestra):
    servicio = ServicioMediciones()
    servicio.importar(muestra, {"7": {"idVia": "V1"}})
    with pytest.raises(ValueError, match="contradice"):
        servicio.importar(muestra, {"7": {"idVia": "V2"}})
    assert servicio.obtenerDispositivo("7").idVia == "V1"
