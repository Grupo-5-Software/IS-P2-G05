from .servicioMediciones import ServicioMediciones
from .servicioAnalisis import ServicioAnalisis
from .canalIncidencias import CanalIncidencias

class APIREST:
    def __init__(self):
        self._mediciones = ServicioMediciones()
        self._analisis = ServicioAnalisis()
        self._canal = CanalIncidencias()
        # Compartir exactamente las instancias requeridas por el escenario UML.
        self._analisis._mediciones = self._mediciones
        self._analisis._canal = self._canal

    def importar(self, csv, contexto):
        return self._mediciones.importar(csv, contexto)

    def analizar(self, idDispositivo, tiempo):
        return self._analisis.analizar(idDispositivo, tiempo)

    def suscribir(self, idGestor, tipo):
        return self._canal.suscribir(idGestor, tipo)

    def consultarGráfica(self, dispositivo, tiempo):
        return self._mediciones.datosGrafica(dispositivo, tiempo)

    def consultarPublicaciones(self, idGestor):
        return self._canal.consultarPublicaciones(idGestor)
