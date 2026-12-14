"""Funciones privadas compartidas por MotorML y el entrenamiento offline."""
from decimal import Decimal
from hashlib import sha256
import numpy as np
import pandas as pd

TIPOS = ('salto_voltaje', 'bloqueo_prolongado')
OBJETIVOS = (*TIPOS, 'estado_ocupacion')
MAX_EDAD_ESTADO = 90
HISTORIA_MAX = 600
RECEPTORES = ('voltageReceiver1', 'voltageReceiver2')
CANALES = ('a', 'b')
PASO = 10
HORIZONTE = 60
VENTANAS = (30, 60, 120)

def _salto(anterior, actual):
    if pd.isna(anterior) or pd.isna(actual):
        return False
    return abs(Decimal(str(actual)) - Decimal(str(anterior))) >= Decimal('0.5')

def _id(*partes):
    return sha256('|'.join(map(str, partes)).encode()).hexdigest()[:24]

def _eventos(serie, hasta=None):
    """Eventos observables, con instante de inicio y de confirmación distintos."""
    if serie.empty:
        return []
    datos = serie.sort_values('time')
    if hasta is not None:
        datos = datos.loc[datos.time <= hasta]
    eventos = []
    for dispositivo, grupo in datos.groupby('ttc_id'):
        dispositivo = str(dispositivo)
        for canal in CANALES:
            sub = grupo.loc[grupo.ttc_channel == canal]
            for receptor in RECEPTORES:
                s = sub[['time', receptor]].dropna().sort_values('time')
                anterior = s[receptor].shift()
                candidatas = (s[receptor] - anterior).abs().ge(0.5 - 1e-12).fillna(False)
                for t, a, b in zip(s.loc[candidatas, 'time'], anterior[candidatas], s.loc[candidatas, receptor]):
                    if _salto(a, b):
                        eventos.append(dict(id=_id(dispositivo, TIPOS[0], canal, receptor, t),
                            idDispositivo=dispositivo, tipo=TIPOS[0], momento=t, inicio=t,
                            canal=canal, receptor=receptor, anterior=float(a), actual=float(b),
                            diferencia=float(abs(Decimal(str(b))-Decimal(str(a))))))
        tiempos = pd.DatetimeIndex(grupo.time.drop_duplicates().sort_values())
        pares = list(zip(tiempos[:-1], tiempos[1:]))
        if hasta is not None and len(tiempos) and hasta > tiempos[-1]:
            pares.append((tiempos[-1], hasta))
        for inicio, fin in pares:
            duracion = (fin-inicio).total_seconds()
            if fin-inicio > pd.Timedelta(seconds=120):
                confirmacion = inicio + pd.Timedelta(seconds=120, nanoseconds=1)
                eventos.append(dict(id=_id(dispositivo, TIPOS[1], inicio), idDispositivo=dispositivo,
                    tipo=TIPOS[1], momento=confirmacion, inicio=inicio,
                    duracionSegundos=duracion))
    return sorted(eventos, key=lambda e:(e['momento'],e['id']))

def _agregados(s, rejilla, prefijo):
    """Intervalos (t-10s,t], y ventanas causales de 30, 60 y 120 s."""
    s = s.astype(float).sort_index()
    r = s.resample(f'{PASO}s', label='right', closed='right')
    n = r.count().reindex(rejilla, fill_value=0).astype(float)
    suma = r.sum().reindex(rejilla, fill_value=0)
    cuadrados = s.pow(2).resample(f'{PASO}s', label='right', closed='right').sum().reindex(rejilla, fill_value=0)
    minimo = r.min().reindex(rejilla); maximo = r.max().reindex(rejilla)
    ultimo = r.last().reindex(rejilla).ffill()
    delta = s.diff().abs().resample(f'{PASO}s', label='right', closed='right').max().reindex(rejilla)
    f = {f'{prefijo}_ultimo':ultimo}
    for w in VENTANAS:
        k = w//PASO
        cuenta = n.rolling(k, min_periods=1).sum()
        total = suma.rolling(k, min_periods=1).sum()
        media = total / cuenta.replace(0,np.nan)
        var = (cuadrados.rolling(k,min_periods=1).sum()/cuenta.replace(0,np.nan)-media**2).clip(lower=0)
        f.update({f'{prefijo}_n_{w}':cuenta, f'{prefijo}_media_{w}':media,
                  f'{prefijo}_std_{w}':np.sqrt(var), f'{prefijo}_min_{w}':minimo.rolling(k,min_periods=1).min(),
                  f'{prefijo}_max_{w}':maximo.rolling(k,min_periods=1).max(),
                  f'{prefijo}_delta_{w}':delta.rolling(k,min_periods=1).max(),
                  f'{prefijo}_tendencia_{w}':(ultimo-ultimo.shift(k))/w})
    return f

def _edad(tiempos, rejilla):
    if not len(tiempos):
        return np.full(len(rejilla), np.nan)
    ts = pd.DatetimeIndex(tiempos).as_unit('ns').asi8
    g = rejilla.as_unit('ns').asi8
    pos = np.searchsorted(ts,g,side='right')-1
    return np.where(pos>=0,(g-ts[np.maximum(pos,0)])/1e9,np.nan)

def _caracteristicas(serie, fin=None):
    """Un circuito por llamada; filas en una rejilla UTC de diez segundos."""
    if serie.empty:
        return pd.DataFrame()
    if serie.ttc_id.nunique()!=1:
        raise ValueError('MotorML requiere un circuito por análisis')
    serie = serie.sort_values('time')
    if fin is None: fin = serie.time.max()
    serie = serie.loc[serie.time <= fin]
    if serie.empty: return pd.DataFrame()
    inicio = serie.time.min().ceil(f'{PASO}s')
    rejilla = pd.date_range(inicio, fin.floor(f'{PASO}s'), freq=f'{PASO}s')
    if not len(rejilla): return pd.DataFrame()
    tiempos = pd.DatetimeIndex(serie.time.drop_duplicates())
    f = {'edad_dispositivo': _edad(tiempos, rejilla)}
    pulsos = pd.Series(1., index=tiempos)
    n = pulsos.resample(f'{PASO}s',label='right',closed='right').count().reindex(rejilla,fill_value=0)
    for w in VENTANAS:
        f[f'conteo_{w}'] = n.rolling(w//PASO,min_periods=1).sum()
    intervalos = tiempos.to_series().diff().dt.total_seconds().dropna()
    f.update(_agregados(intervalos,rejilla,'intervalo'))
    estados = serie.dropna(subset=['estado']).drop_duplicates('time').set_index('time').estado
    f.update(_agregados(estados,rejilla,'estado'))
    f['edad_estado'] = _edad(estados.index,rejilla)
    for canal in CANALES:
        sub = serie.loc[serie.ttc_channel.eq(canal)]
        for receptor in RECEPTORES:
            s = sub.dropna(subset=[receptor]).set_index('time')[receptor]
            pref = f'{receptor}_{canal}'
            f.update(_agregados(s,rejilla,pref))
            f[f'{pref}_edad'] = _edad(s.index,rejilla)
        f[f'diferencia_{canal}'] = f[f'{RECEPTORES[0]}_{canal}_ultimo']-f[f'{RECEPTORES[1]}_{canal}_ultimo']
    # Ráfagas: los grupos se separan por silencios superiores a 10 s.
    # Una ráfaga solo cuenta como completada después de 10 s de silencio.
    ts=pd.Series(tiempos,index=tiempos)
    grupos=ts.diff().dt.total_seconds().gt(10).cumsum()
    raf=ts.groupby(grupos).agg(['min','max','size'])
    inicios=pd.DatetimeIndex(raf['min']); fin_raf=pd.DatetimeIndex(raf['max'])+pd.Timedelta(seconds=10)
    f['edad_rafaga']=_edad(inicios,rejilla)
    f['n_ultima_rafaga']=pd.Series(raf['size'].to_numpy(),index=fin_raf).reindex(rejilla,method='ffill')
    for w in (60,120,300):
        g=rejilla.as_unit('ns').asi8; r=inicios.as_unit('ns').asi8
        f[f'rafagas_{w}']=np.searchsorted(r,g,side='right')-np.searchsorted(r,g-w*10**9,side='right')
    # Duración del último estado conocido, acotada para evitar memoria ilimitada.
    cambios=estados.index[estados.ne(estados.shift())]
    f['duracion_estado']=np.minimum(_edad(cambios,rejilla),HISTORIA_MAX)
    x = pd.DataFrame(f,index=rejilla).replace([np.inf,-np.inf],np.nan)
    # Normalización causal local: cambios relativos, no niveles absolutos entre días.
    for canal in CANALES:
        for receptor in RECEPTORES:
            pref=f'{receptor}_{canal}'; ultimo=x[f'{pref}_ultimo']
            base=ultimo.rolling(HISTORIA_MAX//PASO,min_periods=3).median()
            x[f'{pref}_relativo']=ultimo-base
            x[f'{pref}_media_relativa_30']=x[f'{pref}_media_30']-base
    x['rafaga_relativa']=x.n_ultima_rafaga-x.n_ultima_rafaga.rolling(HISTORIA_MAX//PASO,min_periods=3).median()
    return x.loc[x.index >= serie.time.min()+pd.Timedelta(seconds=max(VENTANAS))]

def _etiquetas(indice,eventos,fin):
    """Solo onset futuro; no se etiqueta el final sin horizonte observable."""
    g = indice.as_unit('ns').asi8
    y = pd.DataFrame(index=indice)
    for tipo in TIPOS:
        e = np.array(sorted(pd.Timestamp(v['inicio']).value for v in eventos if v['tipo']==tipo),dtype=np.int64)
        pos = np.searchsorted(e,g,side='right')
        y[tipo] = (pos < len(e)) & ((np.r_[e,np.iinfo(np.int64).max][pos]) <= g+HORIZONTE*10**9)
    return y.loc[y.index <= fin-pd.Timedelta(seconds=HORIZONTE)]


def _estado_futuro(serie, indice, horizonte=HORIZONTE):
    """Etiqueta proxy: último status observado hasta t+h, posterior a t.
    No presupone estado continuo durante ausencia de datos. Desconocidos = NaN.
    """
    s=serie.dropna(subset=['estado']).drop_duplicates('time').sort_values('time')
    g=indice.as_unit('ns').asi8; objetivo=g+horizonte*10**9
    ts=pd.DatetimeIndex(s.time).as_unit('ns').asi8
    if not len(ts): return pd.Series(np.nan,index=indice,dtype=float)
    pos=np.searchsorted(ts,objetivo,side='right')-1; seguro=np.maximum(pos,0)
    valido=(pos>=0)&(ts[seguro]>g)&(objetivo-ts[seguro]<=MAX_EDAD_ESTADO*10**9)&(objetivo<=ts[-1])
    return pd.Series(np.where(valido,1-s.estado.to_numpy(dtype=float)[seguro],np.nan),index=indice)

def _persistencia(x,tipo):
    """Referencia sin ajuste: estado actual o condición de incidencia reciente."""
    if tipo=='estado_ocupacion': return x.estado_ultimo.eq(0).to_numpy(dtype=float)
    if tipo=='bloqueo_prolongado': return x.edad_dispositivo.gt(120).to_numpy(dtype=float)
    cols=[f'{r}_{c}_delta_30' for r in RECEPTORES for c in CANALES]
    return x[cols].max(axis=1).ge(.5-1e-12).to_numpy(dtype=float)

def _puntuacion(bundle,tipo,x):
    if bundle.get('algoritmos',{}).get(tipo)=='Persistencia': return _persistencia(x,tipo)
    columnas=bundle.get('columnas_por_objetivo',{}).get(tipo)
    if columnas is not None: x=x.reindex(columns=columnas)
    modelo=bundle['modelos'][tipo]
    if isinstance(modelo,dict):
        p=np.zeros(len(x))
        for estado in (0,1):
            mask=x.estado_ultimo.eq(estado).to_numpy();m=modelo[estado]
            if mask.any(): p[mask]=m if isinstance(m,float) else m.predict_proba(x.loc[mask])[:,1]
        return p
    return modelo.predict_proba(x)[:,1]
