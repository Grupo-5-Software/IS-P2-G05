#!/usr/bin/python
# -*- coding: utf-8 -*-

class Dispositivo:
    def __init__(self):
        self.id = None
        self.idVia = None
        self.posicionMetros = None
        self.mediciones = None
        self.incidencias = None
        self.predicciones = None

    def registrarMediciones(self, datos):
        pass

    def obtenerMediciones(self, tiempo):
        pass

    def registrarResultados(self, detectadas, predichas):
        pass

    def consultarResultados(self, tiempo):
        pass
