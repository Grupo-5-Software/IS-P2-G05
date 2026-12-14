"""Sensor anterior SIM-ANTERIOR-7: hipótesis de simulación, no sensor real."""
import numpy as np
import pandas as pd
ANTERIOR='SIM-ANTERIOR-7'

def _variables_anterior(x, anterior):
    s=anterior.dropna(subset=['estado']).sort_values('time').drop_duplicates('time')
    t=pd.DatetimeIndex(s.time).as_unit('ns').asi8;g=x.index.as_unit('ns').asi8;v=s.estado.to_numpy(dtype=float)
    if not len(t): raise ValueError('Sensor anterior sin estados')
    pos=np.searchsorted(t,g,side='right')-1;seguro=np.maximum(pos,0);edad=(g-t[seguro])/1e9;valido=(pos>=0)&(edad<=15)
    cambios=np.r_[True,v[1:]!=v[:-1]]
    def desde(est):
        eventos=t[cambios&(v==est)];ix=np.searchsorted(eventos,g,side='right')-1
        if not len(eventos):return np.full(len(g),600.)
        return np.where(ix>=0,np.minimum((g-eventos[np.maximum(ix,0)])/1e9,600),600)
    return pd.DataFrame({'anterior_estado':np.where(valido,v[seguro],np.nan),'anterior_edad':np.where(valido,edad,np.nan),'anterior_desde_entrada':np.where(valido,desde(0),np.nan),'anterior_desde_salida':np.where(valido,desde(1),np.nan),'estado_local':x.estado_ultimo.astype(float),'duracion_local':x.duracion_estado,'edad_local':x.edad_estado},index=x.index)

def _puntuar_multicircuito(bundle,x,anterior):
    f=_variables_anterior(x,anterior);valido=f.anterior_estado.notna().to_numpy();p=np.full(len(x),np.nan)
    if valido.any():p[valido]=bundle['modelo'].predict_proba(f.loc[valido,bundle['columnas']])[:,1]
    return p
