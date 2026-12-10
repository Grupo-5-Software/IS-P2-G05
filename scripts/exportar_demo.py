"""Exporta una gráfica real de V2 para inspección sin ejecutar Streamlit.
Selecciona el primer episodio de ocupación semisintético con entrada y salida evaluables.
No se selecciona por éxito predictivo ni se ajusta el modelo.
"""
import json,sys,types
from pathlib import Path
import pandas as pd
from src.servidor.aPIREST import APIREST

def main():
    r=json.loads(Path('docs/ml/metricas.json').read_text());trans=r['evaluacion']['semisintetico']['estado_ocupacion']['transiciones']['detalle'];entradas=[pd.Timestamp(d['momento']) for d in trans if d['estado']==0];salidas=[pd.Timestamp(d['momento']) for d in trans if d['estado']==1]
    a=entradas[0];b=next(t for t in salidas if t>a);inicio=a-pd.Timedelta(seconds=130);fin=b+pd.Timedelta(seconds=130)
    api=APIREST();api.importar('data/synthetic/test_synthetic.csv',None);api.analizar('7',(inicio,fin));datos=api.consultarGráfica('7',(inicio,fin))
    # Adaptador mínimo de presentación para exportación offline; Plotly es real.
    anterior=sys.modules.get('streamlit');sys.modules['streamlit']=types.SimpleNamespace(checkbox=lambda texto,**k: texto.startswith('Ver mediciones'),caption=lambda *a,**k:None,download_button=lambda *a,**k:None,plotly_chart=lambda *a,**k:None)
    try:
        from src.cliente.vistaWeb import VistaWeb
        fig=VistaWeb().dibujarLineas(datos)
    finally:
        if anterior is None:sys.modules.pop('streamlit',None)
        else:sys.modules['streamlit']=anterior
    fig.update_layout(title='V2 · Episodio semisintético reservado (UTC) · primer episodio con entrada y salida evaluables')
    ruta=Path('docs/ml/demo_estado.html');fig.write_html(ruta,include_plotlyjs=True,full_html=True)
    Path('docs/ml/demo_estado_intervalo.json').write_text(json.dumps({'inicio':inicio.isoformat(),'fin':fin.isoformat(),'entrada_observada':a.isoformat(),'salida_observada':b.isoformat(),'fuente':'test_synthetic.csv','criterio':'Primer episodio con entrada y salida evaluables, no elegido por éxito.'},indent=2))
    print(ruta, 'trazas:',[v.name for v in fig.data])
if __name__=='__main__':main()
