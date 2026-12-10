"""Entrenamiento y evaluación temporal de dos clasificadores independientes."""
import argparse
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, precision_recall_curve, precision_score,
    recall_score, f1_score, confusion_matrix)
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from src.acceso_datos.lectorCSV import LectorCSV
from src.servidor._series import _caracteristicas, _etiquetas, _eventos, TIPOS, HORIZONTE, PASO

SEMILLA=42

def _dataset(ruta):
    serie=LectorCSV().leer(ruta,None)
    if serie.ttc_id.nunique()!=1:
        raise ValueError('Este experimento está definido para TTC_4 (un circuito).')
    eventos=_eventos(serie)
    x=_caracteristicas(serie)
    # Un bloqueo cuyo inicio cae al final necesita 120 segundos extra para etiquetarlo.
    fin=serie.time.max()-pd.Timedelta(seconds=120)
    y=_etiquetas(x.index,eventos,fin)
    return x.loc[y.index].astype('float32'), y.astype('int8'), eventos

def _modelo(nombre):
    imp=SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True)
    if nombre=='RandomForest':
        return make_pipeline(imp,RandomForestClassifier(n_estimators=64,max_depth=10,min_samples_leaf=4,
            class_weight='balanced_subsample',random_state=SEMILLA,n_jobs=2))
    return make_pipeline(imp,StandardScaler(),LogisticRegression(class_weight='balanced',max_iter=500,
        solver='lbfgs',random_state=SEMILLA))

def _muestra(y,semilla):
    """Submuestreo exclusivo de negativos del fold de entrenamiento (20:1)."""
    pos=np.flatnonzero(y==1); neg=np.flatnonzero(y==0)
    if not len(pos) or not len(neg): raise ValueError('Fold sin ambas clases')
    rng=np.random.default_rng(semilla)
    n=min(len(neg),20*len(pos)); return np.sort(np.r_[pos,rng.choice(neg,n,replace=False)])

def _umbral(y,p):
    pr,re,th=precision_recall_curve(y,p)
    f=np.divide(2*pr[:-1]*re[:-1],pr[:-1]+re[:-1],out=np.zeros(len(th)),where=pr[:-1]+re[:-1]>0)
    return float(th[np.argmax(f)])

def _metricas(y,p,u):
    a=p>=u; tn,fp,fn,tp=confusion_matrix(y,a,labels=[0,1]).ravel(); positivos=int(np.count_nonzero(y))
    return {'ventanas':len(y),'positivas':positivos,'umbral':float(u),'TN':int(tn),'FP':int(fp),'FN':int(fn),'TP':int(tp),
        'precision':float(precision_score(y,a,zero_division=0)) if a.any() else None,
        'recall':float(recall_score(y,a)) if positivos else None,
        'f1':float(f1_score(y,a,zero_division=0)) if positivos else None,
        'average_precision':float(average_precision_score(y,p)) if positivos and positivos<len(y) else None,
        'ventanas_falsa_alarma_por_hora':float(fp/(len(y)*PASO/3600))}

def _eventos_metricas(indice,p,u,eventos,tipo,manifiesto):
    alarmas=indice[p>=u]; resultados=[]
    for e in eventos:
        if e['tipo']!=tipo: continue
        t=e['inicio']; previo=indice[(indice>=t-pd.Timedelta(seconds=HORIZONTE))&(indice<t)]
        if not len(previo): continue
        aviso=alarmas[(alarmas>=t-pd.Timedelta(seconds=HORIZONTE))&(alarmas<t)]
        patron='original'
        if manifiesto is not None:
            for m in manifiesto:
                if m['tipo']==tipo and abs((pd.Timestamp(m['inicio'])-t).total_seconds())<.001:
                    patron=m['patron'];break
        resultados.append({'inicio':t.isoformat(),'tipo':tipo,'patron':patron,'anticipado':bool(len(aviso)),
                           'anticipacion_segundos':float((t-aviso[0]).total_seconds()) if len(aviso) else None})
    aciertos=[r['anticipacion_segundos'] for r in resultados if r['anticipado']]
    return {'eventos_evaluables':len(resultados),'anticipados':len(aciertos),'recall_eventos':len(aciertos)/len(resultados) if resultados else None,
        'anticipacion_media_segundos':float(np.mean(aciertos)) if aciertos else None,'detalle':resultados}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--data',default='data');p.add_argument('--modelos',default='models');p.add_argument('--resultados',default='docs/ml');args=p.parse_args()
    data=Path(args.data);modelos=Path(args.modelos);res=Path(args.resultados);modelos.mkdir(parents=True,exist_ok=True);res.mkdir(parents=True,exist_ok=True)
    x,y,_=_dataset(data/'synthetic'/'train_synthetic.csv')
    print('Entrenamiento:',x.shape, 'positivos',y.sum().to_dict(),flush=True)
    reporte={'sklearn':sklearn.__version__,'semilla':SEMILLA,'paso_segundos':PASO,'horizonte_segundos':HORIZONTE,
             'ventanas_train':len(x),'caracteristicas':len(x.columns),'positivas_train':y.sum().to_dict(),
             'cv':{},'evaluacion':{},'muestreo':'Hasta 20 negativos por positivo exclusivamente al ajustar modelos.'}
    bundle={'modelos':{},'umbrales':{},'columnas':list(x.columns),'horizonte':HORIZONTE,'paso':PASO,'sklearn':sklearn.__version__}
    # 300s entre train y validación: historia 120s + horizonte 60s + confirmación de bloqueo 120s.
    cv=TimeSeriesSplit(n_splits=3,gap=300//PASO)
    for tipo in TIPOS:
        reporte['cv'][tipo]={}
        yy=y[tipo].to_numpy()
        for nombre in ('RandomForest','RegresionLogistica'):
            oof=[]; verdad=[]; folds=[]
            for fold,(tr,va) in enumerate(cv.split(x),1):
                if len(np.unique(yy[tr]))<2:
                    folds.append({'fold':fold,'omitido':'entrenamiento sin ambas clases'});continue
                elegidos=tr[_muestra(yy[tr],SEMILLA+fold)]
                m=_modelo(nombre);m.fit(x.iloc[elegidos],yy[elegidos]);pred=m.predict_proba(x.iloc[va])[:,1]
                oof.extend(pred);verdad.extend(yy[va]);folds.append({'fold':fold,'train_inicio':x.index[tr[0]].isoformat(),'train_fin':x.index[tr[-1]].isoformat(),'validacion_inicio':x.index[va[0]].isoformat(),'validacion_fin':x.index[va[-1]].isoformat(),
                    'train_ventanas':len(tr),'train_muestreadas':len(elegidos),'validacion':len(va),'positivas_validacion':int(np.count_nonzero(yy[va])),
                    'average_precision':float(average_precision_score(yy[va],pred)) if yy[va].any() else None})
                print(tipo,nombre,'fold',fold,folds[-1]['average_precision'],flush=True)
            if not verdad or not any(verdad): raise RuntimeError(f'No hay positivos de validación para {tipo}')
            verdad=np.array(verdad);oof=np.array(oof);umbral=_umbral(verdad,oof)
            reporte['cv'][tipo][nombre]={'folds':folds,'oof':_metricas(verdad,oof,umbral)}
            if nombre=='RandomForest':
                seleccion=_muestra(yy,SEMILLA);m=_modelo(nombre);m.fit(x.iloc[seleccion],yy[seleccion]);bundle['modelos'][tipo]=m;bundle['umbrales'][tipo]=umbral
                reporte['cv'][tipo][nombre]['ajuste_final_ventanas']=len(seleccion)
    joblib.dump(bundle,modelos/'random_forests.joblib',compress=3)
    del x,y
    man=pd.read_csv(data/'synthetic'/'incidencias_inyectadas.csv');man=man[(man.particion=='test')&man.incidencia].to_dict('records')
    for nombre,ruta in [('original',data/'processed'/'test_original.csv'),('semisintetico',data/'synthetic'/'test_synthetic.csv')]:
        x,y,eventos=_dataset(ruta);x=x.reindex(columns=bundle['columnas']);predicciones=pd.DataFrame({'time':x.index});reporte['evaluacion'][nombre]={}
        for tipo in TIPOS:
            proba=bundle['modelos'][tipo].predict_proba(x)[:,1];u=bundle['umbrales'][tipo]
            predicciones[tipo+'_real']=y[tipo].to_numpy();predicciones[tipo+'_probabilidad']=proba;predicciones[tipo+'_aviso']=proba>=u
            informe=_metricas(y[tipo].to_numpy(),proba,u);informe.update(_eventos_metricas(x.index,proba,u,eventos,tipo,man if nombre=='semisintetico' else None))
            reporte['evaluacion'][nombre][tipo]=informe
            print(nombre,tipo,{k:v for k,v in informe.items() if k!='detalle'},flush=True)
        predicciones.to_csv(res/f'predicciones_{nombre}.csv',index=False)
    (res/'metricas.json').write_text(json.dumps(reporte,indent=2,ensure_ascii=False),encoding='utf-8')
    print('Entrenamiento y evaluación terminados.',flush=True)

if __name__=='__main__':main()
