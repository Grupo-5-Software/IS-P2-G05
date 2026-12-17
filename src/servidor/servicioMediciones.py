#!/usr/bin/python
# -*- coding: utf-8 -*-

from collections.abc import Mapping
from copy import copy
from math import isfinite
from numbers import Real

from ..acceso_datos.lectorCSV import LectorCSV
from .dispositivo import Dispositivo, _limites


class ServicioMediciones:
    def __init__(self):
        self.dispositivos = {}

    def importar(self, csv, contexto):
        """Importa uno o varios circuitos y devuelve sus identificadores.

        contexto: None, {}, o un diccionario por ttc_id (texto), con los
        campos opcionales idVia y posicionMetros, aportados externamente.
        Una importación inválida no modifica los dispositivos registrados.
        """
        datos = LectorCSV().leer(csv, contexto)
        if contexto is None:
            contexto = {}
        if not isinstance(contexto, Mapping):
            raise ValueError("El contexto debe ser un diccionario por identificador")
        if not set(contexto).issubset(set(datos["ttc_id"])):
            raise ValueError("El contexto contiene identificadores no presentes en el CSV")

        preparados = {}
        for id_dispositivo, grupo in datos.groupby("ttc_id", sort=False):
            anterior = self.dispositivos.get(id_dispositivo)
            dispositivo = copy(anterior) if anterior is not None else Dispositivo()
            metadata = contexto.get(id_dispositivo, {})
            if not isinstance(metadata, Mapping) or not set(metadata).issubset({"idVia", "posicionMetros"}):
                raise ValueError("Contexto de dispositivo inválido")
            via = metadata.get("idVia")
            posicion = metadata.get("posicionMetros")
            if via is not None and (not isinstance(via, str) or not via.strip()):
                raise ValueError("idVia debe ser un texto no vacío")
            if posicion is not None and (
                isinstance(posicion, bool) or not isinstance(posicion, Real) or not isfinite(posicion)
            ):
                raise ValueError("posicionMetros debe ser un número finito")
            for campo, valor in [("idVia", via), ("posicionMetros", posicion)]:
                anterior_valor = getattr(dispositivo, campo)
                if valor is not None:
                    if anterior_valor is not None and anterior_valor != valor:
                        raise ValueError(f"El contexto contradice el valor registrado de {campo}")
                    setattr(dispositivo, campo, valor)
            dispositivo.registrarMediciones(grupo)
            preparados[id_dispositivo] = dispositivo

        # Solo se publican los cambios si todos los dispositivos se validaron.
        for identificador, preparado in preparados.items():
            if identificador in self.dispositivos:
                existente = self.dispositivos[identificador]
                existente.mediciones = preparado.mediciones
                existente.idVia = preparado.idVia
                existente.posicionMetros = preparado.posicionMetros
            else:
                self.dispositivos[identificador] = preparado
        return list(preparados)

    def datosGrafica(self, dispositivo, tiempo):
        from ._serializar import _json
        if not isinstance(dispositivo, Dispositivo):
            dispositivo = self.obtenerDispositivo(dispositivo)
        datos = dispositivo.obtenerMediciones(tiempo)
        # Resumen por minuto sin perder mediciones ni interpolar huecos.
        resumen = []
        if not datos.empty:
            for canal, grupo in datos.groupby("ttc_channel"):
                for receptor in ("voltageReceiver1", "voltageReceiver2"):
                    s = grupo.dropna(subset=[receptor]).set_index("time")[receptor]
                    if s.empty: continue
                    ag = s.resample("1min").agg(["mean", "min", "max", "count"])
                    ag = ag.rename(columns={"mean":"media", "min":"minimo", "max":"maximo", "count":"n"})
                    ag["canal"] = canal; ag["receptor"] = receptor
                    resumen.extend(ag.reset_index().to_dict("records"))
        inicio, fin, exacto = _limites(tiempo)
        cobertura = {"inicioDatos": dispositivo.mediciones.time.min(), "finDatos": dispositivo.mediciones.time.max(),
                     "inicioSeleccion": inicio, "finSeleccion": fin, "exacto": exacto}
        from ._voltaje import _separar_resultados
        resultados = dispositivo.consultarResultados(tiempo)
        separados = _separar_resultados(resultados['detectadas'], resultados['predichas'])
        return {"cobertura": _json(cobertura), "mediciones": _json(datos.to_dict("records")),
                "porMinuto": _json(resumen), **_json(separados)}

    def obtenerDispositivo(self, id):
        """Devuelve el dispositivo por ttc_id o lanza KeyError si no existe."""
        identificador = str(id)
        if identificador not in self.dispositivos:
            raise KeyError(f"Dispositivo inexistente: {identificador}")
        return self.dispositivos[identificador]
