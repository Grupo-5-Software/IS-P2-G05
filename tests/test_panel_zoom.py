"""Regresión de la visualización temporal; no requiere entrenar modelos."""
import unittest
import pandas as pd
from src.cliente.vistaWeb import _figura_panel, _CONFIG_PANEL

T = pd.Timestamp('2025-01-01T10:00:00Z')
def t(seg):
    return (T+pd.Timedelta(seconds=seg)).isoformat()

def datos():
    mediciones=[]
    for seg, estado, voltaje in [(0,1,1.4),(100,1,1.5),(200,0,.2),(240,0,.3),(500,1,1.6),(700,1,1.7)]:
        mediciones.append(dict(time=t(seg),estado=estado,ttc_id='7',ttc_channel='a',
                               voltageReceiver1=voltaje,voltageReceiver2=voltaje+.1))
    return dict(mediciones=mediciones,
        detectadas=[dict(id='s1',idDispositivo='7',tipo='salto_voltaje',momento=t(200),inicio=t(200),
                         canal='a',receptor='voltageReceiver1',anterior=1.5,actual=.2,diferencia=1.3),
                    dict(id='b1',idDispositivo='7',tipo='bloqueo_prolongado',momento=t(361),inicio=t(240))],
        predichas=[dict(id='p1',idDispositivo='7',tipo='salto_voltaje',emitidaEn=t(170),hasta=t(230),probabilidad=.9),
                   dict(id='p2',idDispositivo='7',tipo='salto_voltaje',emitidaEn=t(510),hasta=t(570),probabilidad=.85),
                   dict(id='o1',idDispositivo='7',tipo='estado_ocupacion',emitidaEn=t(160),objetivoEn=t(220),
                        estadoPredicho=0,probabilidadOcupacion=.9)],
        cobertura=dict(inicioDatos=t(0),finDatos=t(700),exacto=False),
        _vista=dict(resolucion='Individual'))

class TestPanelZoom(unittest.TestCase):
    def test_tiempo_en_todas_las_graficas_y_slider_completo(self):
        f=_figura_panel(datos())
        for eje in (f.layout.xaxis,f.layout.xaxis2,f.layout.xaxis3):
            self.assertTrue(eje.showticklabels)
            self.assertEqual(eje.type,'date')
            self.assertEqual(eje.title.text,'Tiempo UTC')
        self.assertTrue(f.layout.xaxis3.rangeslider.visible)
        self.assertEqual(tuple(f.layout.xaxis3.rangeslider.range),(t(0),t(700)))

    def test_zoom_no_cambia_datos_ni_magnitudes(self):
        g=datos(); total=_figura_panel(g)
        g['_vista']['rango']=[t(160),t(240)]
        foco=_figura_panel(g)
        self.assertEqual([(tr.name,len(tr.x)) for tr in total.data],
                         [(tr.name,len(tr.x)) for tr in foco.data])
        self.assertEqual(total.layout.yaxis2.range,foco.layout.yaxis2.range)
        self.assertTrue(foco.layout.yaxis2.fixedrange)
        self.assertFalse(foco.layout.yaxis2.autorange)
        reset=foco.layout.updatemenus[0].buttons[0].args[0]
        self.assertEqual(tuple(reset['xaxis.range']),(t(0),t(700)))
        self.assertTrue(all(k.startswith('xaxis') for k in reset))
        self.assertEqual(_CONFIG_PANEL['doubleClick'],'reset')
        self.assertTrue(all(tr.type=='scatter' for tr in foco.data))

    def test_avisos_en_eje_separado_del_voltaje(self):
        f=_figura_panel(datos())
        real=next(tr for tr in f.data if tr.name=='Salto de voltaje detectado')
        aviso=next(tr for tr in f.data if tr.name=='Pred. salto: Acertado')
        self.assertEqual(real.yaxis,'y2')
        self.assertEqual(aviso.yaxis,'y3')
        self.assertEqual(tuple(real.y),(.2,))
        self.assertEqual(tuple(aviso.x),(t(170),))
        self.assertTrue(any(tr.name=='Pred. salto: Falsa alarma' for tr in f.data))

    def test_solo_voltaje_y_sin_incidencias(self):
        g=datos();g['detectadas']=[];g['predichas']=[]
        g['_vista'].update(secciones=['voltajes'],resolucion='1min')
        f=_figura_panel(g)
        self.assertTrue(f.layout.xaxis.rangeslider.visible)
        self.assertTrue(f.layout.yaxis.fixedrange)
        self.assertFalse(f.layout.yaxis2.showticklabels)
        self.assertGreater(f.layout.yaxis.range[1],1.7)

if __name__=='__main__':
    unittest.main()
