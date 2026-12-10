"""Regresión D-01 y nuevos contratos de V2; sin alterar los modelos persistidos."""
import io,json,sys,types,importlib,ast,zipfile
from pathlib import Path
import pandas as pd,numpy as np,pytest
from src.servidor._series import _estado_futuro,_caracteristicas,PASO,HORIZONTE
from src.servidor.dispositivo import Dispositivo
from src.servidor.aPIREST import APIREST
from src.servidor.motorML import MotorML
from src.acceso_datos.lectorCSV import LectorCSV
from test_v1_integracion import BASE,csv_flujo

def test_ultima_emision_no_futura_ni_obsoleta():
    d=Dispositivo(); t=BASE+pd.Timedelta(seconds=150)
    d.registrarResultados([], [{'id':'a','tipo':'salto_voltaje','emitidaEn':t},{'id':'b','tipo':'salto_voltaje','emitidaEn':t+pd.Timedelta(seconds=10)}])
    assert [p['id'] for p in d.consultarResultados(t+pd.Timedelta(seconds=5))['predichas']]==['a']
    assert [p['id'] for p in d.consultarResultados(t+pd.Timedelta(seconds=10))['predichas']]==['b']
    assert d.consultarResultados(t+pd.Timedelta(seconds=20))['predichas']==[]
    assert d.consultarResultados(t-pd.Timedelta(seconds=1))['predichas']==[]

def test_estado_predicho_y_fecha_objetivo():
    api=APIREST();api.importar(io.BytesIO(csv_flujo()),None);t=BASE+pd.Timedelta(seconds=155)
    p=api.analizar('7',t.isoformat())['predichas'];estado=[e for e in p if e['tipo']=='estado_ocupacion'];assert len(estado)==1
    e=estado[0];assert e['emitidaEn']<=t<e['objetivoEn'];assert (e['objetivoEn']-e['emitidaEn']).total_seconds()==HORIZONTE
    assert e['estadoPredicho'] in (0,1);assert e['estadoPredicho']==(0 if e['probabilidadOcupacion']>=e['umbral'] else 1)
    g=api.consultarGráfica('7',t.isoformat());assert len(g['predichas'])==len(p)
    assert not api.consultarPublicaciones('g')

def test_estado_desconocido_sin_medicion_futura():
    serie=pd.DataFrame({'time':pd.DatetimeIndex([BASE,BASE+pd.Timedelta(seconds=20),BASE+pd.Timedelta(seconds=200)]),'estado':[1,0,1]})
    indice=pd.DatetimeIndex([BASE,BASE+pd.Timedelta(seconds=20),BASE+pd.Timedelta(seconds=100),BASE+pd.Timedelta(seconds=190)])
    y=_estado_futuro(serie,indice)
    assert y.iloc[0]==1;assert y.iloc[1:].isna().all()

def test_estado_no_emite_durante_ausencia_prolongada():
    serie=LectorCSV().leer(io.BytesIO(csv_flujo()),None);motor=MotorML()
    r=motor.predecir(serie,(BASE+pd.Timedelta(seconds=280),BASE+pd.Timedelta(seconds=310)))
    assert not any(v['tipo']=='estado_ocupacion' for v in r)

def test_causalidad_rafagas_y_normalizacion():
    serie=LectorCSV().leer(io.BytesIO(csv_flujo()),None);x=_caracteristicas(serie)
    for seg in (145,170,260,315):
        y=_caracteristicas(serie,BASE+pd.Timedelta(seconds=seg));pd.testing.assert_frame_equal(x.loc[y.index],y)

def test_donantes_anteriores_y_separados():
    meta=json.loads(Path('data/synthetic/metadatos.json').read_text());m=pd.read_csv('data/synthetic/incidencias_inyectadas.csv');ocup=m[m.tipo.eq('ocupacion')]
    grupos=[set(g) for g in meta['donantes']];assert all(not a&b for i,a in enumerate(grupos) for b in grupos[i+1:])
    assert all(pd.Timestamp(d)<pd.Timestamp(meta['bordes_cv'][1]) for g in grupos for d in g)
    assert (pd.to_datetime(ocup.donante_fin,format='ISO8601',utc=True)<pd.to_datetime(ocup.inicio_fragmento,format='ISO8601',utc=True)).all()
    for bloque,g in ocup.groupby('bloque'):
        assert set(g.donante_inicio)==grupos[int(bloque[1:])]

def test_modelo_tres_objetivos_y_cv_temporal():
    r=json.loads(Path('docs/ml/metricas.json').read_text());assert set(r['seleccion'])=={'estado_ocupacion','salto_voltaje','bloqueo_prolongado'}
    assert all(set(m)=={'Persistencia','RegresionLogistica','RandomForest','HistGradientBoosting'} for m in r['cv'].values())
    for modelos in r['cv'].values():
        for modelo in modelos.values():
            for f in modelo['folds']:
                assert (pd.Timestamp(f['validacion_inicio'])-pd.Timestamp(f['train_fin'])).total_seconds()>=r['gap_segundos']

def test_firmas_originales():
    with zipfile.ZipFile('uml/src_staruml_original.zip') as z:
        for n in z.namelist():
            if not n.endswith('.py') or n.endswith('__init__.py'):continue
            original=ast.parse(z.read(n).decode('utf-8-sig'));nuevo=ast.parse(Path(n.replace('Acceso a datos','acceso_datos')).read_text())
            for c in [x for x in original.body if isinstance(x,ast.ClassDef)]:
                c2=next(x for x in nuevo.body if isinstance(x,ast.ClassDef) and x.name==c.name)
                orig={f.name:ast.dump(f.args,include_attributes=False) for f in c.body if isinstance(f,ast.FunctionDef)}
                act={f.name:ast.dump(f.args,include_attributes=False) for f in c2.body if isinstance(f,ast.FunctionDef) and f.name in orig};assert orig==act

def test_grafica_plotly_estado_emision(monkeypatch):
    # Prueba aislada del trazado, no de la ejecución Streamlit real.
    fake=types.SimpleNamespace(checkbox=lambda *a,**k:False,caption=lambda *a,**k:None,download_button=lambda *a,**k:None,plotly_chart=lambda *a,**k:None)
    monkeypatch.setitem(sys.modules,'streamlit',fake)
    mod=importlib.import_module('src.cliente.vistaWeb');monkeypatch.setattr(mod,'st',fake)
    t=BASE+pd.Timedelta(seconds=150);g=mod.VistaWeb().dibujarLineas({'mediciones':[],'predichas':[{'tipo':'estado_ocupacion','emitidaEn':t.isoformat(),'objetivoEn':(t+pd.Timedelta(seconds=60)).isoformat(),'estadoPredicho':0,'probabilidadOcupacion':.8}]})
    linea=next(tr for tr in g.data if tr.name=='Estado anticipado (al emitir)')
    assert pd.Timestamp(linea.x[0])==t and linea.y[0]==0
    assert pd.Timestamp(linea.customdata[0][0])==t+pd.Timedelta(seconds=60)
    # No dejar que el stub contamine el test de disponibilidad real.
    monkeypatch.delitem(sys.modules,'src.cliente.vistaWeb',raising=False)

def test_uml_redisenado_corresponde_a_codigo():
    p=Path('uml/UML_P2_G05_V2.mdj');x=json.loads(p.read_text());m=x['ownedElements'][0]
    clases={c['name']:c for pkg in m['ownedElements'] if pkg['_type']=='UMLPackage' for c in pkg.get('ownedElements',[]) if c['_type']=='UMLClass'}
    codigo={}
    for p in Path('src').rglob('*.py'):
        for c in ast.parse(p.read_text()).body:
            if isinstance(c,ast.ClassDef): codigo[c.name]=c
    assert set(clases)==set(codigo)
    for nombre,c in codigo.items():
        metodos={f.name for f in c.body if isinstance(f,ast.FunctionDef) and f.name!='__init__'}
        attrs={n.attr for f in c.body if isinstance(f,ast.FunctionDef) and f.name=='__init__' for n in ast.walk(f) if isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name) and n.value.id=='self' and isinstance(n.ctx,ast.Store)}
        assert metodos=={o['name'] for o in clases[nombre].get('operations',[])}
        assert attrs=={a['name'] for a in clases[nombre].get('attributes',[])}
    ids=[];refs=[]
    def visita(o):
        if isinstance(o,dict):
            if '_id' in o:ids.append(o['_id'])
            if '$ref' in o:refs.append(o['$ref'])
            for v in o.values():visita(v)
        elif isinstance(o,list):
            for v in o:visita(v)
    visita(x);assert len(ids)==len(set(ids));assert set(refs)<=set(ids)
    def secuencias(o):
        if isinstance(o,dict):
            if o.get('_type')=='UMLSequenceDiagram':yield o
            for v in o.values():yield from secuencias(v)
        elif isinstance(o,list):
            for v in o:yield from secuencias(v)
    original=json.loads(Path('uml/UML_P2_G05_depurado.mdj').read_text())
    assert list(secuencias(original))==list(secuencias(x))
