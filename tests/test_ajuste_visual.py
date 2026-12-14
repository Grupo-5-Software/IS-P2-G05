"""Regresión de visualización y emparejamiento offline; no modifica los modelos."""
import pandas as pd
import pytest
from src.cliente._visualizacion import _emparejar,_evaluar_estado,_figura,_resolucion
T=pd.Timestamp('2025-01-01T10:00:00Z')
def t(s):return (T+pd.Timedelta(seconds=s)).isoformat()
def medicion(s,estado=1,vol=1.7,id='7'):
    return dict(time=t(s),ttc_id=id,ttc_channel='a',estado=estado,voltageReceiver1=vol,voltageReceiver2=1.5)
def evento(s,tipo='salto_voltaje',id='e',dispositivo='7',confirmacion=None):
    return dict(id=id,idDispositivo=dispositivo,tipo=tipo,inicio=t(s),momento=t(s if confirmacion is None else confirmacion))
def aviso(s,tipo='salto_voltaje',id='a',dispositivo='7'):
    return dict(id=id,idDispositivo=dispositivo,tipo=tipo,emitidaEn=t(s),hasta=t(s+60),probabilidad=.8)

def test_ventana_estricta_y_limite_inclusivo():
    d={'mediciones':[medicion(0),medicion(500)],'detectadas':[evento(200)],'predichas':[aviso(140,id='limite'),aviso(200,id='simultaneo'),aviso(139,id='temprano')]}
    a,e=_emparejar(d);a=a.set_index('id_aviso');assert a.loc['limite','resultado']=='Acertado';assert a.loc['limite','anticipacion_s']==60
    assert a.loc['simultaneo','resultado']=='Falsa alarma';assert a.loc['temprano','resultado']=='Falsa alarma'
    assert e.iloc[0].avisos==1

def test_tipo_dispositivo_y_varios_avisos_mismo_evento():
    d={'mediciones':[medicion(0),medicion(500),medicion(0,id='8'),medicion(500,id='8')],'detectadas':[evento(250)],'predichas':[aviso(200,id='a'),aviso(210,id='b'),aviso(210,id='c',dispositivo='8'),aviso(210,'bloqueo_prolongado','d')]}
    a,e=_emparejar(d);assert a.resultado.tolist()==['Acertado','Acertado','Falsa alarma','Falsa alarma'];assert len(e)==1 and e.iloc[0].avisos==2

def test_bloqueo_onset_no_confirmacion():
    d={'mediciones':[medicion(0),medicion(600)],'detectadas':[evento(240,'bloqueo_prolongado',confirmacion=361)],'predichas':[aviso(200,'bloqueo_prolongado','antes'),aviso(330,'bloqueo_prolongado','tarde')]}
    a,e=_emparejar(d);assert a.resultado.tolist()==['Acertado','Falsa alarma'];assert a.iloc[0].anticipacion_s==40;assert a.iloc[0].confirmacion==pd.Timestamp(t(361))

def test_horizonte_no_observable():
    d={'mediciones':[medicion(0),medicion(260)],'detectadas':[],'predichas':[aviso(230),aviso(150,'bloqueo_prolongado')]}
    a,e=_emparejar(d);assert a.resultado.tolist()==['No evaluable','No evaluable']

def test_varios_eventos_por_aviso():
    d={'mediciones':[medicion(0),medicion(500)],'detectadas':[evento(250,id='e1'),evento(251,id='e2')],'predichas':[aviso(200)]}
    a,e=_emparejar(d);assert a.iloc[0].incidencias==2;assert a.iloc[0].ids_incidencias=='e1; e2';assert e.resultado.tolist()==['Anticipada','Anticipada']

def test_estado_se_valida_en_objetivo_y_no_emision():
    p=dict(tipo='estado_ocupacion',emitidaEn=t(100),objetivoEn=t(160),estadoPredicho=0,probabilidadOcupacion=.8)
    d={'mediciones':[medicion(100),medicion(150,0),medicion(180,1)],'predichas':[p,{**p,'emitidaEn':t(180),'objetivoEn':t(240)}]}
    r=_evaluar_estado(d);assert r.resultado.tolist()==['Acertado','No evaluable'];assert r.iloc[0].observadoEn==pd.Timestamp(t(150))

def test_eje_fecha_incluso_sin_eventos_y_extremos_conservados():
    d={'mediciones':[medicion(0,vol=1.7),medicion(10,vol=.1),medicion(20,vol=1.8),medicion(60,vol=1.7)],'predichas':[],'detectadas':[]}
    f=_figura(d);assert all(getattr(f.layout,x).type=='date' for x in ('xaxis','xaxis2','xaxis3','xaxis4'))
    r=next(tr for tr in f.data if (tr.name or '').startswith('R1 · a'));assert r.customdata[0][0]==pytest.approx(.1);assert r.customdata[0][1]==pytest.approx(1.8)

def test_resolucion_adaptativa_y_enfoque():
    df=pd.DataFrame({'time':pd.to_datetime([t(0),t(30*86400)],utc=True)});assert _resolucion(df,'Auto')=='1h'
    d={'mediciones':[medicion(0),medicion(500)],'detectadas':[evento(250)],'predichas':[aviso(200)],'_vista':{'rango':[t(100),t(400)],'evento':{'inicio':t(250),'confirmacion':t(250),'primera_emision':t(200)}}}
    f=_figura(d);assert list(f.layout.xaxis4.range)==[t(100),t(400)];assert len(f.layout.shapes)==3

def test_cobertura_temporal_real_y_grafica_sin_analizar():
    d={'mediciones':[medicion(100),medicion(500)],'detectadas':[evento(170)],'predichas':[aviso(300)],'cobertura':{'inicioDatos':t(-1000),'finDatos':t(600),'inicioSeleccion':t(100),'finSeleccion':t(600),'exacto':False}}
    a,e=_emparejar(d);assert a.iloc[0].resultado=='Falsa alarma';assert e.iloc[0].resultado=='No anticipada'
    a,e=_emparejar({**d,'_analizado':False});assert a.iloc[0].resultado=='No evaluable';assert e.iloc[0].resultado=='No evaluable'
