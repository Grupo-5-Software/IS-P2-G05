"""V2: anomalías y trasplante de episodios multicanal con donantes tempranos."""
import argparse, json, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from scripts._inyeccion_base import _leer, _guardar, _simular, COLUMNAS
from src.acceso_datos.lectorCSV import LectorCSV
from src.servidor._series import _eventos, TIPOS, RECEPTORES

def _donantes(df):
    s=df[df.measurement.eq('status')].copy(); s['racha']=s.value.ne(s.value.shift()).cumsum()
    return [(g.time.min(),g.time.max()) for _,g in s[s.value.eq(0)].groupby('racha') if len(g)>=8 and 50 <= (g.time.max()-g.time.min()).total_seconds() <= 180]

def _trasplantar(df, original, donantes, manifiesto, seed, n, bloque, particion, limites):
    rng=np.random.default_rng(seed); df=df.sort_values('time').reset_index(drop=True)
    t=df.time.astype('int64').to_numpy()/1e9; ot=original.time.astype('int64').to_numpy()/1e9
    reservas=[(pd.Timestamp(m['inicio']).timestamp()-600,pd.Timestamp(m['fin']).timestamp()+300) for m in manifiesto]
    eliminar=np.zeros(len(df),bool); fragmentos=[]; log=[]
    estado=df.measurement.eq('status').to_numpy(); val=df.value.to_numpy()
    for j in range(n+n//2):
        positivo=j<n; a,b=donantes[j%len(donantes)]
        origen_a=a-pd.Timedelta(seconds=90); origen_b=b+pd.Timedelta(seconds=120)
        if not positivo:
            dur=origen_b-origen_a; origen_b=a-pd.Timedelta(seconds=240); origen_a=origen_b-dur
        plantilla=original.iloc[slice(*np.searchsorted(ot,[origen_a.timestamp(),origen_b.timestamp()]))].copy()
        if plantilla.empty or (not positivo and plantilla.loc[plantilla.measurement.eq('status'),'value'].ne(1).any()): raise RuntimeError('Donante de control inválido')
        origen=plantilla.time.min(); escala=float(rng.uniform(.97,1.03)); duracion=(plantilla.time.max()-origen).total_seconds()*escala
        for intento in range(1200):
            centro=rng.uniform(max(t[0]+600,origen_b.timestamp()+600),t[-1]-900)
            lo=np.searchsorted(t,centro)
            while lo>0 and t[lo]-t[lo-1]<10: lo-=1
            inicio=t[lo]; fin=inicio+duracion
            if any(inicio-300<r and fin+300>l for l,r in reservas):continue
            l,r=np.searchsorted(t,[inicio-180,fin+180]); idx=np.arange(l,r)
            if len(idx)<30 or np.any(val[idx[estado[idx]]]!=1):continue
            sub=df.iloc[l:r]
            if any(g.value.diff().abs().ge(.5).any() for _,g in sub[sub.measurement.isin(RECEPTORES)].groupby(['measurement','ttc_channel'])):continue
            iz,de=np.searchsorted(t,[inicio,fin+1e-6]); nuevo=plantilla.copy()
            nuevo['time']=pd.Timestamp(inicio,unit='s',tz='UTC')+(nuevo.time-origen)*escala
            for (rec,can),grupo in nuevo[nuevo.measurement.isin(RECEPTORES)].groupby(['measurement','ttc_channel']):
                minimo,maximo=limites[(rec,can)]; factor=float(rng.uniform(.97,1.03)); med=float(grupo.value.median())
                nuevo.loc[grupo.index,'value']=np.clip(med+factor*(grupo.value-med),minimo,maximo)
            nuevo['ttc_id']=df.ttc_id.iloc[0]; nuevo['ttc_name']=df.ttc_name.iloc[0]
            tiempos=np.unique(np.r_[t[max(0,iz-1):iz],nuevo.time.astype('int64').to_numpy()/1e9,t[de:de+1]])
            if np.diff(tiempos).max(initial=0)>120:continue
            eliminar[iz:de]=True;fragmentos.append(nuevo);reservas.append((inicio-300,fin+300))
            occ=nuevo[nuevo.measurement.eq('status')&nuevo.value.eq(0)]
            log.append(dict(particion=particion,bloque=bloque,id=f'{bloque}-ocup-{j+1}',tipo='ocupacion',patron='plantilla_real' if positivo else 'control_empalme',incidencia=positivo,semilla=seed,donante_inicio=a.isoformat(),donante_fin=b.isoformat(),escala_temporal=escala,inicio=(occ.time.min() if positivo else nuevo.time.min()).isoformat(),fin=(occ.time.max() if positivo else nuevo.time.max()).isoformat(),inicio_fragmento=nuevo.time.min().isoformat(),fin_fragmento=nuevo.time.max().isoformat(),registros_reemplazados=de-iz,registros_insertados=len(nuevo)))
            break
        else: raise RuntimeError(f'No se encontró espacio para ocupación {bloque}/{j}')
    return pd.concat([df.loc[~eliminar],*fragmentos],ignore_index=True).sort_values('time',kind='stable')[COLUMNAS],log

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--csv',default='data/raw/TTC_4.csv');p.add_argument('--salida',default='data');args=p.parse_args()
    raiz=Path(args.salida);(raiz/'processed').mkdir(parents=True,exist_ok=True);(raiz/'synthetic').mkdir(parents=True,exist_ok=True)
    raw=_leer(args.csv); inst=raw.time.drop_duplicates().reset_index(drop=True);corte=inst.iloc[int(.8*len(inst))]
    train=raw[raw.time<corte];test=raw[raw.time>=corte]; limites={(r,c):(float(s.value.min()),float(s.value.max())) for (r,c),s in train[train.measurement.isin(RECEPTORES)].groupby(['measurement','ttc_channel'])}
    bordes=[train.time.min()+(corte-train.time.min())*i/4 for i in range(4)]+[corte]; don=_donantes(train[train.time<bordes[1]])
    if len(don)<6: raise RuntimeError('Se requieren seis donantes tempranos distintos')
    grupos=[don[:2],[don[2]],[don[3]],[don[4]],[don[5]]]
    meta={'csv_sha256':hashlib.sha256(Path(args.csv).read_bytes()).hexdigest(),'instantes_originales':len(inst),'instantes_train':int(train.time.nunique()),'instantes_test':int(test.time.nunique()),'corte_utc':corte.isoformat(),'bordes_cv':[b.isoformat() for b in bordes], 'limites_train':{f'{r}/{c}':v for (r,c),v in limites.items()},'semillas':{'train':[142,143,144,145],'test':1907},'donantes':[[a.isoformat() for a,b in g] for g in grupos],'particiones':{}}
    manifiesto=[];train_mod=[]
    for i in range(5):
        nombre='train' if i<4 else 'test';bloque=f'B{i}';df=train[(train.time>=bordes[i])&(train.time<bordes[i+1])] if i<4 else test;semilla=142+i if i<4 else 1907
        mod,log=_simular(df,limites,semilla,15,nombre)
        for j,m in enumerate(log):m['bloque']=bloque;m['id']=f'{bloque}-anom-{j+1}'
        mod,ocup=_trasplantar(mod,train,grupos[i],log,semilla+500,12,bloque,nombre,limites); manifiesto.extend(log+ocup)
        if i<4:train_mod.append(mod)
        else:test_mod=mod
        print(bloque,'anomalías/controles',len(log),'ocupaciones/controles',len(ocup),flush=True)
    for nombre,df,mod in [('train',train,pd.concat(train_mod)),('test',test,test_mod)]:
        real=raiz/'processed'/f'{nombre}_original.csv'; sin=raiz/'synthetic'/f'{nombre}_synthetic.csv';_guardar(df,real);_guardar(mod,sin);meta['particiones'][nombre]={}
        for etiqueta,ruta in [('original',real),('semisintetico',sin)]:
            serie=LectorCSV().leer(ruta,None); eventos=_eventos(serie);st=serie.dropna(subset=['estado']).drop_duplicates('time')
            meta['particiones'][nombre][etiqueta]={'registros':len(df) if etiqueta=='original' else len(mod),'eventos':{tipo:sum(e['tipo']==tipo for e in eventos) for tipo in TIPOS},'estados_ocupados':int(st.estado.eq(0).sum()),'entradas_ocupacion':int((st.estado.eq(0)&st.estado.shift().ne(0)).sum())}
            print(nombre,meta['particiones'][nombre],flush=True)
    pd.DataFrame(manifiesto).to_csv(raiz/'synthetic'/'incidencias_inyectadas.csv',index=False);(raiz/'synthetic'/'metadatos.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf-8')
if __name__=='__main__':main()
