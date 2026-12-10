import csv

import pytest


CABECERA = ["measurement", "time", "ttc_channel", "ttc_id", "ttc_name", "value"]
T0 = "2025-04-04T22:00:48.84Z"
T1 = "2025-04-04T22:00:49Z"


@pytest.fixture
def crear_csv(tmp_path):
    def crear(filas, cabecera=CABECERA, nombre="mediciones.csv"):
        ruta = tmp_path / nombre
        with ruta.open("w", encoding="utf-8-sig", newline="") as fichero:
            escritor = csv.writer(fichero)
            escritor.writerow(cabecera)
            escritor.writerows(filas)
        return ruta
    return crear


@pytest.fixture
def filas():
    return [
        ("status", T0, "ALL", "7", "4", 1),
        ("voltageReceiver1", T0, "a", "7", "4", 1.776),
        ("voltageReceiver2", T0, "a", "7", "4", 1.588),
        ("status", T1, "ALL", "7", "4", 0),
        ("voltageReceiver1", T1, "b", "7", "4", 0.1),
        ("voltageReceiver2", T1, "b", "7", "4", 0.2),
    ]


@pytest.fixture
def muestra(crear_csv, filas):
    return crear_csv(filas)
