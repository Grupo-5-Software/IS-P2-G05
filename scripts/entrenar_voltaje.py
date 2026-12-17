"""Entrenamiento/regresión temporal reproducible; no modifica los CSV ni clasificadores."""
import argparse
import hashlib
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from src.acceso_datos.lectorCSV import LectorCSV
from src.servidor._series import _caracteristicas, _eventos, HORIZONTE
from src.servidor._multicircuito import ANTERIOR
from src.servidor._voltaje import _variables_voltaje, _objetivos_voltaje, _estimar_voltaje, SENALES

ALGORITMOS=('Persistencia','RandomForestRegressor','HistGradientBoostingRegressor')
MODOS=('local','multicircuito_simulado')
UMBRAL_CAMBIO=.5
UMBRAL_ANTICIPO=.3
SEED=42

def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def _datos(ruta):
    s=LectorCSV().leer(ruta,None)
    objetivo=s.loc[s.ttc_id.eq('7')]
    anterior=s.loc[s.ttc_id.eq(ANTERIOR)]
    if objetivo.empty:
        raise ValueError('Falta el circuito objetivo 7')
    x=_caracteristicas(objetivo)
    local=_variables_voltaje(x)
    multi=_variables_voltaje(x,anterior) if not anterior.empty else None
    y=_objetivos_voltaje(objetivo,x)
    return objetivo, anterior, x, local, multi, y

def _modelo(n):
    if n=='RandomForestRegressor':
        return RandomForestRegressor(n_estimators=40,max_depth=10,min_samples_leaf=6,max_features=.65,n_jobs=2,random_state=SEED)
    return HistGradientBoostingRegressor(max_iter=70,max_leaf_nodes=19,min_samples_leaf=20,l2_regularization=.2,early_stopping=False,random_state=SEED)

def _ajustar(n,f,y,actual,mask):
    if n=='Persistencia':return None
    ix=np.flatnonzero(mask); cambio=np.abs(y-actual)>=UMBRAL_CAMBIO
    fuertes=ix[cambio[ix]]; normales=ix[~cambio[ix]]
    # Limitar coste de ajuste sin perder los cambios. Compensar el muestreo
    # de las ventanas normales y ponderar 6x los cambios fuertes.
    rng=np.random.default_rng(SEED)
    elegidos=rng.choice(normales,min(len(normales),9000),replace=False)
    sel=np.r_[fuertes,elegidos]; pesos=np.r_[np.full(len(fuertes),6.),np.full(len(elegidos),len(normales)/max(1,len(elegidos))) ]
    m=_modelo(n);m.fit(f.iloc[sel],y[sel],sample_weight=pesos);return m

def _medir(y,p,actual):
    y,p,actual=map(np.asarray,(y,p,actual));ok=np.isfinite(y)&np.isfinite(p)&np.isfinite(actual)
    y,p,actual=y[ok],p[ok],actual[ok];e=np.abs(y-p)
    cambio=np.abs(y-actual)>=UMBRAL_CAMBIO
    da=y-actual;dp=p-actual
    anticipa=(np.sign(da)==np.sign(dp))&(np.abs(dp)>=UMBRAL_ANTICIPO)
    return dict(n=int(len(y)),mae=float(e.mean()) if len(e) else None,rmse=float(np.sqrt(np.mean(e**2))) if len(e) else None,
                n_cambios=int(cambio.sum()),mae_cambios=float(e[cambio].mean()) if cambio.any() else None,
                aciertos_direccion_cambio=int((anticipa&cambio).sum()),falsos_cambios=int((~cambio & (np.abs(dp)>=UMBRAL_ANTICIPO)).sum()))

def _evaluar_eventos(serie,x,p):
    eventos=_eventos(serie);res={c:{'bajada':{'total':0,'evaluables':0,'anticipados':0,'adelantos_s':[]},'subida':{'total':0,'evaluables':0,'anticipados':0,'adelantos_s':[]}} for c in SENALES}
    for e in eventos:
        if e['tipo']!='salto_voltaje':continue
        c=f"{e['receptor']}_{e['canal']}";direccion='bajada' if e['actual']<e['anterior'] else 'subida';r=res[c][direccion];r['total']+=1
        t=e['momento'];indice=x.index[(x.index>=t-pd.Timedelta(seconds=HORIZONTE))&(x.index<t)]
        real=x.loc[indice,c+'_ultimo'];prev=p.loc[indice,c]
        # Se exige que la observación disponible aún corresponda al nivel previo.
        ok=prev.notna()&real.notna()&real.sub(e['anterior']).abs().lt(UMBRAL_ANTICIPO)
        if not ok.any():continue
        r['evaluables']+=1;delta=prev-real
        acierto=ok & (delta.le(-UMBRAL_ANTICIPO) if direccion=='bajada' else delta.ge(UMBRAL_ANTICIPO))
        if acierto.any():r['anticipados']+=1;r['adelantos_s'].append(float((t-indice[acierto.to_numpy()][0]).total_seconds()))
    return res

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--data',default='data');ap.add_argument('--models',default='models');ap.add_argument('--report',default='docs/ml/voltaje');a=ap.parse_args()
    d=Path(a.data);rep=Path(a.report);rep.mkdir(parents=True,exist_ok=True);modelos=Path(a.models);modelos.mkdir(parents=True,exist_ok=True)
    train=d/'simulacion_multicircuito/train_multicircuito.csv';test=d/'simulacion_multicircuito/test_multicircuito.csv'
    meta=json.loads((d/'synthetic/metadatos.json').read_text());bordes=pd.to_datetime(meta['bordes_cv'],format='ISO8601',utc=True)
    _,prev,x,local,multi,y=_datos(train);assert multi is not None
    bundle={'horizonte':HORIZONTE,'modelos':{m:{} for m in MODOS}}
    informe={'horizonte_s':HORIZONTE,'tolerancia_objetivo_s':30,'umbral_cambio_V':UMBRAL_CAMBIO,'umbral_anticipo_V':UMBRAL_ANTICIPO,
             'criterio':'0.6 MAE global + 0.4 MAE en cambios >=0.5 V (solo validación dentro de train)',
             'gap_s':780,'cv':{},'seleccion':{},'hash_train':_sha(train),'hash_test':_sha(test)}
    for modo,f in zip(MODOS,(local,multi)):
        informe['cv'][modo]={};informe['seleccion'][modo]={}
        disponible=np.ones(len(x),bool) if modo=='local' else f.anterior_estado.notna().to_numpy()
        for señal in SENALES:
            yy=y[señal].to_numpy();actual=x[señal+'_ultimo'].to_numpy();ok=np.isfinite(yy)&disponible
            cv={}
            for n in ALGORITMOS:
                ts=[];ps=[];acs=[];folds=[]
                for i in (1,2,3):
                    tr=ok&(x.index<bordes[i]-pd.Timedelta(seconds=780));va=ok&(x.index>=bordes[i])&(x.index<bordes[i+1]-pd.Timedelta(seconds=180))
                    m=_ajustar(n,f,yy,actual,tr);p=actual[va] if m is None else m.predict(f.loc[va]);ts.extend(yy[va]);ps.extend(p);acs.extend(actual[va]);folds.append(_medir(yy[va],p,actual[va]))
                r=_medir(ts,ps,acs);r['criterio']=.6*r['mae']+.4*(r['mae_cambios'] if r['mae_cambios'] is not None else r['mae']);r['folds']=folds;cv[n]=r
            n=min(cv,key=lambda k:cv[k]['criterio']);m=_ajustar(n,f,yy,actual,ok)
            bundle['modelos'][modo][señal]={'algoritmo':n,'modelo':m,'columnas':list(f.columns)}
            informe['cv'][modo][señal]=cv;informe['seleccion'][modo][señal]=n
            print(modo,señal,n,{k:round(v['criterio'],4) for k,v in cv.items()},flush=True)
    joblib.dump(bundle,modelos/'regresores_voltaje.joblib',compress=3)
    (rep/'seleccion_pre_evaluacion.json').write_text(json.dumps(informe,indent=2,ensure_ascii=False),encoding='utf-8')
    # El test se abre para evaluación sólo después de guardar la selección.
    serie,prev,x,local,multi,y=_datos(test);p,_=_estimar_voltaje(bundle,x,prev);pl,_=_estimar_voltaje(bundle,x)
    persistencia=x[[s+'_ultimo' for s in SENALES]].copy();persistencia.columns=SENALES
    informe['evaluacion']={}
    for nombre,pred in [('multicircuito_simulado',p),('local',pl),('persistencia',persistencia)]:
        r={s:_medir(y[s],pred[s],x[s+'_ultimo']) for s in SENALES};r['eventos']=_evaluar_eventos(serie,x,pred);informe['evaluacion'][nombre]=r
        print(nombre,{s:{k:v for k,v in r[s].items() if k in ('mae','rmse','mae_cambios','n')} for s in SENALES},flush=True)
    # Datos originales reservados: se usa exclusivamente el modelo local.
    original=d/'processed/test_original.csv'
    if original.is_file():
        s,_,xx,_,_,yy=_datos(original);pp,_=_estimar_voltaje(bundle,xx)
        informe['evaluacion_original_local']={c:_medir(yy[c],pp[c],xx[c+'_ultimo']) for c in SENALES}
        informe['evaluacion_original_persistencia']={c:_medir(yy[c],xx[c+'_ultimo'],xx[c+'_ultimo']) for c in SENALES}
    (rep/'metricas.json').write_text(json.dumps(informe,indent=2,ensure_ascii=False),encoding='utf-8')
    salida=pd.DataFrame({'emision':x.index,'objetivo':x.index+pd.Timedelta(seconds=HORIZONTE)})
    for s in SENALES:
        salida[s+'_real_cercano']=y[s].to_numpy();salida[s+'_predicho']=p[s].to_numpy();salida[s+'_local']=pl[s].to_numpy();salida[s+'_persistencia']=persistencia[s].to_numpy()
    salida.to_csv(rep/'predicciones_test.csv',index=False)
    print('Entrenamiento y evaluación finalizados',flush=True)

if __name__=='__main__':main()
