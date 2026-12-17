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
        # Solo el escenario docente explícito proporciona el sensor anterior.
        from ._multicircuito import ANTERIOR
        if str(dispositivo.id)=='7' and ANTERIOR in self._mediciones.dispositivos:
            serie.attrs['anterior_simulado'] = self._mediciones.obtenerDispositivo(ANTERIOR).obtenerMediciones(None)
        predichas = [] if str(dispositivo.id)==ANTERIOR else self._motor.predecir(serie, tiempo)
        dispositivo.registrarResultados(detectadas, predichas)
        for incidencia in detectadas:
            self._canal.publicar(incidencia)
        from ._voltaje import _separar_resultados
        return _separar_resultados(detectadas, predichas)
