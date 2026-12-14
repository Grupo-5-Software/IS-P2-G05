import json
from pathlib import Path
import pandas as pd
import numpy as np
import pytest
from src.cliente._vista_estado import _episodios,_figura_estado,_figura_voltajes,_figura_incidencia
from src.cliente._visualizacion import _emparejar
from src.servidor._multicircuito import _variables_anterior,ANTERIOR
from src.acceso_datos.lectorCSV import LectorCSV
from src.servidor.aPIREST import APIREST
T=pd.Timestamp('2025-01-01T10:00:00Z')
def t(s):return (T+pd.Timedelta(seconds=s)).isoformat()
def m(s,e):return {'time':t(s),'estado':e,'ttc_id':'7','ttc_channel':'a','voltageReceiver1':1.7 if e else .2,'voltageReceiver2':1.5 if e else .3}

def test_episodio_y_dos_lineas_principales():
    g={'mediciones':[m(0,1),m(60,0),m(120,1),m(180,1)],'predichas':[{'tipo':'estado_ocupacion','emitidaEn':t(40),'objetivoEn':t(100),'estadoPredicho':0,'probabilidadOcupacion':.8}]}
    assert _episodios(g)==[(pd.Timestamp(t(60)),pd.Timestamp(t(120)))]
    f=_figura_estado(g);assert len(f.data)==2 and not f.layout.xaxis.rangeslider.visible
    assert f.data[0].line.shape==f.data[1].line.shape=='hv'
    assert pd.Timestamp(f.data[1].x[0])==pd.Timestamp(t(40))
    assert pd.Timestamp(_figura_estado(g,True).data[1].x[0])==pd.Timestamp(t(100))

def test_voltaje_recorta_sin_ocultar_extremos():
    g={'mediciones':[m(0,1),m(20,0),m(60,1),m(180,0)],'_vista':{'rango':[t(0),t(90)],'resolucion':'1min','receptor':'voltageReceiver1'}}
    f=_figura_voltajes(g);assert len(f.data)==3
    assert min(f.data[0].y)==pytest.approx(.2);assert max(f.data[1].y)==pytest.approx(1.7)
    assert max(map(pd.Timestamp,f.data[2].x))<=pd.Timestamp(t(90))

def test_sensor_causal_y_antiguedad():
    idx=pd.to_datetime([t(10),t(20),t(40)],utc=True);x=pd.DataFrame({'estado_ultimo':[1,1,1],'duracion_estado':[10,20,40],'edad_estado':[1,1,1]},index=idx)
    a=pd.DataFrame({'time':pd.to_datetime([t(0),t(10),t(30)],utc=True),'estado':[1,0,1]});b=a.copy();b.loc[2,'estado']=0
    pd.testing.assert_frame_equal(_variables_anterior(x,a).iloc[:2],_variables_anterior(x,b).iloc[:2])
    assert _variables_anterior(x,a).iloc[1].anterior_desde_entrada==10
    assert np.isnan(_variables_anterior(x,a.iloc[:2]).iloc[-1].anterior_estado)

def test_incidencia_timeline():
    g={'mediciones':[m(0,1),m(500,1)],'detectadas':[{'tipo':'salto_voltaje','id':'e','idDispositivo':'7','momento':t(250),'inicio':t(250)}],'predichas':[{'tipo':'salto_voltaje','id':'a','idDispositivo':'7','emitidaEn':t(200),'hasta':t(260)}]}
    a,e=_emparejar(g);f=_figura_incidencia(e.iloc[0],a);assert len(f.data)==2;assert pd.Timestamp(f.data[0].x[0])==pd.Timestamp(t(200));assert pd.Timestamp(f.data[1].x[0])==pd.Timestamp(t(250))

def test_datos_originales_del_objetivo_intactos():
    root=Path('data');lect=LectorCSV()
    for parte in ('train','test'):
        combinado=root/'simulacion_multicircuito'/f'{parte}_multicircuito.csv'
        if not combinado.is_file():pytest.skip('Generar escenario local')
        objetivo=lect.leer(root/'synthetic'/f'{parte}_synthetic.csv',None);ambos=lect.leer(combinado,None)
        pd.testing.assert_frame_equal(objetivo.reset_index(drop=True),ambos.loc[ambos.ttc_id.eq('7')].reset_index(drop=True))
        assert set(ambos.ttc_id)=={'7',ANTERIOR}

def test_analisis_simulado_coincide_con_predicciones_offline():
    p=Path('data/simulacion_multicircuito/test_multicircuito.csv');model=Path('models/estado_multicircuito_sim.joblib')
    if not p.is_file() or not model.is_file():pytest.skip('Escenario local ausente')
    api=APIREST();assert set(api.importar(p,None))=={'7',ANTERIOR}
    ini='2025-04-24T11:27:56Z';fin='2025-04-24T11:34:36Z';res=api.analizar('7',(ini,fin));pred=[r for r in res['predichas'] if r['tipo']=='estado_ocupacion'];assert pred and all(r['modo']=='multicircuito_simulado' for r in pred)
    referencia=pd.read_csv('docs/ml/multicircuito/predicciones.csv');referencia.emision=pd.to_datetime(referencia.emision,utc=True);esperado=referencia.set_index('emision').estado_predicho
    for r in pred:
        if r['emitidaEn'] in esperado.index:assert r['estadoPredicho']==esperado.loc[r['emitidaEn']]
    assert any(r['estadoPredicho']==0 and r['emitidaEn']<pd.Timestamp('2025-04-24T11:30:06.911455441Z') for r in pred)
