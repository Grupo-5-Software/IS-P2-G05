"""Pruebas del nuevo agrupamiento exclusivamente visual de pronósticos."""
import unittest
import copy
import math
from src.cliente._voltaje_vista import _trazas_voltaje_previsto, _evaluar_voltajes
from src.cliente.vistaWeb import _figura_panel
from test_panel_zoom import datos, t


def ejemplo():
    g=datos()
    g['mediciones'] += [{**m,'ttc_channel':'b'} for m in g['mediciones']]
    g['pronosticosVoltaje']=[
        dict(tipo='voltaje_futuro',emitidaEn=t(140+i*10),objetivoEn=t(200+i*10),
             modo='un_circuito',
             voltajesPredichos={'voltageReceiver1_a':1+i,'voltageReceiver2_a':3+i,
                                'voltageReceiver1_b':5+i,'voltageReceiver2_b':7+i})
        for i in range(3)]
    return g


class TestMediaPrediccionVoltaje(unittest.TestCase):
    def test_media_aritmetica_por_canal_y_global(self):
        g=ejemplo()
        a,b=_trazas_voltaje_previsto(g)
        self.assertEqual(list(a.y),[2,3,4])
        self.assertEqual(list(b.y),[6,7,8])
        g['_vista']['media_voltaje']='global'
        tr,=_trazas_voltaje_previsto(g)
        self.assertEqual(list(tr.y),[4,5,6])

    def test_filtros_no_incluyen_senales_ocultas(self):
        g=ejemplo()
        g['_vista'].update(canal='b',receptor='voltageReceiver1',media_voltaje='global')
        tr,=_trazas_voltaje_previsto(g)
        self.assertEqual(list(tr.y),[5,6,7])
        g['_vista']['canal']='Ambos'
        tr,=_trazas_voltaje_previsto(g)
        self.assertEqual(list(tr.y),[3,4,5])

    def test_sin_media_parcial_ni_union_de_huecos(self):
        g=ejemplo()
        del g['pronosticosVoltaje'][1]['voltajesPredichos']['voltageReceiver2_a']
        a,b=_trazas_voltaje_previsto(g)
        self.assertEqual(a.y[0],2)
        self.assertTrue(math.isnan(a.y[1]))
        self.assertEqual(a.y[2],4)
        self.assertFalse(a.connectgaps)
        self.assertEqual(list(b.y),[6,7,8])
        g['_vista']['media_voltaje']='global'
        tr,=_trazas_voltaje_previsto(g)
        self.assertTrue(math.isnan(tr.y[1]))

    def test_emision_objetivo_y_evaluacion_individual_intactos(self):
        g=ejemplo()
        orig=copy.deepcopy(g['pronosticosVoltaje'])
        m=_evaluar_voltajes(g)
        a,b=_trazas_voltaje_previsto(g)
        self.assertEqual(a.x[0],t(140))
        g['_vista'].update(objetivo=True,media_voltaje='global')
        tr,=_trazas_voltaje_previsto(g)
        self.assertEqual(tr.x[0],t(200))
        self.assertEqual(g['pronosticosVoltaje'],orig)
        self.assertTrue(m.equals(_evaluar_voltajes(g)))
        self.assertEqual(len(m),4)

    def test_panel_conserva_mediciones_y_preserva_zoom(self):
        g=ejemplo()
        f=_figura_panel(g)
        medidos=[x for x in f.data if x.name in ('R1 · a','R2 · a','R1 · b','R2 · b')]
        self.assertEqual(len(medidos),4)
        medias=[x for x in f.data if x.name.startswith('Media prevista')]
        self.assertEqual(len(medias),2)
        self.assertTrue(all(x.yaxis=='y2' for x in medias))
        for eje in (f.layout.xaxis,f.layout.xaxis2,f.layout.xaxis3):
            self.assertEqual(eje.tickmode,'auto')
            self.assertEqual(eje.nticks,16)
            self.assertIsNone(eje.dtick)
        self.assertTrue(f.layout.xaxis2.minor.showgrid)
        self.assertEqual(f.layout.xaxis3.rangeslider.range,(t(0),t(700)))
        g['_vista']['rango']=[t(140),t(200)]
        z=_figura_panel(g)
        self.assertEqual(f.layout.yaxis2.range,z.layout.yaxis2.range)
        self.assertEqual([(x.name,len(x.x)) for x in f.data],[(x.name,len(x.x)) for x in z.data])
        g['_vista']['media_voltaje']='global'
        u=_figura_panel(g)
        self.assertEqual(len([x for x in u.data if x.name.startswith('Media global prevista')]),1)
        self.assertEqual(len([x for x in u.data if x.name in ('R1 · a','R2 · a','R1 · b','R2 · b')]),4)


if __name__=='__main__':unittest.main()
