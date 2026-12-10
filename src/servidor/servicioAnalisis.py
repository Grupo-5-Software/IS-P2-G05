from .motorML import MotorML
from .servicioMediciones import ServicioMediciones
from .canalIncidencias import CanalIncidencias
from .dispositivo import Dispositivo

class ServicioAnalisis:
    def __init__(self):
        # Dependencias privadas: implementan las dependencias del UML.
        self._motor = MotorML()
        self._mediciones = ServicioMediciones()
        self._canal = CanalIncidencias()

    def analizar(self, dispositivo, tiempo):
        if not isinstance(dispositivo, Dispositivo):
            dispositivo = self._mediciones.obtenerDispositivo(dispositivo)
        serie = dispositivo.obtenerMediciones(None)
        detectadas = self._motor.detectar(serie, tiempo)
        predichas = self._motor.predecir(serie, tiempo)
        dispositivo.registrarResultados(detectadas, predichas)
        for incidencia in detectadas:
            self._canal.publicar(incidencia)
        return {'detectadas':detectadas,'predichas':predichas}
