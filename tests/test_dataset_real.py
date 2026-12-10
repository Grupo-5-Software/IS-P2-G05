import os
from pathlib import Path

import pandas as pd
import pytest

from src.servidor.servicioMediciones import ServicioMediciones


def test_ttc4_real_conservacion():
    ruta = Path(os.environ.get("TTC_CSV", "TTC_4.csv"))
    if not ruta.is_file():
        pytest.skip("Dataset real no encontrado: configure TTC_CSV")
    servicio = ServicioMediciones()
    assert servicio.importar(ruta, None) == ["7"]
    d = servicio.obtenerDispositivo("7")
    datos = d.obtenerMediciones(None)
    assert len(datos) == 138450
    assert datos.time.nunique() == 138448
    assert datos.ttc_channel.value_counts().to_dict() == {"a": 69225, "b": 69225}
    assert datos["voltageReceiver1"].notna().sum() == 138450
    assert datos["voltageReceiver2"].notna().sum() == 138450
    assert datos[["estado", "voltageReceiver1", "voltageReceiver2"]].notna().all().all()
    assert datos[["time", "estado"]].drop_duplicates().estado.eq(0).sum() == 385
    assert d.idVia is None and d.posicionMetros is None
    assert datos.time.is_monotonic_increasing
    # Compara todos los valores originales por su clave, no solo el conteo.
    original = pd.read_csv(ruta, dtype={"ttc_id": "string", "ttc_name": "string"})
    original["time"] = pd.to_datetime(original["time"], format="ISO8601", utc=True)
    estados = datos[["ttc_id", "ttc_name", "time", "estado"]].drop_duplicates().rename(columns={"estado": "value"})
    estados = estados.assign(measurement="status", ttc_channel="ALL")
    voltajes = datos.melt(id_vars=["ttc_id", "ttc_name", "time", "ttc_channel"],
                          value_vars=["voltageReceiver1", "voltageReceiver2"],
                          var_name="measurement", value_name="value")
    reconstruido = pd.concat([estados, voltajes], ignore_index=True)
    claves = ["ttc_id", "ttc_name", "time", "ttc_channel", "measurement"]
    for tabla in [original, reconstruido]:
        tabla["value"] = tabla["value"].astype(float)
        for c in claves:
            if c != "time":
                tabla[c] = tabla[c].astype("string")
    pd.testing.assert_frame_equal(original[claves + ["value"]].sort_values(claves).reset_index(drop=True),
                                  reconstruido[claves + ["value"]].sort_values(claves).reset_index(drop=True),
                                  check_exact=True)
