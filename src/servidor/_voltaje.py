"""Regresión de voltaje causal, separada de los clasificadores de incidencias.

Cada valor estima la última lectura observable hasta t+60 s, con tolerancia
máxima de 30 s respecto al objetivo. No se inventan mediciones en huecos.
"""
import numpy as np
import pandas as pd
from ._series import CANALES, RECEPTORES, HORIZONTE, MAX_EDAD_ESTADO, _id
from ._multicircuito import _variables_anterior

TIPO_VOLTAJE = 'voltaje_futuro'
SENALES = tuple(f'{r}_{c}' for c in CANALES for r in RECEPTORES)
TOLERANCIA_OBJETIVO = 30
EDAD_MAX_VOLTAJE = 90


def _variables_voltaje(x, anterior=None):
    columnas = ['estado_ultimo', 'edad_estado', 'duracion_estado', 'edad_dispositivo', 'edad_rafaga']
    for señal in SENALES:
        columnas.extend(f'{señal}_{s}' for s in ('ultimo', 'edad', 'relativo', 'delta_30', 'media_60'))
    f = x.reindex(columns=columnas).copy()
    if anterior is not None:
        extra = _variables_anterior(x, anterior)
        f = f.join(extra[['anterior_estado', 'anterior_edad', 'anterior_desde_entrada', 'anterior_desde_salida']])
    return f


def _valido_voltaje(x, señal):
    return x[f'{señal}_ultimo'].notna() & x[f'{señal}_edad'].le(EDAD_MAX_VOLTAJE) & x.edad_estado.le(MAX_EDAD_ESTADO)


def _objetivos_voltaje(serie, x):
    """Solo se usan lecturas reales posteriores a t y no posteriores a t+60.

    La fecha objetivo debe quedar dentro de la cobertura observada del canal.
    En entrenamiento y evaluación, los targets desconocidos son NaN.
    """
    indice = x.index
    g = indice.as_unit('ns').asi8
    objetivo = g+HORIZONTE*10**9
    y = pd.DataFrame(index=indice, columns=SENALES, dtype=float)
    for señal in SENALES:
        receptor, canal = señal.rsplit('_', 1)
        s = serie.loc[serie.ttc_channel.eq(canal)].dropna(subset=[receptor]).sort_values('time')
        if s.empty:
            continue
        ts = pd.DatetimeIndex(s.time).as_unit('ns').asi8
        pos = np.searchsorted(ts, objetivo, side='right')-1
        seguro = np.maximum(pos, 0)
        ok = (pos>=0)&(ts[seguro]>g)&(objetivo-ts[seguro]<=TOLERANCIA_OBJETIVO*10**9)&(objetivo<=ts[-1])
        ok &= _valido_voltaje(x, señal).to_numpy()
        y[señal] = np.where(ok, s[receptor].to_numpy(dtype=float)[seguro], np.nan)
    return y


def _estimar_voltaje(bundle, x, anterior=None):
    """Un modelo por señal y modo; si no hay sensor anterior válido, modo local."""
    if bundle.get('horizonte') != HORIZONTE:
        raise ValueError('Horizonte incompatible del modelo de voltaje')
    local = _variables_voltaje(x)
    multi = _variables_voltaje(x, anterior) if anterior is not None else None
    usa_multi = multi.anterior_estado.notna() if multi is not None else pd.Series(False,index=x.index)
    salida = pd.DataFrame(index=x.index, columns=SENALES, dtype=float)
    for señal in SENALES:
        valido = _valido_voltaje(x, señal)
        for modo, f, mask in [('local', local, valido & ~usa_multi), ('multicircuito_simulado', multi, valido & usa_multi)]:
            if not mask.any():
                continue
            item = bundle['modelos'][modo][señal]
            if item['algoritmo']=='Persistencia':
                p = x.loc[mask, f'{señal}_ultimo'].to_numpy(dtype=float)
            else:
                p = item['modelo'].predict(f.loc[mask, item['columnas']])
            salida.loc[mask, señal] = p
    return salida, usa_multi


def _registros_voltaje(bundle, x, dispositivo, anterior=None):
    pronostico, multi = _estimar_voltaje(bundle,x,anterior)
    registros=[]
    # Un registro por emisión con hasta cuatro magnitudes, para evitar multiplicar
    # por cuatro el tamaño de la respuesta REST. No son avisos de incidencia.
    for t, fila in pronostico.dropna(how='all').iterrows():
        valores = {k:float(v) for k,v in fila.items() if np.isfinite(v)}
        if valores:
            registros.append(dict(id=_id(dispositivo,TIPO_VOLTAJE,t),idDispositivo=str(dispositivo),
                tipo=TIPO_VOLTAJE,emitidaEn=t,objetivoEn=t+pd.Timedelta(seconds=HORIZONTE),
                hasta=t+pd.Timedelta(seconds=HORIZONTE),horizonteSegundos=HORIZONTE,
                modo='multicircuito_simulado' if multi.loc[t] else 'un_circuito',voltajesPredichos=valores))
    return registros


def _separar_resultados(detectadas, predichas):
    """Contrato REST: no mezclar los regresores con los avisos o la ocupación."""
    return {'detectadas':detectadas,
            'predichas':[p for p in predichas if p['tipo']!=TIPO_VOLTAJE],
            'pronosticosVoltaje':[p for p in predichas if p['tipo']==TIPO_VOLTAJE]}
