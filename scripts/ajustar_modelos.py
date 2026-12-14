"""Ajuste final con datos y folds V2 congelados. Test reutilizado: descriptivo."""
import argparse,json
from pathlib import Path
import joblib,numpy as np,pandas as pd
from sklearn.ensemble import ExtraTreesClassifier,RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from scripts.entrenar_modelos import _dataset,_muestra,_metricas,_ap,_umbral,_eventos_metricas,_transiciones,GAP,SEMILLA
from src.servidor._series import OBJETIVOS,TIPOS,HORIZONTE,_puntuacion

def _columnas(x,tipo,nombre):
    if nombre=='ExtraTrees':return list(x.columns)
    if tipo=='bloqueo_prolongado':return [c for c in x if c.startswith(('edad_','conteo_','intervalo_','rafaga','n_ultima_rafaga')) or c.endswith('_edad')]
    return [c for c in x if c.startswith(('voltage','diferencia_','estado','duracion_estado','edad_estado'))]

def _modelo(nombre):
    cls=ExtraTreesClassifier if nombre=='ExtraTrees' else RandomForestClassifier
    return make_pipeline(SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True),cls(n_estimators=96,max_depth=12,min_samples_leaf=3,class_weight='balanced',random_state=SEMILLA,n_jobs=2))

def _ajustar(nombre,x,y,indices,semilla):
    if nombre!='RFCondicional':
        sel=indices[_muestra(y[indices],semilla)];m=_modelo(nombre);m.fit(x.iloc[sel],y[sel]);return m
    modelos={}
    for estado in (0,1):
        ix=indices[x.estado_ultimo.iloc[indices].eq(estado).to_numpy()]
        if len(np.unique(y[ix]))<2:
            modelos[estado]=float(np.mean(y[ix])) if len(ix) else float(1-estado)
        else:
            sel=ix[_muestra(y[ix],semilla)];m=_modelo(nombre);m.fit(x.iloc[sel],y[sel]);modelos[estado]=m
    return modelos

def _predecir(m,x):
    if not isinstance(m,dict):return m.predict_proba(x)[:,1]
    p=np.zeros(len(x))
    for estado in (0,1):
        mask=x.estado_ultimo.eq(estado).to_numpy();modelo=m[estado]
        if mask.any():p[mask]=modelo if isinstance(modelo,float) else modelo.predict_proba(x.loc[mask])[:,1]
    return p

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--data',default='data');p.add_argument('--base',default='models/random_forests.joblib');p.add_argument('--informe-base',default='docs/ml/metricas.json');p.add_argument('--salida',default='models/modelos_ajuste.joblib');p.add_argument('--resultados',default='docs/ml/ajuste_final');a=p.parse_args()
    root=Path(a.data);res=Path(a.resultados);res.mkdir(parents=True,exist_ok=True)
    base=json.loads(Path(a.informe_base).read_text());bundle=joblib.load(a.base);bundle['columnas_por_objetivo']={};bundle['version_ajuste']=1
    bordes=pd.to_datetime(json.loads((root/'synthetic/metadatos.json').read_text())['bordes_cv'],format='ISO8601',utc=True)
    x,y,_,_=_dataset(root/'synthetic/train_synthetic.csv')
    reporte={'criterio':'Igual que V2: AP OOF; ocupación promedio de AP global y AP con estado actual libre. Umbral maximiza F1 OOF. Selección antes de consultar evaluación.','candidatos':{},'seleccion':{},'evaluacion':{},'advertencia':'Test V2 reutilizado: comparación descriptiva, no validación independiente. No se modifican los datos.'}
    for tipo in OBJETIVOS:
        yy=y[tipo].to_numpy();valid=np.isfinite(yy); ganador=bundle['algoritmos'][tipo];score=base['cv'][tipo][ganador]['criterio_seleccion'];mejor=None
        resultados={'V2':{'algoritmo':ganador,'criterio_seleccion':score,'oof':base['cv'][tipo][ganador]['oof']}}
        for nombre in ('ExtraTrees','RFEspecialista','RFCondicional') if tipo=='estado_ocupacion' else ('ExtraTrees','RFEspecialista'):
            cols=_columnas(x,tipo,nombre);xx=x[cols];truth=[];pred=[];libres=[];folds=[]
            for f in (1,2,3):
                tr=np.flatnonzero(valid&(x.index<bordes[f]-pd.Timedelta(seconds=GAP)));va=np.flatnonzero(valid&(x.index>=bordes[f])&(x.index<bordes[f+1]-pd.Timedelta(seconds=HORIZONTE+120)))
                m=_ajustar(nombre,xx,yy,tr,SEMILLA+f);prob=_predecir(m,xx.iloc[va])
                truth.extend(yy[va]);pred.extend(prob);libres.extend(x.iloc[va].estado_ultimo.eq(1));folds.append(_ap(yy[va],prob))
            truth=np.array(truth);pred=np.array(pred);libres=np.array(libres,dtype=bool);u=_umbral(truth,pred);met=_metricas(truth,pred,u);crit=met['average_precision'] or 0
            ap_libre=_ap(truth[libres],pred[libres]) if tipo=='estado_ocupacion' else None
            if ap_libre is not None:crit=(crit+ap_libre)/2
            resultados[nombre]={'criterio_seleccion':crit,'oof':met,'ap_estado_actual_libre':ap_libre,'ap_folds':folds,'n_caracteristicas':len(cols)}
            print(tipo,nombre,crit,met['f1'],flush=True)
            if crit>score:score=crit;mejor=(nombre,cols,u)
        if mejor:
            nombre,cols,u=mejor;m=_ajustar(nombre,x[cols],yy,np.flatnonzero(valid),SEMILLA);bundle['modelos'][tipo]=m;bundle['columnas_por_objetivo'][tipo]=cols;bundle['umbrales'][tipo]=u;bundle['algoritmos'][tipo]=nombre
        reporte['candidatos'][tipo]=resultados;reporte['seleccion'][tipo]=bundle['algoritmos'][tipo];print('SELECCION',tipo,bundle['algoritmos'][tipo],flush=True)
    joblib.dump(bundle,a.salida,compress=3);(res/'seleccion_pre_evaluacion.json').write_text(json.dumps(reporte,indent=2,ensure_ascii=False),encoding='utf-8')
    del x,y
    man=pd.read_csv(root/'synthetic/incidencias_inyectadas.csv');man=man[(man.particion=='test')&man.incidencia].to_dict('records')
    for nombre,ruta in [('original',root/'processed/test_original.csv'),('semisintetico',root/'synthetic/test_synthetic.csv')]:
        x,y,eventos,serie=_dataset(ruta);x=x.reindex(columns=bundle['columnas']);preds=pd.DataFrame({'time':x.index,'objetivo_estado':x.index+pd.Timedelta(seconds=HORIZONTE),'estado_actual':x.estado_ultimo.to_numpy()});reporte['evaluacion'][nombre]={}
        for tipo in OBJETIVOS:
            prob=_puntuacion(bundle,tipo,x);u=bundle['umbrales'][tipo];v=y[tipo].notna().to_numpy();yy=y[tipo].to_numpy();inf=_metricas(yy[v],prob[v],u)
            preds[tipo+'_real']=yy;preds[tipo+'_probabilidad']=prob;preds[tipo+'_aviso']=prob>=u
            if tipo in TIPOS:
                inf.update(_eventos_metricas(x.index[v],prob[v],u,eventos,tipo,man if nombre=='semisintetico' else None))
                if nombre=='semisintetico':inf['inyectados']=_eventos_metricas(x.index[v],prob[v],u,[{'tipo':m['tipo'],'inicio':pd.Timestamp(m['inicio'])} for m in man if m['tipo']==tipo],tipo,man)
            else:
                inf['transiciones']=_transiciones(serie,x.loc[v],prob[v],u);preds['estado_predicho']=np.where(prob>=u,0,1)
            reporte['evaluacion'][nombre][tipo]=inf;print('EVAL',nombre,tipo,{k:inf[k] for k in ('TP','FP','FN','f1','average_precision')},flush=True)
        preds.to_csv(res/f'predicciones_{nombre}.csv',index=False)
    (res/'metricas.json').write_text(json.dumps(reporte,indent=2,ensure_ascii=False),encoding='utf-8')
if __name__=='__main__':main()
