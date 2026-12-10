"""IA-003: contratos de P1, flujo de secuencia y límites de V1."""
import io
from pathlib import Path
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from src.servidor.motorML import MotorML
from src.servidor.canalIncidencias import CanalIncidencias
from src.servidor.aPIREST import APIREST
from src.servidor._series import _caracteristicas
from src.acceso_datos.lectorCSV import LectorCSV
from src.servidor import app as http

BASE=pd.Timestamp('2025-01-01T00:00:00Z')
def csv_flujo():
    filas=['measurement,time,ttc_channel,ttc_id,ttc_name,value']
    for i in [*range(0,181,10), *range(310,401,10)]:
        t=(BASE+pd.Timedelta(seconds=i)).isoformat()
        for tipo,canal,v in [('status','ALL',1),('voltageReceiver1','a',1.7 if i<150 else 1.1),('voltageReceiver2','a',1.5)]:
            filas.append(f'{tipo},{t},{canal},7,4,{v}')
    return '\n'.join(filas).encode()

@pytest.mark.parametrize('a,b,esperado',[(1.,1.499,False),(1.,1.5,True),(1.8,1.3,True),(1.8,1.299,True)])
def test_limites_salto(a,b,esperado):
    assert MotorML().esSalto(a,b) == esperado

@pytest.mark.parametrize('t,esperado',[(119.999,False),(120,False),(120.001,True)])
def test_limites_bloqueo(t,esperado):
    assert MotorML().esBloqueo(t) == esperado

def test_eventos_por_regla():
    serie=LectorCSV().leer(io.BytesIO(csv_flujo()),None)
    e=MotorML().detectar(serie,None)
    assert len(e)==2
    assert {x['tipo'] for x in e}=={'salto_voltaje','bloqueo_prolongado'}
    assert next(x for x in e if x['tipo']=='salto_voltaje')['momento']==BASE+pd.Timedelta(seconds=150)
    assert next(x for x in e if x['tipo']=='bloqueo_prolongado')['duracionSegundos']==130

def test_deteccion_sin_mezclar_canales(crear_csv):
    filas=[('voltageReceiver1',BASE.isoformat(),'a','7','4',1.8),('voltageReceiver1',(BASE+pd.Timedelta(seconds=1)).isoformat(),'b','7','4',0.1)]
    assert MotorML().detectar(LectorCSV().leer(crear_csv(filas),None),None)==[]

def test_suscripcion_filtrada():
    c=CanalIncidencias(); c.suscribir('gestor','salto_voltaje')
    for i,tipo in enumerate(['salto_voltaje','bloqueo_prolongado']):
        c.publicar({'id':str(i),'tipo':tipo,'momento':BASE})
    assert [x['tipo'] for x in c.consultarPublicaciones('gestor')]==['salto_voltaje']
    assert c.consultarPublicaciones('otro')==[]

def test_publicaciones_idempotentes():
    c=CanalIncidencias(); c.suscribir('g','salto_voltaje'); e={'id':'e','tipo':'salto_voltaje','momento':BASE}; c.publicar(e); c.publicar(e)
    assert len(c.consultarPublicaciones('g'))==1

@pytest.mark.parametrize('tipo',['desconocido',''])
def test_suscripcion_invalida(tipo):
    with pytest.raises(ValueError):CanalIncidencias().suscribir('g',tipo)

def test_secuencia_real():
    a=APIREST(); a.importar(io.BytesIO(csv_flujo()),None); a.suscribir('g','salto_voltaje'); r=a.analizar('7',None)
    assert len(r['detectadas'])==2
    assert len(a.consultarPublicaciones('g'))==1
    assert len(a.consultarGráfica('7',None)['detectadas'])==2
    a.analizar('7',None); assert len(a.consultarPublicaciones('g'))==1

def test_grafica_por_minuto():
    a=APIREST(); a.importar(io.BytesIO(csv_flujo()),None); r=a.consultarGráfica('7',None)
    assert len(r['mediciones'])==29
    assert all(pd.Timestamp(v['time']).second==0 for v in r['porMinuto'])
    assert any(v['n']==0 for v in r['porMinuto'])

def test_causalidad_caracteristicas():
    s=LectorCSV().leer(io.BytesIO(csv_flujo()),None); corte=BASE+pd.Timedelta(seconds=170)
    x=_caracteristicas(s); y=_caracteristicas(s[s.time<=corte]); pd.testing.assert_frame_equal(x.loc[y.index],y)

@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setattr(http,'_api',APIREST()); return TestClient(http.app)

def test_api_flujo(cliente):
    r=cliente.post('/mediciones',files={'csv':('x.csv',csv_flujo(),'text/csv')}); assert r.status_code==201
    assert cliente.get('/dispositivos').json()==['7']
    assert cliente.put('/gestores/g/suscripciones/salto_voltaje').status_code==200
    r=cliente.post('/dispositivos/7/analisis'); assert r.status_code==200,r.text
    assert len(r.json()['detectadas'])==2
    assert len(cliente.get('/gestores/g/publicaciones').json())==1
    assert len(cliente.get('/dispositivos/7/grafica').json()['mediciones'])==29

@pytest.mark.parametrize('ruta',['/dispositivos/99/grafica','/gestores/g/suscripciones/no_existe'])
def test_api_errores(cliente,ruta):
    r=cliente.put(ruta) if 'suscripciones' in ruta else cliente.get(ruta)
    assert r.status_code==(422 if 'suscripciones' in ruta else 404)

def test_api_csv_invalido(cliente):
    assert cliente.post('/mediciones',files={'csv':('bad.csv',b'foo,bar\n1,2','text/csv')}).status_code==422
    assert cliente.get('/dispositivos').json()==[]

def test_api_intervalo_invalido(cliente):
    cliente.post('/mediciones',files={'csv':('x.csv',csv_flujo(),'text/csv')})
    assert cliente.get('/dispositivos/7/grafica',params={'inicio':'2025-01-01T00:00:00'}).status_code==422

def test_prediccion_en_instante_coherente_con_grafica():
    """Si analizar(t) devuelve avisos, consultar gráfica(t) debe devolverlos."""
    a=APIREST(); a.importar(io.BytesIO(csv_flujo()),None)
    # Fuerza avisos del modelo existente sin reentrenarlo: umbral de fixture.
    import joblib
    b=joblib.load(Path(__file__).resolve().parents[1]/'models'/'random_forests.joblib') if (Path(__file__).resolve().parents[1]/'models'/'random_forests.joblib').exists() else joblib.load(Path('models/random_forests.joblib'))
    b['umbrales']={k:0 for k in b['umbrales']}; a._analisis._motor.modeloEntrenado=b
    t=(BASE+pd.Timedelta(seconds=155)).isoformat(); r=a.analizar('7',t)
    assert r['predichas']
    assert len(a.consultarGráfica('7',t)['predichas'])==len(r['predichas'])

def test_interfaz_disponible():
    pytest.importorskip('streamlit',reason='Streamlit no está instalado en este entorno')
    from src.cliente.vistaWeb import VistaWeb
    assert callable(VistaWeb().dibujarLineas)
