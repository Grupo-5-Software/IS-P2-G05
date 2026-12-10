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
        detalle=st.checkbox('Ver mediciones individuales (sin agregación)',value=False)
        fig=make_subplots(rows=3,cols=1,shared_xaxes=True,row_heights=[.60,.18,.22],vertical_spacing=.08)
        df=pd.DataFrame(datos['mediciones'])
        if not df.empty:
            df['time']=pd.to_datetime(df['time'],format='ISO8601',utc=True)
            if detalle:
                for canal in ('a','b'):
                    sub=df.loc[df.ttc_channel==canal].sort_values('time')
                    for receptor in ('voltageReceiver1','voltageReceiver2'):
                        y=sub[receptor].copy(); x=sub.time.copy()
                        salto=x.diff().dt.total_seconds()>120
                        trace=pd.DataFrame({'x':x,'y':y})
                        separadores=pd.DataFrame({'x':x[salto]-pd.Timedelta(microseconds=1),'y':None})
                        trace=pd.concat([trace,separadores],ignore_index=True).sort_values('x')
                        fig.add_trace(go.Scattergl(x=trace.x.map(lambda t:t.isoformat()).tolist(),y=trace.y,name=f'{receptor} / {canal}',mode='lines',connectgaps=False),row=1,col=1)
            else:
                minutos=pd.DataFrame(datos.get('porMinuto',[]))
                if not minutos.empty:
                    minutos['time']=pd.to_datetime(minutos.time,format='ISO8601',utc=True)
                    for (canal,receptor),sub in minutos.groupby(['canal','receptor']):
                        fig.add_trace(go.Scattergl(x=sub.time.map(lambda t:t.isoformat()).tolist(),y=sub.media,name=f'{receptor} / {canal} (media/min)',mode='lines',connectgaps=False,
                            customdata=sub[['minimo','maximo','n']].to_numpy(),hovertemplate='%{x}<br>Media: %{y:.3f} V<br>Mínimo: %{customdata[0]:.3f}<br>Máximo: %{customdata[1]:.3f}<br>n: %{customdata[2]}<extra></extra>'),row=1,col=1)
            estado=df.dropna(subset=['estado']).drop_duplicates('time').sort_values('time')
            estado_linea=estado[['time','estado']].copy()
            huecos=estado_linea.time.diff().dt.total_seconds()>90
            cortes=pd.DataFrame({'time':estado_linea.time[huecos]-pd.Timedelta(microseconds=1),'estado':None})
            estado_linea=pd.concat([estado_linea,cortes],ignore_index=True).sort_values('time')
            fig.add_trace(go.Scatter(x=estado_linea.time.map(lambda t:t.isoformat()).tolist(),y=estado_linea.estado,name='Estado observado (0/1)',mode='lines+markers',line={'shape':'hv','color':'#2563eb'},marker={'size':3},connectgaps=False),row=2,col=1)
            st.download_button('Descargar mediciones de la selección',df.to_csv(index=False),'mediciones.csv','text/csv')
        # El eje X de la curva anticipada es el instante de EMISIÓN, no el objetivo.
        # En hover se conserva la fecha objetivo: emisión + 60 s.
        anticipadas=pd.DataFrame([v for v in datos.get('predichas',[]) if v['tipo']=='estado_ocupacion'])
        if not anticipadas.empty:
            anticipadas['emitidaEn']=pd.to_datetime(anticipadas.emitidaEn,format='ISO8601',utc=True)
            anticipadas=anticipadas.sort_values('emitidaEn')
            huecos=anticipadas.emitidaEn.diff().dt.total_seconds()>10
            cortes=pd.DataFrame({'emitidaEn':anticipadas.emitidaEn[huecos]-pd.Timedelta(microseconds=1)})
            anticipadas=pd.concat([anticipadas,cortes],ignore_index=True).sort_values('emitidaEn')
            fig.add_trace(go.Scatter(x=anticipadas.emitidaEn.map(lambda t:t.isoformat()).tolist(),y=anticipadas.estadoPredicho,name='Estado anticipado (al emitir)',mode='lines+markers',line={'shape':'hv','dash':'dash','color':'#d97706'},marker={'size':3},connectgaps=False,
                customdata=anticipadas[['objetivoEn','probabilidadOcupacion']].to_numpy(),hovertemplate='Emisión: %{x}<br>Estado futuro: %{y}<br>Objetivo UTC: %{customdata[0]}<br>Puntuación ocupación: %{customdata[1]:.3f}<extra></extra>'),row=2,col=1)
            if st.checkbox('Mostrar también las predicciones en su instante objetivo (+60 s)',value=False):
                fig.add_trace(go.Scatter(x=anticipadas.objetivoEn,y=anticipadas.estadoPredicho,name='Estado predicho en fecha objetivo',mode='markers',marker={'color':'#7c3aed','size':4},connectgaps=False),row=2,col=1)
            st.caption('La línea naranja es el pronóstico de t+60 s mostrado en el instante de emisión t. El estado observado nunca se desplaza. Las puntuaciones no están calibradas.')
        eventos=datos.get('detectadas',[])
        for tipo,color,nivel in [('salto_voltaje','#c2410c',0),('bloqueo_prolongado','#b91c1c',1)]:
            e=[v for v in eventos if v['tipo']==tipo]
            fig.add_trace(go.Scatter(x=[v['momento'] for v in e],y=[nivel]*len(e),
                mode='markers',marker={'color':color,'symbol':'x','size':10},name=tipo,
                text=[v.get('canal','dispositivo') for v in e]),row=3,col=1)
            p=[v for v in datos.get('predichas',[]) if v['tipo']==tipo]
            fig.add_trace(go.Scattergl(x=[v['emitidaEn'] for v in p],y=[nivel+2]*len(p),mode='markers',
                marker={'color':color,'symbol':'circle-open','size':6},name=f'Aviso {tipo}',
                text=[f"Puntuación: {v['probabilidad']:.3f}" for v in p]),row=3,col=1)
        fig.update_yaxes(title_text='Voltaje (V)',row=1,col=1)
        fig.update_yaxes(title_text='Estado',tickvals=[0,1],ticktext=['0 · Ocupada','1 · Libre'],range=[-.15,1.15],row=2,col=1)
        fig.update_yaxes(title_text='Eventos',tickvals=[0,1,2,3],ticktext=['Salto','Bloqueo','Aviso salto','Aviso bloqueo'],row=3,col=1)
        fig.update_xaxes(tickformat='%d/%m %H:%M',tickformatstops=[{'dtickrange':[None,60000],'value':'%H:%M:%S'},{'dtickrange':[60000,None],'value':'%d/%m %H:%M'}])
        fig.update_layout(height=720,hovermode='closest',title='Mediciones e incidencias (UTC)')
        st.plotly_chart(fig,use_container_width=True)
        return fig
