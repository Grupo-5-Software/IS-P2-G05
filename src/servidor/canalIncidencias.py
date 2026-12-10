from copy import deepcopy
from ._series import TIPOS

class CanalIncidencias:
    def __init__(self):
        self.suscripciones = {}
        self.publicaciones = {}

    def publicar(self, Incidencia):
        if Incidencia['tipo'] not in TIPOS: raise ValueError('Tipo de incidencia desconocido')
        self.publicaciones[Incidencia['id']] = deepcopy(Incidencia)
        return Incidencia['id']

    def suscribir(self, idGestor, tipo):
        if not isinstance(idGestor,str) or not idGestor.strip(): raise ValueError('Gestor obligatorio')
        if tipo not in TIPOS: raise ValueError('Tipo de incidencia desconocido')
        self.suscripciones.setdefault(idGestor,set()).add(tipo)
        return sorted(self.suscripciones[idGestor])

    def consultarPublicaciones(self, idGestor):
        tipos = self.suscripciones.get(idGestor,set())
        return deepcopy(sorted((v for v in self.publicaciones.values() if v['tipo'] in tipos),key=lambda v:v['momento']))
