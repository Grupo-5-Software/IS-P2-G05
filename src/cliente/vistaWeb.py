import os
from urllib.parse import quote
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import requests
import streamlit as st

class VistaWeb:
    def __init__(self):
        self._url = os.environ.get('TTC_API_URL','http://127.0.0.1:8000').rstrip('/')

    def _pedir(self,metodo,ruta,**kwargs):
        r=requests.request(metodo,self._url+ruta,timeout=300,**kwargs)
        if not r.ok: raise RuntimeError(f'HTTP {r.status_code}: {r.text}')
        return r.json()

    def importarCSV(self):
        fichero=st.session_state.get('csv')
        if fichero is None: raise ValueError('Selecciona un CSV')
        return self._pedir('POST','/mediciones',files={'csv':(fichero.name,fichero.getvalue(),'text/csv')},
                           data={'contexto':st.session_state.get('contexto','null') or 'null'})

    def solicitarAnalisis(self):
        idDispositivo=quote(str(st.session_state['dispositivo']),safe='')
        params=self._tiempo()
        return self._pedir('POST',f'/dispositivos/{idDispositivo}/analisis',params=params)

    def _tiempo(self):
        return {k:st.session_state[k] for k in ('inicio','fin') if st.session_state.get(k)}

    def suscribirse(self, tipo):
        gestor=quote(st.session_state.get('gestor','').strip(),safe='')
        if not gestor: raise ValueError('Introduce un identificador de gestor')
        return self._pedir('PUT',f'/gestores/{gestor}/suscripciones/{quote(tipo,safe="")}')

    def dibujarLineas(self, datos):
        from ._vista_estado import _figura_estado, _figura_voltajes
        objetivo=st.checkbox('Comparar en la fecha objetivo (+60 s)',value=False)
        fig=_figura_estado(datos,objetivo)
        st.caption('Azul: estado observado. Naranja: pronóstico para t+60 s, mostrado en t salvo que actives la comparación en fecha objetivo. El estado observado nunca se desplaza.')
        st.plotly_chart(fig,use_container_width=True,config={'scrollZoom':False,'displaylogo':False})
        if st.checkbox('Mostrar voltajes del mismo intervalo',value=False):
            st.plotly_chart(_figura_voltajes(datos),use_container_width=True,config={'scrollZoom':False,'displaylogo':False})
        return fig
