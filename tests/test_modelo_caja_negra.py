import io
import time
from pathlib import Path
import pandas as pd
import pytest

from src.servidor.aPIREST import APIREST
from src.servidor.motorML import MotorML
from src.acceso_datos.lectorCSV import LectorCSV
from tests.test_v1_integracion import csv_flujo, BASE


def _desplazar_fechas_csv(raw_bytes: bytes, delta: pd.Timedelta) -> bytes:
    """Desplaza todas las marcas temporales ISO-8601 de un CSV sin alterar su estructura."""
    lineas = raw_bytes.decode("utf-8").splitlines()
    salida = [lineas[0]]
    for linea in lineas[1:]:
        partes = linea.split(",")
        for i, campo in enumerate(partes):
            if "T" in campo and ("Z" in campo or "+" in campo):
                ts = pd.Timestamp(campo) + delta
                partes[i] = ts.isoformat().replace("+00:00", "Z")
        salida.append(",".join(partes))
    return ("\n".join(salida) + "\n").encode("utf-8")


# ---------------------------------------------------------------------------
# 1. PRUEBA METAMÓRFICA: Invarianza ante traslación temporal
# ---------------------------------------------------------------------------
def test_ml_invarianza_traslacion_temporal():
    """
    Justificación (Caja Negra / Metamórfica):
    El modelo debe aprender patrones físicos de voltaje y ocupación, no memorizar
    fechas absolutas. Desplazar una serie +45 días debe producir exactamente el mismo
    número y tipo de predicciones relativas.
    """
    delta = pd.Timedelta(days=45)
    t_consulta = BASE + pd.Timedelta(seconds=155)

    api_orig = APIREST()
    api_orig.importar(io.BytesIO(csv_flujo()), None)
    pred_orig = api_orig.analizar("7", t_consulta.isoformat())["predichas"]

    api_shift = APIREST()
    api_shift.importar(io.BytesIO(_desplazar_fechas_csv(csv_flujo(), delta)), None)
    pred_shift = api_shift.analizar("7", (t_consulta + delta).isoformat())["predichas"]

    assert len(pred_orig) == len(pred_shift)
    tipos_orig = sorted(p["tipo"] for p in pred_orig)
    tipos_shift = sorted(p["tipo"] for p in pred_shift)
    assert tipos_orig == tipos_shift


# ---------------------------------------------------------------------------
# 2. PRUEBA DE AISLAMIENTO: Independencia entre dispositivos concurrentes
# ---------------------------------------------------------------------------
def test_ml_aislamiento_entre_dispositivos():
    """
    Justificación (Integridad de datos / Caja Negra):
    Cargar telemetría de un segundo dispositivo ('8') con valores alterados en el
    mismo lote CSV no debe contaminar las ventanas deslizantes ni modificar las
    predicciones del dispositivo '7'.
    """
    t_consulta = (BASE + pd.Timedelta(seconds=155)).isoformat()

    # Ejecución aislada con dispositivo 7
    api_solo = APIREST()
    api_solo.importar(io.BytesIO(csv_flujo()), None)
    res_solo = api_solo.analizar("7", t_consulta)["predichas"]

    # Construimos un CSV combinado con dispositivo 7 + dispositivo 8 (voltajes degradados)
    lineas_7 = csv_flujo().decode("utf-8").splitlines()
    lineas_8 = []
    for linea in lineas_7[1:]:
        partes = linea.split(",")
        if partes[0] == "7":
            partes[0] = "8"
            # Alteramos valores numéricos finales para simular comportamiento distinto
            try:
                val = float(partes[-1])
                if val not in (0.0, 1.0):
                    partes[-1] = f"{val * 0.4:.3f}"
            except ValueError:
                pass
            lineas_8.append(",".join(partes))

    csv_mixto = ("\n".join(lineas_7 + lineas_8) + "\n").encode("utf-8")

    api_mixto = APIREST()
    api_mixto.importar(io.BytesIO(csv_mixto), None)
    res_mixto = api_mixto.analizar("7", t_consulta)["predichas"]

    assert res_solo == res_mixto


# ---------------------------------------------------------------------------
# 3. PRUEBA DE CONTRATO Y CAUSALIDAD: Invariantes en las salidas del modelo
# ---------------------------------------------------------------------------
def test_ml_invariantes_dominio_y_causalidad_salida():
    """
    Justificación (Especificación de Requisitos):
    Toda predicción emitida por el sistema en un instante t debe cumplir:
      - Pertenece a uno de los 3 objetivos especificados.
      - Su fecha objetivo / horizonte es estrictamente posterior al instante consultado
        (no predice el pasado).
    """
    tipos_validos = {"salto_voltaje", "bloqueo_prolongado", "estado_ocupacion"}
    t_consulta = BASE + pd.Timedelta(seconds=155)

    api = APIREST()
    api.importar(io.BytesIO(csv_flujo()), None)
    resultado = api.analizar("7", t_consulta.isoformat())

    for pred in resultado["predichas"]:
        assert pred["tipo"] in tipos_validos, f"Tipo no especificado: {pred['tipo']}"
        if "fecha_objetivo" in pred and pred["fecha_objetivo"] is not None:
            assert pd.Timestamp(pred["fecha_objetivo"]) > t_consulta


# ---------------------------------------------------------------------------
# 4. PRUEBA DE ROBUSTEZ: Muestreo temporal irregular (jitter sin bloqueo)
# ---------------------------------------------------------------------------
def test_ml_robustez_muestreo_irregular():
    """
    Justificación (Valores Límite / Robustez):
    En entornos ferroviarios reales las tramas no llegan con cadencia exacta.
    Si eliminamos muestras intermedias dejando huecos irregulares (menores a 120s
    para no disparar bloqueo prolongado), el extractor de características y el
    Random Forest no deben lanzar NaN ni errores de división por cero.
    """
    lineas = csv_flujo().decode("utf-8").splitlines()
    # Conservamos cabecera y eliminamos 1 de cada 3 filas intermedias
    irregular = [lineas[0]] + [l for idx, l in enumerate(lineas[1:]) if idx % 3 != 1]
    csv_irregular = ("\n".join(irregular) + "\n").encode("utf-8")

    serie = LectorCSV().leer(io.BytesIO(csv_irregular), None)
    motor = MotorML()
    predicciones = motor.predecir(serie, None)

    assert isinstance(predicciones, list)


# ---------------------------------------------------------------------------
# 5. PRUEBA SOBRE PARTICIÓN DE TEST NO VISTA (Generalización real)
# ---------------------------------------------------------------------------
def test_ml_generalizacion_particion_test_no_vista():
    """
    Justificación (Evaluación ML / Datos no vistos):
    Evalúa el flujo completo (LectorCSV -> MotorML -> APIREST) sobre un fragmento
    real de data/synthetic/test_synthetic.csv que nunca formó parte del entrenamiento.
    """
    ruta_test = Path("data/synthetic/test_synthetic.csv")
    if not ruta_test.is_file():
        pytest.skip("Dataset test_synthetic.csv no disponible")

    # Leemos las primeras 400 líneas del conjunto de test real
    with ruta_test.open("r", encoding="utf-8") as f:
        muestra = "".join([next(f) for _ in range(400)]).encode("utf-8")

    api = APIREST()
    api.importar(io.BytesIO(muestra), None)
    dispositivos = api.consultarDispositivos() if hasattr(api, "consultarDispositivos") else []

    # Comprobamos análisis sobre el primer dispositivo importado
    serie = LectorCSV().leer(io.BytesIO(muestra), None)
    dev_id = str(serie["ttc_id"].iloc[0])
    res = api.analizar(dev_id, None)

    assert "detectadas" in res and "predichas" in res
    assert isinstance(res["predichas"], list)


# ---------------------------------------------------------------------------
# 6. PRUEBA NO FUNCIONAL: Latencia de inferencia sobre serie extensa
# ---------------------------------------------------------------------------
def test_ml_rendimiento_latencia_inferencia():
    """
    Justificación (Requisito No Funcional - Eficiencia):
    El análisis predictivo sobre una ventana amplia (más de 1.500 registros)
    debe resolverse en menos de 3 segundos para ser viable en monitorización operativa.
    """
    ruta_test = Path("data/synthetic/test_synthetic.csv")
    if not ruta_test.is_file():
        pytest.skip("Dataset test_synthetic.csv no disponible")

    with ruta_test.open("r", encoding="utf-8") as f:
        bloque_grande = "".join([next(f) for _ in range(1500)]).encode("utf-8")

    serie = LectorCSV().leer(io.BytesIO(bloque_grande), None)
    motor = MotorML()

    inicio = time.perf_counter()
    _ = motor.predecir(serie, None)
    duracion = time.perf_counter() - inicio

    assert duracion < 3.0, f"Inferencia demasiado lenta: {duracion:.2f}s"