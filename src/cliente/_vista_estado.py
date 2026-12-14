"""Vista principal por episodios; funciones sin dependencia de Streamlit."""
import pandas as pd
import plotly.graph_objects as go
from ._visualizacion import _cortes,_iso,_resolucion,COLORES

def _estado(datos):
    df=pd.DataFrame(datos.get('mediciones',[]))
    if df.empty:return pd.DataFrame(columns=['time','estado'])
    df['time']=pd.to_datetime(df.time,format='ISO8601',utc=True)
    return df.dropna(subset=['estado']).drop_duplicates('time').sort_values('time')[['time','estado']]

def _episodios(datos):
    s=_estado(datos);c=s.loc[s.estado.ne(s.estado.shift()) & s.estado.shift().notna()];r=[]
    entrada=None
    for t,e in zip(c.time,c.estado):
        if e==0:entrada=t
        elif entrada is not None:r.append((entrada,t));entrada=None
        else:r.append((t,t))
    if entrada is not None:r.append((entrada,entrada))
    return r

def _recortar(s,col,rango):
    if not rango or s.empty:return s
    a,b=map(pd.Timestamp,rango);prev=s.loc[s[col]<a].tail(1);actual=s.loc[s[col].between(a,b)]
    # Conservar el estado anterior en el borde, pero nunca rellenar huecos.
    return pd.concat([prev,actual]).drop_duplicates(col)

def _figura_estado(datos,objetivo=False):
    vista=datos.get('_vista',{});rango=vista.get('rango');s=_estado(datos);p=pd.DataFrame([v for v in datos.get('predichas',[]) if v['tipo']=='estado_ocupacion']);f=go.Figure()
    if not s.empty:
        s=_cortes(_recortar(s,'time',rango),'time','estado',90)
        if not rango:s=s.loc[s.estado.ne(s.estado.shift())|s.estado.ne(s.estado.shift(-1))]
        f.add_trace(go.Scatter(x=_iso(s.time),y=s.estado,name='Estado observado (0/1)',mode='lines',line={'shape':'hv','color':'#2563eb','width':5},connectgaps=False,hovertemplate='%{x}<br>Observado %{y}<extra></extra>'))
    if not p.empty:
        for col in ('emitidaEn','objetivoEn'):p[col]=pd.to_datetime(p[col],format='ISO8601',utc=True)
        eje='objetivoEn' if objetivo else 'emitidaEn';p=_cortes(_recortar(p.sort_values(eje),eje,rango),eje,'estadoPredicho',10)
        if not rango:p=p.loc[p.estadoPredicho.ne(p.estadoPredicho.shift())|p.estadoPredicho.ne(p.estadoPredicho.shift(-1))]
        f.add_trace(go.Scatter(x=_iso(p[eje]),y=p.estadoPredicho,name='Predicción en fecha objetivo' if objetivo else 'Estado anticipado (al emitir)',mode='lines+markers',line={'shape':'hv','dash':'dash','color':'#d97706','width':2.5},marker={'size':5,'symbol':'circle-open'},connectgaps=False,customdata=p[['objetivoEn','emitidaEn','probabilidadOcupacion']].astype(str).to_numpy(),hovertemplate='Emisión %{customdata[1]}<br>Objetivo %{customdata[0]}<br>Pronóstico %{y}<br>Puntuación %{customdata[2]}<extra></extra>'))
    f.update_xaxes(type='date',tickformat='%d/%m %H:%M:%S',title='Tiempo UTC',range=rango if rango else None)
    f.update_yaxes(tickvals=[0,1],ticktext=['0 · Ocupada','1 · Libre'],range=[-.18,1.18],fixedrange=True)
    f.update_layout(title='Estado observado y predicción a 60 segundos',height=400,dragmode='zoom',hovermode='closest',legend={'orientation':'h','y':1.16},margin={'t':105,'b':55},uirevision=str((rango,objetivo)))
    return f

def _figura_voltajes(datos):
    vista=datos.get('_vista',{});df=pd.DataFrame(datos.get('mediciones',[]));f=go.Figure();rango=vista.get('rango')
    if not df.empty:
        df['time']=pd.to_datetime(df.time,format='ISO8601',utc=True)
        if rango:df=df.loc[df.time.between(*map(pd.Timestamp,rango))]
        res=_resolucion(df,vista.get('resolucion','Auto'))
        for (c,r),color in COLORES.items():
            if vista.get('canal','Ambos') not in ('Ambos',c) or vista.get('receptor','Ambos') not in ('Ambos',r):continue
            s=df.loc[df.ttc_channel.eq(c),['time',r]].dropna().sort_values('time');nombre=f'R{r[-1]} · {c}'
            if s.empty:continue
            if res=='Individual':
                s=_cortes(s,'time',r,120);f.add_trace(go.Scattergl(x=_iso(s.time),y=s[r],name=nombre,mode='lines+markers' if len(s)<300 else 'lines',marker={'size':3},line={'color':color},connectgaps=False))
            else:
                ag=s.set_index('time')[r].resample(res).agg(['mean','min','max']);x=_iso(ag.index)
                rgba='rgba('+','.join(str(int(color[i:i+2],16)) for i in (1,3,5))+',0.10)'
                for col,fill in [('min',None),('max','tonexty')]:f.add_trace(go.Scatter(x=x,y=ag[col],mode='lines',line={'width':0},fill=fill,fillcolor=rgba,showlegend=False,hoverinfo='skip',legendgroup=nombre,connectgaps=False))
                f.add_trace(go.Scatter(x=x,y=ag['mean'],name=nombre,legendgroup=nombre,mode='lines+markers' if len(ag)<50 else 'lines',marker={'size':3},line={'color':color},customdata=ag[['min','max']].to_numpy(),hovertemplate='%{x}<br>Media %{y:.3f} V<br>Mín %{customdata[0]:.3f}<br>Máx %{customdata[1]:.3f}<extra></extra>',connectgaps=False))
    f.update_xaxes(type='date',range=rango if rango else None,title='Tiempo UTC');f.update_yaxes(title='Voltaje (V)');f.update_layout(height=380,dragmode='zoom',legend={'orientation':'h','y':1.12},margin={'t':65},uirevision=str(vista))
    return f

def _figura_incidencia(evento, coincidencias):
    """Cada fila es un aviso para el evento elegido; banda = horizonte."""
    f=go.Figure();inicio=pd.Timestamp(evento['inicio']);confirmacion=pd.Timestamp(evento['confirmacion']);a=inicio-pd.Timedelta(seconds=75);b=max(confirmacion,inicio)+pd.Timedelta(seconds=30)
    for i,(_,r) in enumerate(coincidencias.iterrows(),1):
        t=pd.Timestamp(r.emision);h=pd.Timestamp(r.hasta);b=max(b,h+pd.Timedelta(seconds=5));a=min(a,t-pd.Timedelta(seconds=5))
        f.add_trace(go.Scatter(x=[t.isoformat(),h.isoformat()],y=[i,i],mode='lines+markers',name=f'Aviso {i}',line={'width':6,'color':'#15803d'},marker={'size':7},hovertemplate='%{x}<extra>'+f'Aviso {i}'+'</extra>'))
    f.add_trace(go.Scatter(x=[inicio.isoformat()],y=[0],mode='markers',name='Inicio observado',marker={'symbol':'x','size':14,'color':'#dc2626'}))
    if inicio!=confirmacion:f.add_trace(go.Scatter(x=[confirmacion.isoformat()],y=[0],mode='markers',name='Confirmación',marker={'symbol':'diamond','size':11,'color':'#7c3aed'}))
    f.add_shape(type='line',xref='x',yref='paper',x0=inicio.isoformat(),x1=inicio.isoformat(),y0=0,y1=1,line={'color':'#dc2626','dash':'dot'})
    f.update_xaxes(type='date',range=[a.isoformat(),b.isoformat()],title='Tiempo UTC');f.update_yaxes(tickvals=list(range(len(coincidencias)+1)),ticktext=['Incidencia']+[f'Aviso {i}' for i in range(1,len(coincidencias)+1)],range=[-.5,max(.5,len(coincidencias)+.5)])
    f.update_layout(title='Horizontes de los avisos que cubren esta incidencia',height=min(650,250+30*len(coincidencias)),showlegend=True,legend={'orientation':'h','y':1.16},margin={'t':105});return f
