"""V2: comparación cronológica de tres predictores y persistencia.
Los umbrales y la elección de modelos se congelan antes de evaluar B4.
"""
import argparse,json
from pathlib import Path
import joblib,numpy as np,pandas as pd,sklearn
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score,precision_recall_curve,precision_score,recall_score,f1_score,confusion_matrix
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from src.acceso_datos.lectorCSV import LectorCSV
from src.servidor._series import (_caracteristicas,_etiquetas,_eventos,_estado_futuro,_persistencia,_puntuacion,OBJETIVOS,TIPOS,HORIZONTE,PASO,MAX_EDAD_ESTADO,HISTORIA_MAX)
SEMILLA=42
NOMBRES=('Persistencia','RegresionLogistica','RandomForest','HistGradientBoosting')
GAP=HISTORIA_MAX+HORIZONTE+120

def _dataset(ruta):
    serie=LectorCSV().leer(ruta,None)
    if serie.ttc_id.nunique()!=1: raise ValueError('Experimento definido para un circuito')
    eventos=_eventos(serie);x=_caracteristicas(serie)
    y=_etiquetas(x.index,eventos,serie.time.max()-pd.Timedelta(seconds=120)).astype(float)
    x=x.loc[y.index].astype('float32');y['estado_ocupacion']=_estado_futuro(serie,x.index)
    y.loc[x.edad_estado.gt(MAX_EDAD_ESTADO)|x.estado_ultimo.isna(),'estado_ocupacion']=np.nan
    return x,y,eventos,serie

def _modelo(nombre):
    imp=SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True)
    if nombre=='RandomForest': return make_pipeline(imp,RandomForestClassifier(n_estimators=64,max_depth=10,min_samples_leaf=4,class_weight='balanced_subsample',random_state=SEMILLA,n_jobs=2))
    if nombre=='HistGradientBoosting': return HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,min_samples_leaf=20,l2_regularization=1,class_weight='balanced',early_stopping=False,random_state=SEMILLA)
    if nombre=='RegresionLogistica': return make_pipeline(imp,StandardScaler(),LogisticRegression(class_weight='balanced',max_iter=400,random_state=SEMILLA))
    raise ValueError(nombre)

def _muestra(y,semilla):
    pos=np.flatnonzero(y==1);neg=np.flatnonzero(y==0)
    if not len(pos) or not len(neg): raise ValueError('Sin ambas clases')
    rng=np.random.default_rng(semilla);return np.sort(np.r_[pos,rng.choice(neg,min(len(neg),20*len(pos)),replace=False)])

def _ap(y,p): return float(average_precision_score(y,p)) if len(y) and 0<np.sum(y)<len(y) else None

def _umbral(y,p):
    pr,re,th=precision_recall_curve(y,p);f=np.divide(2*pr[:-1]*re[:-1],pr[:-1]+re[:-1],out=np.zeros(len(th)),where=pr[:-1]+re[:-1]>0)
    return float(th[np.argmax(f)])

def _metricas(y,p,u):
    a=p>=u;tn,fp,fn,tp=confusion_matrix(y,a,labels=[0,1]).ravel();positivos=int(np.count_nonzero(y))
    return dict(ventanas=len(y),positivas=positivos,umbral=float(u),TN=int(tn),FP=int(fp),FN=int(fn),TP=int(tp),precision=float(precision_score(y,a,zero_division=0)) if a.any() else None,recall=float(recall_score(y,a)) if positivos else None,f1=float(f1_score(y,a,zero_division=0)) if positivos else None,average_precision=_ap(y,p),ventanas_falsa_alarma_por_hora=float(fp/(len(y)*PASO/3600)) if len(y) else None)

def _eventos_metricas(indice,p,u,eventos,tipo,manifiesto):
    alarmas=indice[p>=u]; resultados=[]
    for e in eventos:
        if e['tipo']!=tipo:continue
        t=e['inicio']; previo=indice[(indice>=t-pd.Timedelta(seconds=HORIZONTE))&(indice<t)]
        if not len(previo):continue
        aviso=alarmas[(alarmas>=t-pd.Timedelta(seconds=HORIZONTE))&(alarmas<t)]
        patron='no_identificado'
        if manifiesto is not None:
            for m in manifiesto:
                if m['tipo']==tipo and abs((pd.Timestamp(m['inicio'])-t).total_seconds())<.001:patron=m['patron'];break
        resultados.append(dict(inicio=t.isoformat(),tipo=tipo,patron=patron,anticipado=bool(len(aviso)),anticipacion_segundos=float((t-aviso[0]).total_seconds()) if len(aviso) else None))
    aciertos=[r['anticipacion_segundos'] for r in resultados if r['anticipado']]
    return dict(eventos_evaluables=len(resultados),anticipados=len(aciertos),recall_eventos=len(aciertos)/len(resultados) if resultados else None,anticipacion_media_segundos=float(np.mean(aciertos)) if aciertos else None,detalle=resultados)

def _transiciones(serie,x,p,u):
    s=serie.dropna(subset=['estado']).drop_duplicates('time').sort_values('time');s=s.loc[s.estado.ne(s.estado.shift())].iloc[1:]
    detalle=[];pred=np.where(p>=u,0,1)
    for t,estado in zip(s.time,s.estado):
        mask=(x.index>=t-pd.Timedelta(seconds=HORIZONTE))&(x.index<t)&x.estado_ultimo.eq(1-estado).to_numpy()
        if not mask.any():continue
        avisos=x.index[mask&(pred==estado)];detalle.append(dict(momento=t.isoformat(),estado=int(estado),anticipada=bool(len(avisos)),anticipacion_segundos=float((t-avisos[0]).total_seconds()) if len(avisos) else None))
    out={}
    for estado,nombre in [(0,'entradas'),(1,'salidas')]:
        g=[d for d in detalle if d['estado']==estado];a=[d['anticipacion_segundos'] for d in g if d['anticipada']]
        out[nombre]=dict(evaluables=len(g),anticipadas=len(a),recall=len(a)/len(g) if g else None,anticipacion_media_segundos=float(np.mean(a)) if a else None)
    out['detalle']=detalle;return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--data',default='data');p.add_argument('--modelos',default='models');p.add_argument('--resultados',default='docs/ml');args=p.parse_args()
    data=Path(args.data);modelos=Path(args.modelos);res=Path(args.resultados);modelos.mkdir(parents=True,exist_ok=True);res.mkdir(parents=True,exist_ok=True)
    meta=json.loads((data/'synthetic/metadatos.json').read_text());bordes=pd.to_datetime(meta['bordes_cv'],format='ISO8601',utc=True)
    x,y,_,_=_dataset(data/'synthetic/train_synthetic.csv')
    reporte=dict(sklearn=sklearn.__version__,semilla=SEMILLA,paso_segundos=PASO,horizonte_segundos=HORIZONTE,gap_segundos=GAP,ventanas_train=len(x),caracteristicas=len(x.columns),positivas_train=y.sum().astype(int).to_dict(),cv={},evaluacion={},criterio='AP OOF para incidencias; promedio AP OOF global y AP con estado actual libre para ocupación. Umbral F1 OOF (persistencia fijo 0.5).')
    bundle=dict(modelos={},umbrales={},algoritmos={},columnas=list(x.columns),horizonte=HORIZONTE,paso=PASO,sklearn=sklearn.__version__,version=2)
    print('Train',x.shape,y.sum().to_dict(),flush=True)
    for tipo in OBJETIVOS:
        yy=y[tipo].to_numpy();valido=np.isfinite(yy);resultados={};reporte['cv'][tipo]=resultados
        for nombre in NOMBRES:
            verdad=[];oof=[];libres=[];folds=[]
            for fold in (1,2,3):
                tr=np.flatnonzero(valido&(x.index<bordes[fold]-pd.Timedelta(seconds=GAP)));va=np.flatnonzero(valido&(x.index>=bordes[fold])&(x.index<bordes[fold+1]-pd.Timedelta(seconds=HORIZONTE+120)))
                if len(np.unique(yy[tr]))<2: raise RuntimeError(f'Fold {fold} sin clases para {tipo}')
                if nombre=='Persistencia':pred=_persistencia(x.iloc[va],tipo);n=len(tr)
                else:
                    elegidos=tr[_muestra(yy[tr],SEMILLA+fold)];m=_modelo(nombre);m.fit(x.iloc[elegidos],yy[elegidos]);pred=m.predict_proba(x.iloc[va])[:,1];n=len(elegidos)
                verdad.extend(yy[va]);oof.extend(pred);libres.extend(x.iloc[va].estado_ultimo.eq(1));folds.append(dict(fold=fold,train_fin=x.index[tr[-1]].isoformat(),validacion_inicio=x.index[va[0]].isoformat(),validacion_fin=x.index[va[-1]].isoformat(),train_ajuste=n,validacion=len(va),positivos=int(yy[va].sum()),average_precision=_ap(yy[va],pred)))
                print(tipo,nombre,fold,folds[-1]['average_precision'],flush=True)
            verdad=np.array(verdad);oof=np.array(oof);libres=np.array(libres,dtype=bool);u=.5 if nombre=='Persistencia' else _umbral(verdad,oof);met=_metricas(verdad,oof,u)
            ap_libre=_ap(verdad[libres],oof[libres]) if tipo=='estado_ocupacion' else None
            score=met['average_precision'] or 0
            if tipo=='estado_ocupacion' and ap_libre is not None:score=(score+ap_libre)/2
            resultados[nombre]=dict(folds=folds,oof=met,ap_estado_actual_libre=ap_libre,criterio_seleccion=score)
        ganador=max(NOMBRES,key=lambda n:resultados[n]['criterio_seleccion']);bundle['algoritmos'][tipo]=ganador;bundle['umbrales'][tipo]=resultados[ganador]['oof']['umbral']
        if ganador!='Persistencia':
            indices=np.flatnonzero(valido);elegidos=indices[_muestra(yy[indices],SEMILLA)];m=_modelo(ganador);m.fit(x.iloc[elegidos],yy[elegidos]);bundle['modelos'][tipo]=m
        else:bundle['modelos'][tipo]=None
        print('Seleccionado',tipo,ganador,bundle['umbrales'][tipo],flush=True)
    reporte['seleccion']=bundle['algoritmos'];joblib.dump(bundle,modelos/'random_forests.joblib',compress=3)
    del x,y
    # El test original se usó en V1; los escenarios V2 son nuevos, no un holdout real nuevo.
    man=pd.read_csv(data/'synthetic/incidencias_inyectadas.csv');man=man[(man.particion=='test')&man.incidencia].to_dict('records')
    for nombre,ruta in [('original',data/'processed/test_original.csv'),('semisintetico',data/'synthetic/test_synthetic.csv')]:
        x,y,eventos,serie=_dataset(ruta);x=x.reindex(columns=bundle['columnas']);preds=pd.DataFrame({'time':x.index,'objetivo_estado':x.index+pd.Timedelta(seconds=HORIZONTE),'estado_actual':x.estado_ultimo.to_numpy()});reporte['evaluacion'][nombre]={}
        for tipo in OBJETIVOS:
            proba=_puntuacion(bundle,tipo,x);u=bundle['umbrales'][tipo];valido=y[tipo].notna().to_numpy();yy=y[tipo].to_numpy();preds[tipo+'_real']=yy;preds[tipo+'_probabilidad']=proba;preds[tipo+'_aviso']=proba>=u
            informe=_metricas(yy[valido],proba[valido],u);informe['baseline_persistencia']=_metricas(yy[valido],_persistencia(x.loc[valido],tipo),.5)
            if tipo in TIPOS:
                informe.update(_eventos_metricas(x.index[valido],proba[valido],u,eventos,tipo,man if nombre=='semisintetico' else None))
                if nombre=='semisintetico':
                    # Solo incidencias explícitamente inyectadas, aparte de los saltos por ocupación.
                    propios=[{'tipo':m['tipo'],'inicio':pd.Timestamp(m['inicio'])} for m in man if m['tipo']==tipo]
                    informe['inyectados']=_eventos_metricas(x.index[valido],proba[valido],u,propios,tipo,man)
            else:
                informe['transiciones']=_transiciones(serie,x.loc[valido],proba[valido],u)
                informe['transiciones_persistencia']=_transiciones(serie,x.loc[valido],_persistencia(x.loc[valido],tipo),.5)
                preds['estado_predicho']=np.where(proba>=u,0,1);preds['estado_futuro_observado_proxy']=1-yy
            reporte['evaluacion'][nombre][tipo]=informe
            print(nombre,tipo,{k:v for k,v in informe.items() if k not in ('detalle','transiciones','transiciones_persistencia','inyectados','baseline_persistencia')},flush=True)
        preds.to_csv(res/f'predicciones_{nombre}.csv',index=False)
    (res/'metricas.json').write_text(json.dumps(reporte,indent=2,ensure_ascii=False),encoding='utf-8');print('Finalizado',flush=True)
if __name__=='__main__':main()
