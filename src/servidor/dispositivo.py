#!/usr/bin/python
# -*- coding: utf-8 -*-

from collections.abc import Mapping
from copy import deepcopy

import pandas as pd


def _instante(valor):
    """Convierte un instante explícito con zona horaria a UTC."""
    if not isinstance(valor, (str, pd.Timestamp)):
        raise ValueError("El instante debe ser un texto ISO 8601 o Timestamp")
    try:
        instante = pd.Timestamp(valor)
    except (ValueError, TypeError, OverflowError) as error:
        raise ValueError("Instante inválido") from error
    if pd.isna(instante) or instante.tzinfo is None:
        raise ValueError("El instante debe incluir zona horaria")
    return instante.tz_convert("UTC")


def _limites(tiempo):
    """None: todo; instante: igualdad; (inicio, fin): intervalo [inicio, fin)."""
    if tiempo is None:
        return None, None, False
    if isinstance(tiempo, (tuple, list)):
        if len(tiempo) != 2:
            raise ValueError("El intervalo debe contener inicio y fin")
        inicio, fin = map(_instante, tiempo)
        if inicio >= fin:
            raise ValueError("El inicio debe ser anterior al fin")
        return inicio, fin, False
    return _instante(tiempo), None, True


def _seleccionar(instantes, limites):
    inicio, fin, exacto = limites
    if inicio is None:
        return instantes.notna()
    if exacto:
        return instantes.eq(inicio)
    return instantes.ge(inicio) & instantes.lt(fin)


class Dispositivo:
    def __init__(self):
        self.id = None
        self.idVia = None
        self.posicionMetros = None
        self.mediciones = pd.DataFrame(columns=[
            "ttc_id", "ttc_name", "time", "ttc_channel", "estado",
            "voltageReceiver1", "voltageReceiver2"
        ])
        self.incidencias = []
        self.predicciones = []

    def registrarMediciones(self, datos):
        """Registra un DataFrame normalizado por LectorCSV para un circuito.

        Reimportar exactamente el mismo instante es idempotente. Si un
        instante ya registrado llega con información diferente, se rechaza
        la importación: no se sobrescriben ni se mezclan registros ambiguos.
        """
        if not isinstance(datos, pd.DataFrame) or datos.empty:
            raise ValueError("Se requieren mediciones normalizadas no vacías")
        columnas = list(self.mediciones.columns)
        if set(datos.columns) != set(columnas):
            raise ValueError("Columnas de mediciones normalizadas incorrectas")
        nuevos = datos[columnas].sort_values(["time", "ttc_channel"]).reset_index(drop=True)
        if nuevos["ttc_id"].nunique(dropna=False) != 1 or nuevos["ttc_id"].isna().any():
            raise ValueError("Las mediciones deben pertenecer a un único dispositivo")
        if nuevos["ttc_name"].nunique(dropna=False) != 1 or nuevos["ttc_name"].isna().any():
            raise ValueError("Nombre de circuito inconsistente")
        identificador = str(nuevos["ttc_id"].iloc[0])
        if self.id is not None and self.id != identificador:
            raise ValueError("Las mediciones pertenecen a otro dispositivo")
        if not isinstance(nuevos["time"].dtype, pd.DatetimeTZDtype) or nuevos["time"].isna().any():
            raise ValueError("Las mediciones necesitan tiempos con zona horaria")
        if nuevos.duplicated(["time", "ttc_channel"]).any():
            raise ValueError("Mediciones normalizadas duplicadas")

        if self.mediciones.empty:
            combinados = nuevos.copy()
        else:
            if self.mediciones["ttc_name"].iloc[0] != nuevos["ttc_name"].iloc[0]:
                raise ValueError("El nombre del circuito contradice el registrado")
            anteriores = self.mediciones
            solapados = nuevos["time"].isin(anteriores["time"])
            if solapados.any():
                tiempos = nuevos.loc[solapados, "time"]
                existentes = anteriores.loc[anteriores["time"].isin(tiempos)]
                if not existentes.reset_index(drop=True).equals(nuevos.loc[solapados].reset_index(drop=True)):
                    raise ValueError("Mediciones incompatibles en instantes ya registrados")
            combinados = pd.concat([anteriores, nuevos.loc[~solapados]], ignore_index=True)

        self.mediciones = combinados.sort_values(["time", "ttc_channel"]).reset_index(drop=True)
        self.id = identificador

    def obtenerMediciones(self, tiempo):
        """Devuelve una copia de las mediciones de la selección temporal."""
        limites = _limites(tiempo)
        if self.mediciones.empty:
            return self.mediciones.copy()
        return self.mediciones.loc[_seleccionar(self.mediciones["time"], limites)].copy()

    def registrarResultados(self, detectadas, predichas):
        """Almacena resultados proporcionados por el futuro módulo de análisis.

        Contrato provisional: listas de diccionarios con 'momento' (incidencia)
        o 'emitidaEn' (predicción), nombres presentes en el modelo UML auxiliar.
        No calcula ni genera resultados ML.
        """
        def preparar(registros, campo):
            if not isinstance(registros, (list, tuple)):
                raise ValueError("Los resultados deben ser una lista o tupla")
            preparados = []
            for registro in registros:
                if not isinstance(registro, Mapping) or campo not in registro:
                    raise ValueError(f"El resultado necesita el campo {campo}")
                copia = deepcopy(dict(registro))
                copia[campo] = _instante(copia[campo])
                preparados.append(copia)
            return preparados

        incidencias = preparar(detectadas, "momento")
        predicciones = preparar(predichas, "emitidaEn")
        # Los reanálisis de la misma selección no duplican eventos identificados.
        for destino, nuevos in ((self.incidencias, incidencias), (self.predicciones, predicciones)):
            indices = {r["id"]: i for i,r in enumerate(destino) if "id" in r}
            for r in nuevos:
                if "id" in r and r["id"] in indices:
                    destino[indices[r["id"]]] = r
                else:
                    if "id" in r: indices[r["id"]] = len(destino)
                    destino.append(r)

    def consultarResultados(self, tiempo):
        """Incidencias por momento; predicciones por emisión o última rejilla causal.

        Una consulta exacta t devuelve avisos de la rejilla en (t-10s,t].
        No desplaza el instante de emisión ni devuelve predicciones futuras.
        """
        limites = _limites(tiempo)

        def consultar(registros, campo):
            if not registros:
                return []
            instantes = pd.Series([r[campo] for r in registros])
            if campo == "emitidaEn" and limites[2]:
                from ._series import PASO
                t = limites[0]
                seleccion = instantes.gt(t-pd.Timedelta(seconds=PASO)) & instantes.le(t)
            else:
                seleccion = _seleccionar(instantes, limites)
            return deepcopy([r for r, incluir in zip(registros, seleccion) if incluir])

        return {"detectadas": consultar(self.incidencias, "momento"),
                "predichas": consultar(self.predicciones, "emitidaEn")}
