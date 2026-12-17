"""Pruebas reproducibles del incremento de regresión de voltaje."""
import unittest
import numpy as np
import pandas as pd
from src.servidor._series import _caracteristicas, HORIZONTE
from src.servidor._voltaje import (_variables_voltaje, _objetivos_voltaje,
    _registros_voltaje, _separar_resultados, SENALES, _estimar_voltaje)
from src.cliente._voltaje_vista import _evaluar_voltajes, _trazas_voltaje_previsto
from src.cliente.vistaWeb import _figura_panel
from test_panel_zoom import datos, t, T

def serie():
    filas=[]
    for seg in list(range(0,181,10))+list(range(390,481,10)):
        for canal in ('a','b'):
            filas.append(dict(ttc_id='7',ttc_name='C7',ttc_channel=canal,time=T+pd.Timedelta(seconds=seg),
                estado=int(seg<120),voltageReceiver1=1.5 if seg<120 else .2,
                voltageReceiver2=1.6 if seg<120 else .3))
    return pd.DataFrame(filas)

def bundle():
    return {'horizonte':HORIZONTE,'modelos':{m:{s:{'algoritmo':'Persistencia'} for s in SENALES}
            for m in ('local','multicircuito_simulado')}}

class TestRegresionVoltaje(unittest.TestCase):
    def test_objetivo_real_y_sin_inventar_lecturas(self):
        s=serie();x=_caracteristicas(s);y=_objetivos_voltaje(s,x)
        self.assertAlmostEqual(y.loc[T+pd.Timedelta(seconds=120),'voltageReceiver1_a'],.2)
        self.assertTrue(pd.isna(y.loc[T+pd.Timedelta(seconds=180),'voltageReceiver1_a']))
        self.assertTrue(pd.isna(y.iloc[-1]['voltageReceiver1_a']))

    def test_caracteristicas_causales_con_sensor_anterior(self):
        s=serie();corte=T+pd.Timedelta(seconds=150)
        x=_caracteristicas(s);xp=_caracteristicas(s[s.time<=corte])
        anterior=s.copy();anterior['time']-=pd.Timedelta(seconds=60)
        f=_variables_voltaje(x,anterior)
        fp=_variables_voltaje(xp,anterior[anterior.time<=corte])
        pd.testing.assert_frame_equal(f.loc[fp.index],fp)

    def test_abstencion_tras_hueco_y_horizonte(self):
        x=_caracteristicas(serie());p,_=_estimar_voltaje(bundle(),x)
        self.assertTrue(p.loc[T+pd.Timedelta(seconds=300)].isna().all())
        r=_registros_voltaje(bundle(),x,'7')
        self.assertTrue(r)
        self.assertTrue(all(v['objetivoEn']-v['emitidaEn']==pd.Timedelta(seconds=60) for v in r))
        self.assertTrue(all(v['tipo']=='voltaje_futuro' for v in r))
        self.assertTrue(all(set(v['voltajesPredichos']).issubset(SENALES) for v in r))

    def test_separacion_no_cuenta_como_aviso(self):
        r=_registros_voltaje(bundle(),_caracteristicas(serie()),'7')
        alerta={'tipo':'salto_voltaje'}
        estado={'tipo':'estado_ocupacion'}
        separado=_separar_resultados([],r+[alerta,estado])
        self.assertEqual(separado['predichas'],[alerta,estado])
        self.assertEqual(separado['pronosticosVoltaje'],r)

    def test_traza_emision_objetivo_y_evaluacion(self):
        g=datos();g['_vista'].update(canal='a',receptor='voltageReceiver1')
        g['pronosticosVoltaje']=[dict(tipo='voltaje_futuro',emitidaEn=t(140),objetivoEn=t(200),
                    modo='un_circuito',voltajesPredichos={'voltageReceiver1_a':.3}),
                dict(tipo='voltaje_futuro',emitidaEn=t(690),objetivoEn=t(750),
                    modo='un_circuito',voltajesPredichos={'voltageReceiver1_a':.4})]
        tr=_trazas_voltaje_previsto(g)[0];self.assertEqual(tr.x[0],t(140))
        self.assertEqual(tr.line.dash,'dash')
        g['_vista']['objetivo']=True
        self.assertEqual(_trazas_voltaje_previsto(g)[0].x[0],t(200))
        r=_evaluar_voltajes(g).iloc[0]
        self.assertEqual(r.Evaluables,1);self.assertAlmostEqual(r['MAE (V)'],.1)
        f=_figura_panel(g);g['_vista']['rango']=[t(160),t(240)];z=_figura_panel(g)
        self.assertEqual(f.layout.yaxis2.range,z.layout.yaxis2.range)
        self.assertEqual([(a.name,len(a.x)) for a in f.data],[(a.name,len(a.x)) for a in z.data])

if __name__=='__main__':unittest.main()
