#!/usr/bin/python
# -*- coding: utf-8 -*-

import warnings

import numpy as np
import pandas as pd


class LectorCSV:
    def __init__(self):
        pass

    def leer(self, csv, contexto):
        """Lee una ruta o flujo CSV y devuelve las mediciones normalizadas.

        El contexto de vía/posición se aplica en ServicioMediciones, no aquí.
        Los registros ausentes se conservan como valores nulos, sin imputar.
        """
        columnas = ["measurement", "time", "ttc_channel", "ttc_id", "ttc_name", "value"]
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", pd.errors.ParserWarning)
                datos = pd.read_csv(csv, dtype="string", keep_default_na=False,
                                    encoding="utf-8-sig", index_col=False,
                                    on_bad_lines="error")
        except (OSError, UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError, pd.errors.ParserWarning) as error:
            raise ValueError(f"No se puede leer el CSV: {error}") from error

        if set(datos.columns) != set(columnas):
            raise ValueError("El CSV debe contener exactamente: " + ", ".join(columnas))
        if datos.empty:
            raise ValueError("El CSV no contiene mediciones")
        if datos[columnas].isna().any().any() or any(
            datos[c].str.strip().eq("").any() for c in columnas
        ):
            raise ValueError("Hay campos vacíos en registros del CSV")

        tipos = ["status", "voltageReceiver1", "voltageReceiver2"]
        if not datos["measurement"].isin(tipos).all():
            raise ValueError("Tipo de medición desconocido")
        es_estado = datos["measurement"].eq("status")
        if not datos.loc[es_estado, "ttc_channel"].eq("ALL").all() or not datos.loc[
            ~es_estado, "ttc_channel"
        ].isin(["a", "b"]).all():
            raise ValueError("Canal incompatible con el tipo de medición")

        if not datos["time"].str.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:?\d{2})"
        ).all():
            raise ValueError("Se requiere fecha y hora ISO 8601 con zona horaria")
        try:
            datos["time"] = pd.to_datetime(datos["time"], format="ISO8601", utc=True)
        except (ValueError, OverflowError) as error:
            raise ValueError("Fecha u hora inválida") from error

        valores = pd.to_numeric(datos["value"], errors="coerce")
        if valores.isna().any() or not np.isfinite(valores.to_numpy(dtype=float)).all():
            raise ValueError("Los valores de las mediciones deben ser números finitos")
        datos["value"] = valores.astype("Float64")
        if not datos.loc[es_estado, "value"].isin([0, 1]).all():
            raise ValueError("El estado de ocupación debe ser 0 o 1")
        if datos.groupby("ttc_id")["ttc_name"].nunique().gt(1).any():
            raise ValueError("Un ttc_id tiene varios ttc_name incompatibles")

        claves = ["ttc_id", "ttc_name", "time"]
        if datos.duplicated(claves + ["ttc_channel", "measurement"]).any():
            raise ValueError("Hay mediciones duplicadas para el mismo circuito, tiempo y canal")

        estados = datos.loc[es_estado, claves + ["value"]].rename(columns={"value": "estado"})
        voltajes = datos.loc[~es_estado].pivot(
            index=claves + ["ttc_channel"], columns="measurement", values="value"
        ).reindex(columns=tipos[1:]).reset_index()
        voltajes.columns.name = None

        # Unión externa: conserva también instantes que solo contienen estado
        # o solo contienen voltaje; el estado ALL es común a ambos canales.
        resultado = voltajes.merge(estados, on=claves, how="outer", validate="many_to_one")
        resultado["ttc_channel"] = resultado["ttc_channel"].fillna("ALL")
        resultado["estado"] = resultado["estado"].astype("Int8")
        for receptor in tipos[1:]:
            resultado[receptor] = resultado[receptor].astype("Float64")

        return resultado[claves + ["ttc_channel", "estado"] + tipos[1:]].sort_values(
            ["ttc_id", "time", "ttc_channel"]
        ).reset_index(drop=True)
