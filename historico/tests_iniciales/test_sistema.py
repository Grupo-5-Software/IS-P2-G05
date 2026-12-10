import pytest
from tests.generar_datos_fake import generar_csvs_prueba

# Imports alineados con los paquetes y clases del diseño UML de P1:
# src/acceso_datos/lector_csv.py
# src/servidor/motor_ml.py
# src/servidor/servicio_mediciones.py
# src/servidor/canal_incidencias.py
# src/servidor/modelos.py (Dispositivo, Medicion, Incidencia, Prediccion)
from src.acceso_datos.lector_csv import LectorCSV
from src.servidor.motor_ml import MotorML
from src.servidor.servicio_mediciones import ServicioMediciones
from src.servidor.canal_incidencias import CanalIncidencias
from src.servidor.modelos import Dispositivo, Incidencia


@pytest.fixture(scope="module")
def rutas_fake():
    return generar_csvs_prueba()


# --- 1. TESTS DE ACCESO A DATOS (LectorCSV) ---

def test_lector_csv_carga_y_unifica_canales(rutas_fake):
    lector = LectorCSV()
    mediciones = lector.cargar_datos(rutas_fake["normal"])
    assert len(mediciones) > 0
    # Comprueba orden cronológico estricto
    tiempos = [m.tiempo for m in mediciones]
    assert tiempos == sorted(tiempos)


def test_lector_csv_soporta_timestamps_duplicados(rutas_fake):
    lector = LectorCSV()
    mediciones = lector.cargar_datos(rutas_fake["anomalo"])
    assert len(mediciones) > 0


# --- 2. TESTS DEL MOTOR ML (Partición 80/20 e Incidencias) ---

def test_particion_cronologica_80_20(rutas_fake):
    lector = LectorCSV()
    mediciones = lector.cargar_datos(rutas_fake["normal"])
    motor = MotorML()
    train, test = motor.dividir_train_test(mediciones, ratio_train=0.8)

    assert len(train) + len(test) == len(mediciones)
    assert len(train) == int(len(mediciones) * 0.8)
    # Verifica que no se han barajado (el último de train <= primero de test)
    assert train[-1].tiempo <= test[0].tiempo


def test_deteccion_caso_normal_sin_incidencias(rutas_fake):
    lector = LectorCSV()
    mediciones = lector.cargar_datos(rutas_fake["normal"])
    motor = MotorML()
    incidencias = motor.detectar_incidencias(mediciones)
    assert len(incidencias) == 0


def test_deteccion_salto_voltaje_mayor_igual_05v(rutas_fake):
    lector = LectorCSV()
    mediciones = lector.cargar_datos(rutas_fake["salto"])
    motor = MotorML()
    incidencias = motor.detectar_incidencias(mediciones)

    tipos = [inc.tipo for inc in incidencias]
    assert "salto_voltaje" in tipos


def test_deteccion_bloqueo_prolongado(rutas_fake):
    lector = LectorCSV()
    mediciones = lector.cargar_datos(rutas_fake["bloqueo"])
    motor = MotorML(umbral_bloqueo_seg=60.0)
    incidencias = motor.detectar_incidencias(mediciones)

    tipos = [inc.tipo for inc in incidencias]
    assert "bloqueo_prolongado" in tipos


def test_prediccion_ml_devuelve_objeto_prediccion(rutas_fake):
    lector = LectorCSV()
    mediciones = lector.cargar_datos(rutas_fake["salto"])
    motor = MotorML()
    motor.entrenar(mediciones)
    prediccion = motor.predecir(mediciones[-1])

    assert prediccion is not None
    assert hasattr(prediccion, "tipo_previsto")
    assert hasattr(prediccion, "momento_emision")
    assert hasattr(prediccion, "duracion_prevista")


# --- 3. TESTS DE PATRÓN OBSERVER Y SERVICIOS ---

def test_canal_incidencias_notifica_suscriptores():
    canal = CanalIncidencias()
    recibidas = []

    class GestorMock:
        def actualizar(self, incidencia: Incidencia):
            recibidas.append(incidencia)

    gestor = GestorMock()
    canal.suscribir(gestor)
    inc = Incidencia(id="INC-01", tipo="salto_voltaje", momento="2025-04-10T10:05:00Z")
    canal.publicar(inc)

    assert len(recibidas) == 1
    assert recibidas[0].id == "INC-01"


def test_servicio_mediciones_datos_grafica(rutas_fake):
    lector = LectorCSV()
    mediciones = lector.cargar_datos(rutas_fake["normal"])
    disp = Dispositivo(id="TTC_4", id_via=7, posicion_metros=200)
    servicio = ServicioMediciones()
    servicio.registrar_mediciones(disp, mediciones)

    serie = servicio.datos_grafica("TTC_4")
    assert "tiempos" in serie
    assert "voltajes" in serie
    assert "estados" in serie
    assert len(serie["tiempos"]) == len(serie["voltajes"])