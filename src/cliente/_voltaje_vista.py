"""Visualización y evaluación retrospectiva del pronóstico numérico de voltaje."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from ._visualizacion import COLORES, _cortes, _iso


def _predicciones(datos):
    p = pd.DataFrame(datos.get('pronosticosVoltaje', []))
    if p.empty:
        return p
    for col in ('emitidaEn','objetivoEn'):
        p[col] = pd.to_datetime(p[col],format='ISO8601',utc=True)
    valores = pd.DataFrame(p.pop('voltajesPredichos').tolist(), index=p.index)
    return pd.concat([p, valores],axis=1).sort_values('emitidaEn')


def _grupos_voltaje(vista):
    """Agrupa únicamente pronósticos de las señales seleccionadas."""
    seleccion=[(c,r) for c,r in COLORES
               if vista.get('canal','Ambos') in ('Ambos',c)
               and vista.get('receptor','Ambos') in ('Ambos',r)]
    if not seleccion:
        return []
    if vista.get('media_voltaje')=='global' and len({c for c,r in seleccion})>1:
        return [('global',seleccion)]
    return [(canal,[(c,r) for c,r in seleccion if c==canal])
            for canal in ('a','b') if any(c==canal for c,r in seleccion)]


def _trazas_voltaje_previsto(datos):
    """Una media por canal (o una global), sin modificar el pronóstico original."""
    vista=datos.get('_vista',{});p=_predicciones(datos);trazas=[]
    if p.empty:return trazas
    eje='objetivoEn' if vista.get('objetivo') else 'emitidaEn'
    for grupo,senales in _grupos_voltaje(vista):
        columnas=[f'{r}_{c}' for c,r in senales]
        valores=p.reindex(columns=columnas).apply(pd.to_numeric,errors='coerce')
        # Composición fija: no mezclar una media de dos/cuatro señales con una
        # de menos señales si falta alguna predicción en el mismo instante.
        valores=valores.where(np.isfinite(valores))
        validas=valores.notna().all(axis=1)
        if not validas.any():continue
        q=p.loc[validas,['emitidaEn','objetivoEn','modo']].copy()
        q['media']=valores.loc[validas].mean(axis=1)
        q=_cortes(q,eje,'media',10)
        if len(senales)==1:
            c,r=senales[0]
            nombre=f'R{r[-1]} · {c} previsto +60 s'
        elif grupo=='global':
            nombre='Media global prevista +60 s'
        else:
            nombre=f'Media prevista · canal {grupo.upper()} (+60 s)'
        n=len(columnas)
        color='#15803d' if grupo=='b' and vista.get('canal','Ambos')=='Ambos' else '#d97706'
        trazas.append(go.Scatter(x=_iso(q[eje]),y=q['media'],name=nombre,
            mode='lines+markers' if len(q)<200 else 'lines',
            marker=dict(size=3,symbol='circle-open'),
            line=dict(color=color,dash='dash' if grupo!='b' else 'dashdot',width=2.7),
            connectgaps=False,
            customdata=q[['emitidaEn','objetivoEn','modo']].astype(str).to_numpy(),
            hovertemplate=(f'{"Media prevista" if n>1 else "Voltaje previsto"}: %{{y:.3f}} V'
                           f'<br>Señales incluidas: {n}<br>Emisión: %{{customdata[0]}}'
                           '<br>Objetivo: %{customdata[1]}<br>Modo: %{customdata[2]}<extra></extra>')))
    return trazas


def _evaluar_voltajes(datos):
    """Misma regla temporal que el entrenamiento, con datos del intervalo analizado."""
    p=_predicciones(datos);df=pd.DataFrame(datos.get('mediciones',[]));filas=[]
    if p.empty or df.empty:return pd.DataFrame()
    df['time']=pd.to_datetime(df.time,format='ISO8601',utc=True)
    for c,r in COLORES:
        señal=f'{r}_{c}'
        if señal not in p:continue
        q=p.dropna(subset=[señal]).sort_values('objetivoEn')
        if q.empty:continue
        s=df.loc[df.ttc_channel.eq(c),['time',r]].dropna().sort_values('time')
        if s.empty:continue
        m=pd.merge_asof(q[['emitidaEn','objetivoEn',señal]],s.rename(columns={'time':'medidaEn',r:'real'}),
                        left_on='objetivoEn',right_on='medidaEn',direction='backward',tolerance=pd.Timedelta(seconds=30))
        ok=m.medidaEn.gt(m.emitidaEn)&m.objetivoEn.le(s.time.max())
        e=(m.loc[ok,señal]-m.loc[ok,'real']).to_numpy();n=len(e)
        filas.append({'Canal':c,'Receptor':f'R{r[-1]}','Pronósticos':len(q),'Evaluables':n,
                      'MAE (V)':round(float(np.abs(e).mean()),4) if n else None,
                      'RMSE (V)':round(float(np.sqrt(np.mean(e**2))),4) if n else None})
    return pd.DataFrame(filas)
