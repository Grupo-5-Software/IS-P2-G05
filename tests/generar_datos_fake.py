import os
import pandas as pd
from datetime import datetime, timedelta, timezone


def crear_fila(measurement: str, dt: datetime, channel: str, value: float) -> dict:
    return {
        "measurement": measurement,
        "time": dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
        "ttc_channel": channel,
        "ttc_id": 7,
        "ttc_name": 4,
        "value": value,
    }


def generar_csvs_prueba(output_dir: str = "tests/data_fake") -> dict:
    os.makedirs(output_dir, exist_ok=True)
    base_time = datetime(2025, 4, 10, 10, 0, 0, tzinfo=timezone.utc)

    # 1. Caso Normal: lecturas cada 30s (< 60s), voltajes estables (~1.72V y ~1.60V)
    filas_normal = []
    for i in range(10):
        t_a = base_time + timedelta(seconds=i * 30)
        t_b = t_a + timedelta(milliseconds=18)
        filas_normal.extend([
            crear_fila("status", t_a, "ALL", 1),
            crear_fila("voltageReceiver1", t_a, "a", 1.72),
            crear_fila("voltageReceiver2", t_a, "a", 1.60),
            crear_fila("status", t_b, "ALL", 1),
            crear_fila("voltageReceiver1", t_b, "b", 1.71),
            crear_fila("voltageReceiver2", t_b, "b", 1.61),
        ])
    ruta_normal = os.path.join(output_dir, "fake_normal.csv")
    pd.DataFrame(filas_normal).to_csv(ruta_normal, index=False)

    # 2. Caso Salto de Voltaje (>= 0.5V): caída brusca de 1.72V a 0.40V (delta = 1.32V)
    filas_salto = list(filas_normal)
    t_salto_a = base_time + timedelta(seconds=10 * 30)
    t_salto_b = t_salto_a + timedelta(milliseconds=18)
    filas_salto.extend([
        crear_fila("status", t_salto_a, "ALL", 0),
        crear_fila("voltageReceiver1", t_salto_a, "a", 0.40),
        crear_fila("voltageReceiver2", t_salto_a, "a", 0.55),
        crear_fila("status", t_salto_b, "ALL", 0),
        crear_fila("voltageReceiver1", t_salto_b, "b", 0.38),
        crear_fila("voltageReceiver2", t_salto_b, "b", 0.52),
    ])
    ruta_salto = os.path.join(output_dir, "fake_salto_voltaje.csv")
    pd.DataFrame(filas_salto).to_csv(ruta_salto, index=False)

    # 3. Caso Bloqueo Prolongado (> 60s / > 120s): hueco de 150 segundos sin datos
    filas_bloqueo = list(filas_normal)
    t_bloq_a = base_time + timedelta(seconds=9 * 30 + 150)
    t_bloq_b = t_bloq_a + timedelta(milliseconds=18)
    filas_bloqueo.extend([
        crear_fila("status", t_bloq_a, "ALL", 1),
        crear_fila("voltageReceiver1", t_bloq_a, "a", 1.72),
        crear_fila("voltageReceiver2", t_bloq_a, "a", 1.60),
        crear_fila("status", t_bloq_b, "ALL", 1),
        crear_fila("voltageReceiver1", t_bloq_b, "b", 1.71),
        crear_fila("voltageReceiver2", t_bloq_b, "b", 1.61),
    ])
    ruta_bloqueo = os.path.join(output_dir, "fake_bloqueo.csv")
    pd.DataFrame(filas_bloqueo).to_csv(ruta_bloqueo, index=False)

    # 4. Caso Anómalo (timestamps duplicados con canales a y b juntos, como en TTC_4.csv)
    t_dup = base_time + timedelta(seconds=500)
    filas_anomalo = list(filas_normal) + [
        crear_fila("status", t_dup, "ALL", 1),
        crear_fila("voltageReceiver1", t_dup, "a", 1.74),
        crear_fila("voltageReceiver1", t_dup, "b", 1.72),
        crear_fila("voltageReceiver2", t_dup, "a", 1.60),
        crear_fila("voltageReceiver2", t_dup, "b", 1.62),
    ]
    ruta_anomalo = os.path.join(output_dir, "fake_anomalo.csv")
    pd.DataFrame(filas_anomalo).to_csv(ruta_anomalo, index=False)

    return {
        "normal": ruta_normal,
        "salto": ruta_salto,
        "bloqueo": ruta_bloqueo,
        "anomalo": ruta_anomalo,
    }


if __name__ == "__main__":
    rutas = generar_csvs_prueba()
    print("CSVs fake generados correctamente:", rutas)