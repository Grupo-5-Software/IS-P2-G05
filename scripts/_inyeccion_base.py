"""Simulación semisintética reproducible; conserva intacto el CSV original."""
import argparse
import json
from pathlib import Path
import hashlib
import numpy as np
import pandas as pd
from src.acceso_datos.lectorCSV import LectorCSV
from src.servidor._series import _eventos, TIPOS, RECEPTORES

COLUMNAS=['measurement','time','ttc_channel','ttc_id','ttc_name','value']

def _guardar(df,ruta):
    copia=df.copy()
    copia['time']=copia.time.map(lambda x:x.isoformat())
    copia.to_csv(ruta,index=False)

def _leer(ruta):
    df=pd.read_csv(ruta,dtype={'ttc_id':str,'ttc_name':str})
    df['time']=pd.to_datetime(df.time,format='ISO8601',utc=True)
    return df.sort_values('time',kind='stable').reset_index(drop=True)

def _simular(df, limites, semilla, n, particion):
    """Inyección y controles en ventanas normales separadas por guardas temporales."""
    rng=np.random.default_rng(semilla)
    df=df.reset_index(drop=True).copy()
    t=df.time.astype('int64').to_numpy()/1e9
    v=df.value.to_numpy(dtype=float,copy=True)
    conservar=np.ones(len(df),dtype=bool)
    circuito=df.ttc_id.to_numpy(); medidas=df.measurement.to_numpy(); canales=df.ttc_channel.to_numpy()
    manifiesto=[]; reservas=[]; ids=list(df.ttc_id.unique()); plan=[]
    for tipo in TIPOS:
        patrones=['repentino','deriva','inestabilidad'] if tipo==TIPOS[0] else ['repentino','intermitencia','intermitencia']
        plan.extend((tipo,patrones[i%3],True) for i in range(n))
        plan.extend((tipo,patrones[1+i%2],False) for i in range(max(1,n//2)))
    rng.shuffle(plan)
    for j,(tipo,patron,positivo) in enumerate(plan):
        aceptado=False
        for intento in range(500):
            idd=str(rng.choice(ids)); centro=float(rng.uniform(t[0]+600,t[-1]-900))
            pre=float(rng.integers(180,301) if tipo==TIPOS[1] else rng.integers(90,181)) if patron!='repentino' else 0.
            dur=float(rng.integers(150,361)) if tipo==TIPOS[1] and positivo else float(rng.integers(30,91))
            a=centro-pre-180; b=centro+dur+180
            if any(idd==d and a<r and b>l for d,l,r in reservas): continue
            lo,hi=np.searchsorted(t,[a,b]); idx=np.arange(lo,hi); idx=idx[circuito[idx]==idd]
            if len(idx)<30: continue
            est=idx[medidas[idx]=='status']
            if len(est)<15 or np.any(v[est]!=1) or np.max(np.diff(t[est]),initial=0)>100: continue
            normal=True
            for receptor in RECEPTORES:
                for canal in ('a','b'):
                    q=idx[(medidas[idx]==receptor)&(canales[idx]==canal)]
                    if len(q)<10 or np.max(np.abs(np.diff(v[q])),initial=0)>=0.5-1e-12: normal=False
            if not normal: continue
            datos={'particion':particion,'id':f'{particion}-{j+1:03d}','ttc_id':idd,'tipo':tipo,
                   'patron':patron,'incidencia':positivo,'semilla':semilla,'precursor_segundos':pre,
                   'duracion_programada_segundos':dur}
            if tipo==TIPOS[0]:
                receptor=str(rng.choice(RECEPTORES)); canal=str(rng.choice(['a','b']))
                q=idx[(medidas[idx]==receptor)&(canales[idx]==canal)]; qt=t[q]; base=v[q].copy(); nuevo=base.copy()
                k=int(np.searchsorted(qt,centro))
                if k<2 or k>=len(q)-2: continue
                inicio=qt[k]; minimo,maximo=limites[(receptor,canal)]
                amp=float(rng.uniform(.55,.9)) if positivo else float(rng.uniform(.12,.28))
                signo=-1 if base[k-1]-amp>=minimo else 1
                if not minimo<=base[k-1]+signo*amp<=maximo: continue
                antes=(qt>=inicio-pre)&(qt<inicio) if pre else np.zeros(len(q),bool)
                intensidad=float(rng.uniform(.08,.20))
                if antes.any():
                    progreso=(qt[antes]-(inicio-pre))/pre
                    if patron=='deriva': nuevo[antes]+=signo*intensidad*progreso
                    else: nuevo[antes]+=rng.normal(0,intensidad,len(progreso))*progreso
                medio=(qt>=inicio)&(qt<inicio+dur)
                objetivo=nuevo[k-1]+signo*amp; desplaz=objetivo-base[k]
                nuevo[medio]+=desplaz
                rec=(qt>=inicio+dur)&(qt<inicio+dur+45)
                nuevo[rec]+=desplaz*(1-(qt[rec]-inicio-dur)/45)
                nuevo=np.clip(nuevo,minimo,maximo)
                saltos=np.flatnonzero(np.abs(np.diff(nuevo))>=.5-1e-12)+1
                if positivo and (len(saltos)!=1 or saltos[0]!=k or abs(nuevo[k]-nuevo[k-1])<.5): continue
                if not positivo and len(saltos): continue
                v[q]=nuevo
                datos.update(canal=canal,receptor=receptor,amplitud_objetivo=amp,
                             intensidad_precursor=intensidad,delta_real=float(abs(nuevo[k]-nuevo[k-1])),
                             inicio=df.time.iloc[q[k]].isoformat(),
                             fin=pd.Timestamp(inicio+dur+45,unit='s',tz='UTC').isoformat(),
                             registros_afectados=int(np.count_nonzero(nuevo!=base)))
            else:
                inicio=centro; retirar=np.zeros(len(idx),dtype=bool)
                if patron!='repentino':
                    prev=np.unique(t[idx[(t[idx]>=inicio-pre)&(t[idx]<inicio)]])
                    rafagas=np.split(prev,np.flatnonzero(np.diff(prev)>10)+1)
                    rafagas=[r for r in rafagas if len(r)>=2][-3:]
                    for frac,rafaga in zip(np.linspace(.25,.75,len(rafagas)),rafagas):
                        k=max(1,int(len(rafaga)*frac))
                        perdidos=rng.choice(rafaga,size=min(k,len(rafaga)-1),replace=False)
                        retirar|=np.isin(t[idx],perdidos)
                retirar|=(t[idx]>=inicio)&(t[idx]<inicio+dur)
                tiempos=np.unique(t[idx[~retirar]]); gaps=np.diff(tiempos); largos=np.flatnonzero(gaps>120)
                if positivo and len(largos)!=1: continue
                if not positivo and len(largos): continue
                if positivo:
                    k=largos[0]; ini_real=tiempos[k]; fin_real=tiempos[k+1]; gap=gaps[k]
                    if not (ini_real<=inicio<fin_real): continue
                    i0=idx[~retirar][np.searchsorted(t[idx[~retirar]],ini_real)]
                    i1=idx[~retirar][np.searchsorted(t[idx[~retirar]],fin_real)]
                    inicio_iso=df.time.iloc[i0].isoformat(); fin_iso=df.time.iloc[i1].isoformat()
                else:
                    ini_real=inicio; fin_real=inicio+dur; gap=float(gaps.max(initial=0))
                    inicio_iso=pd.Timestamp(ini_real,unit='s',tz='UTC').isoformat(); fin_iso=pd.Timestamp(fin_real,unit='s',tz='UTC').isoformat()
                conservar[idx[retirar]]=False
                datos.update(inicio=inicio_iso,fin=fin_iso,duracion_observada_segundos=float(gap),registros_afectados=int(retirar.sum()))
            reservas.append((idd,a,b)); manifiesto.append(datos); aceptado=True; break
        if not aceptado: raise RuntimeError(f'No se encontró ventana admisible para {particion}: {tipo}/{patron}/{positivo}')
    df['value']=v
    return df.loc[conservar,COLUMNAS],manifiesto

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--csv',default='data/raw/TTC_4.csv');p.add_argument('--salida',default='data')
    p.add_argument('--eventos-train',type=int,default=60);p.add_argument('--eventos-test',type=int,default=15)
    args=p.parse_args(); raiz=Path(args.salida); (raiz/'processed').mkdir(parents=True,exist_ok=True);(raiz/'synthetic').mkdir(parents=True,exist_ok=True)
    original=_leer(args.csv)
    instantes=original.time.drop_duplicates().sort_values().reset_index(drop=True); corte=instantes.iloc[int(.8*len(instantes))]
    train=original[original.time<corte]; test=original[original.time>=corte]
    limites={(r,c):(float(s.value.min()),float(s.value.max())) for (r,c),s in train[train.measurement.isin(RECEPTORES)].groupby(['measurement','ttc_channel'])}
    meta={'csv_sha256':hashlib.sha256(Path(args.csv).read_bytes()).hexdigest(),'instantes_originales':len(instantes),
          'instantes_train':int(train.time.nunique()),'instantes_test':int(test.time.nunique()),'corte_utc':corte.isoformat(),
          'limites_train':{f'{r}/{c}':v for (r,c),v in limites.items()},'semillas':{'train':42,'test':907},'particiones':{}}
    manifiesto=[]
    for nombre,df,seed,n in [('train',train,42,args.eventos_train),('test',test,907,args.eventos_test)]:
        real=raiz/'processed'/f'{nombre}_original.csv'; sintetico=raiz/'synthetic'/f'{nombre}_synthetic.csv'
        _guardar(df,real); mod,log=_simular(df,limites,seed,n,nombre); _guardar(mod,sintetico); manifiesto.extend(log)
        datos={}
        for etiqueta,ruta in [('original',real),('semisintetico',sintetico)]:
            serie=LectorCSV().leer(ruta,None); eventos=_eventos(serie)
            datos[etiqueta]={'registros':int(len(df) if etiqueta=='original' else len(mod)),
                             'eventos':{tipo:sum(e['tipo']==tipo for e in eventos) for tipo in TIPOS}}
        meta['particiones'][nombre]=datos
        print(nombre,datos,flush=True)
    pd.DataFrame(manifiesto).to_csv(raiz/'synthetic'/'incidencias_inyectadas.csv',index=False)
    (raiz/'synthetic'/'metadatos.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf-8')
    print('Generación completada:',len(manifiesto),'eventos y controles.',flush=True)

if __name__=='__main__':main()
