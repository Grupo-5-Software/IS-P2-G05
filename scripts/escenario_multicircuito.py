"""Simula estados de otro circuito a partir de un calendario de paso latente.
La señal simulada no constituye nueva evidencia ferroviaria real."""
import argparse,json
from pathlib import Path
import joblib,numpy as np,pandas as pd
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from src.acceso_datos.lectorCSV import LectorCSV
from src.servidor._series import _caracteristicas,_estado_futuro,_puntuacion
from src.servidor._multicircuito import ANTERIOR,_variables_anterior
from scripts.entrenar_modelos import _metricas,_transiciones,_muestra,_umbral,_ap
COLS=['measurement','time','ttc_channel','ttc_id','ttc_name','value']
def simular(ruta,salida,seed):
    raw=pd.read_csv(ruta);raw.time=pd.to_datetime(raw.time,format='ISO8601',utc=True)
    s=raw[raw.measurement.eq('status')].sort_values('time');s=s.loc[s.value.ne(s.value.shift())]
    rng=np.random.default_rng(seed);grid=pd.date_range(raw.time.min().ceil('5s'),raw.time.max().floor('5s'),freq='5s');ns=grid.as_unit('ns').asi8;state=np.ones(len(grid),int);logs=[];reservas=[]
    entradas=s.loc[s.value.eq(0),'time'].tolist()
    for t in entradas:
        lead=int(rng.integers(50,101));dur=int(rng.integers(30,81));a=t-pd.Timedelta(seconds=lead);b=a+pd.Timedelta(seconds=dur);observado=bool(rng.random()>=.05)
        if observado:state[(ns>=a.value)&(ns<b.value)]=0;reservas.append((a,b))
        logs.append(dict(tipo='paso_simulado',entrada_objetivo=t.isoformat(),inicio_anterior=a.isoformat(),fin_anterior=b.isoformat(),observado=observado,adelanto_s=lead))
    for j in range(max(1,len(entradas)//4)):
        for intento in range(500):
            a=grid[int(rng.integers(0,len(grid)-40))];b=a+pd.Timedelta(seconds=int(rng.integers(30,81)))
            if any(abs((a-t).total_seconds())<240 for t in entradas) or any(a<d and b>c for c,d in reservas):continue
            state[(ns>=a.value)&(ns<b.value)]=0;reservas.append((a,b));logs.append(dict(tipo='control_sin_llegada',entrada_objetivo=None,inicio_anterior=a.isoformat(),fin_anterior=b.isoformat(),observado=True,adelanto_s=None));break
        else:raise RuntimeError('No se pudo colocar control')
    keep=rng.random(len(grid))>=.02;up=pd.DataFrame({'measurement':'status','time':grid[keep],'ttc_channel':'ALL','ttc_id':ANTERIOR,'ttc_name':'SIMULADO','value':state[keep]})
    out=pd.concat([raw[COLS],up[COLS]],ignore_index=True).sort_values(['time','ttc_id'],kind='stable');out.time=out.time.map(lambda t:t.isoformat().replace('+00:00','Z'));out.to_csv(salida,index=False);return logs

def datos(ruta):
    s=LectorCSV().leer(ruta,None);target=s[s.ttc_id.eq('7')];prev=s[s.ttc_id.eq(ANTERIOR)];x=_caracteristicas(target);f=_variables_anterior(x,prev);y=_estado_futuro(target,x.index);y.loc[x.edad_estado.gt(90)|x.estado_ultimo.isna()|f.anterior_estado.isna()]=np.nan;return x,f,y,target

def modelo(n):
    if n=='RF':return make_pipeline(SimpleImputer(strategy='median'),RandomForestClassifier(n_estimators=96,max_depth=8,min_samples_leaf=8,class_weight='balanced_subsample',random_state=42,n_jobs=2))
    if n=='HGB':return HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,min_samples_leaf=20,class_weight='balanced',random_state=42,early_stopping=False)
    return make_pipeline(SimpleImputer(strategy='median'),StandardScaler(),LogisticRegression(class_weight='balanced',max_iter=500))

def main():
    p=argparse.ArgumentParser();p.add_argument('--data',default='data');p.add_argument('--models',default='models');p.add_argument('--report',default='docs/ml/multicircuito');a=p.parse_args();d=Path(a.data);out=d/'simulacion_multicircuito';out.mkdir(parents=True,exist_ok=True);rep=Path(a.report);rep.mkdir(parents=True,exist_ok=True)
    meta=json.loads((d/'synthetic/metadatos.json').read_text());bordes=pd.to_datetime(meta['bordes_cv'],format='ISO8601',utc=True);manifest=[]
    for nombre,seed in [('train',46381),('test',88217)]:
        ruta=d/'synthetic'/f'{nombre}_synthetic.csv';dest=out/f'{nombre}_multicircuito.csv';logs=simular(ruta,dest,seed);manifest.extend([{**r,'particion':nombre,'semilla':seed} for r in logs]);print(nombre,len(logs),flush=True)
    pd.DataFrame(manifest).to_csv(rep/'manifiesto_sensor_simulado.csv',index=False)
    x,f,y,_=datos(out/'train_multicircuito.csv');yy=y.to_numpy();ok=y.notna().to_numpy();report={'hipotesis':'Sensor anterior simulado con tiempos de llegada 50-100 s, controles y pérdidas. Etiquetas objetivo de V2 sin cambios. No evidencia real de otro sensor.','cv':{}}
    for n in ('RF','HGB','Logistica'):
        truth=[];scores=[];free=[]
        for i in (1,2,3):
            tr=np.flatnonzero(ok&(x.index<bordes[i]-pd.Timedelta(seconds=780)));va=np.flatnonzero(ok&(x.index>=bordes[i])&(x.index<bordes[i+1]-pd.Timedelta(seconds=180)));sel=tr[_muestra(yy[tr],42+i)];m=modelo(n);m.fit(f.iloc[sel],yy[sel]);pred=m.predict_proba(f.iloc[va])[:,1];truth.extend(yy[va]);scores.extend(pred);free.extend(x.estado_ultimo.iloc[va].eq(1));print(n,i,_ap(yy[va],pred),flush=True)
        truth=np.array(truth);scores=np.array(scores);free=np.array(free);u=_umbral(truth,scores);metric=_metricas(truth,scores,u);apfree=_ap(truth[free],scores[free]);report['cv'][n]={'metricas':metric,'AP_libre':apfree,'criterio':(metric['average_precision']+apfree)/2}
    ganador=max(report['cv'],key=lambda n:report['cv'][n]['criterio']);u=report['cv'][ganador]['metricas']['umbral'];idx=np.flatnonzero(ok);sel=idx[_muestra(yy[idx],42)];m=modelo(ganador);m.fit(f.iloc[sel],yy[sel]);bundle={'modelo':m,'columnas':list(f.columns),'umbral':u,'algoritmo':ganador,'horizonte':60};joblib.dump(bundle,Path(a.models)/'estado_multicircuito_sim.joblib',compress=3);report['seleccion']=ganador;report['umbral']=u;(rep/'seleccion_pre_evaluacion.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    x,f,y,s=datos(out/'test_multicircuito.csv');ok=y.notna().to_numpy();xf=x.loc[ok];yf=y.loc[ok].to_numpy();p=m.predict_proba(f.loc[ok])[:,1];base=joblib.load(Path(a.models)/'modelos_ajuste.joblib');pb=_puntuacion(base,'estado_ocupacion',xf.reindex(columns=base['columnas']));ub=base['umbrales']['estado_ocupacion'];report['evaluacion']={}
    for nombre,score,umbral in [('multicircuito',p,u),('un_circuito',pb,ub),('persistencia',xf.estado_ultimo.eq(0).to_numpy(dtype=float),.5)]:
        report['evaluacion'][nombre]={'metricas':_metricas(yf,score,umbral),'transiciones':_transiciones(s,xf,score,umbral)};print(nombre,report['evaluacion'][nombre]['metricas'],{k:v for k,v in report['evaluacion'][nombre]['transiciones'].items() if k!='detalle'},flush=True)
    (rep/'metricas.json').write_text(json.dumps(report,indent=2),encoding='utf-8');pd.DataFrame({'emision':xf.index,'objetivo':xf.index+pd.Timedelta(seconds=60),'estado_real':1-yf,'estado_predicho':np.where(p>=u,0,1),'estado_predicho_un_circuito':np.where(pb>=ub,0,1),'puntuacion':p}).to_csv(rep/'predicciones.csv',index=False)
if __name__=='__main__':main()
