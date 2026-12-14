"""Funciones puras de visualización/evaluación retrospectiva; sin clases de dominio."""
from bisect import bisect_right
from collections import defaultdict
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

TIPOS=('salto_voltaje','bloqueo_prolongado')
COLORES={('a','voltageReceiver1'):'#2563eb',('a','voltageReceiver2'):'#0891b2',('b','voltageReceiver1'):'#dc2626',('b','voltageReceiver2'):'#9333ea'}

def _fecha(v):return pd.Timestamp(v).tz_convert('UTC') if pd.Timestamp(v).tzinfo else pd.Timestamp(v).tz_localize('UTC')

def _emparejar(datos):
    """Evaluación offline de la selección. Ventana estricta (emisión, hasta].
    Cada aviso puede cubrir varios eventos; cada evento se cuenta una sola vez.
    En bloqueos se usa inicio de ausencia, no confirmación (+120 s).
    """
    df=pd.DataFrame(datos.get('mediciones',[]));events=datos.get('detectadas',[]);avisos=[p for p in datos.get('predichas',[]) if p['tipo'] in TIPOS]
    grupos=defaultdict(list)
    for i,e in enumerate(events):
        if e['tipo'] in TIPOS:grupos[(str(e.get('idDispositivo','')),e['tipo'])].append((_fecha(e.get('inicio',e['momento'])),i,e))
    for g in grupos.values():g.sort(key=lambda v:(v[0],v[1]))
    indices={k:[v[0] for v in g] for k,g in grupos.items()}
    cobertura=defaultdict(list);filas=[]
    limites={}
    if not df.empty:
        df['time']=pd.to_datetime(df.time,format='ISO8601',utc=True)
        for k,g in df.groupby('ttc_id'):limites[str(k)]=(g.time.min(),g.time.max())
    cobertura_datos=datos.get('cobertura',{});analizado=datos.get('_analizado',True)
    for j,p in enumerate(avisos):
        clave=(str(p.get('idDispositivo','')),p['tipo']);t=_fecha(p['emitidaEn']);h=_fecha(p.get('hasta',t+pd.Timedelta(seconds=60)))
        g=grupos[clave];idx=indices.get(clave,[]);coinciden=g[bisect_right(idx,t):bisect_right(idx,h)]
        for onset,i,e in coinciden:cobertura[i].append(t)
        # Para declarar ausencia de bloqueo hay que poder observar su confirmación.
        cierre=h+pd.Timedelta(seconds=120 if p['tipo']=='bloqueo_prolongado' else 0)
        fin=limites.get(clave[0],(None,None))[1]
        if cobertura_datos.get('finDatos') and not cobertura_datos.get('exacto'):
            fin=_fecha(cobertura_datos['finDatos'])
            if cobertura_datos.get('finSeleccion'):fin=min(fin,_fecha(cobertura_datos['finSeleccion'])-pd.Timedelta(nanoseconds=1))
        estado='Acertado' if coinciden else ('Falsa alarma' if analizado and fin is not None and fin>cierre else 'No evaluable')
        primero=coinciden[0] if coinciden else None
        filas.append(dict(id_aviso=p.get('id',str(j)),dispositivo=clave[0],tipo=clave[1],emision=t,hasta=h,resultado=estado,incidencias=len(coinciden),id_primera_incidencia=primero[2].get('id') if primero else None,ids_incidencias='; '.join(str(v[2].get('id',v[1])) for v in coinciden),inicio_incidencia=primero[0] if primero else None,confirmacion=_fecha(primero[2]['momento']) if primero else None,anticipacion_s=(primero[0]-t).total_seconds() if primero else None,puntuacion=p.get('probabilidad')))
    ef=[]
    for i,e in enumerate(events):
        if e['tipo'] not in TIPOS:continue
        k=(str(e.get('idDispositivo','')),e['tipo']);t=_fecha(e.get('inicio',e['momento']));a=cobertura[i];ini,fin=limites.get(k[0],(None,None))
        # Excluir inicio de selección y calentamiento de 120 s. Conservador:
        # si no existe toda la ventana anterior no se declara un fallo.
        evaluable=ini is not None and t>=ini+pd.Timedelta(seconds=180)
        if cobertura_datos.get('inicioDatos') and not cobertura_datos.get('exacto'):
            primera=(_fecha(cobertura_datos['inicioDatos'])+pd.Timedelta(seconds=120)).ceil('10s')
            if cobertura_datos.get('inicioSeleccion'):primera=max(primera,_fecha(cobertura_datos['inicioSeleccion']).ceil('10s'))
            evaluable=t>=primera+pd.Timedelta(seconds=60)
        evaluable=evaluable and analizado
        ef.append(dict(id_incidencia=e.get('id',str(i)),dispositivo=k[0],tipo=k[1],inicio=t,confirmacion=_fecha(e['momento']),resultado='Anticipada' if a else ('No anticipada' if evaluable else 'No evaluable'),avisos=len(a),primera_emision=min(a) if a else None,anticipacion_s=(t-min(a)).total_seconds() if a else None))
    return pd.DataFrame(filas),pd.DataFrame(ef)

def _evaluar_estado(datos):
    df=pd.DataFrame(datos.get('mediciones',[]));p=pd.DataFrame([v for v in datos.get('predichas',[]) if v['tipo']=='estado_ocupacion'])
    if df.empty or p.empty:return pd.DataFrame()
    df['time']=pd.to_datetime(df.time,format='ISO8601',utc=True);s=df.dropna(subset=['estado']).drop_duplicates('time').sort_values('time')
    if s.empty:return pd.DataFrame()
    p['emitidaEn']=pd.to_datetime(p.emitidaEn,format='ISO8601',utc=True);p['objetivoEn']=pd.to_datetime(p.objetivoEn,format='ISO8601',utc=True)
    r=pd.merge_asof(p.sort_values('objetivoEn'),s[['time','estado']].rename(columns={'time':'observadoEn','estado':'estadoReal'}),left_on='objetivoEn',right_on='observadoEn',direction='backward',tolerance=pd.Timedelta(seconds=90))
    valido=r.observadoEn.gt(r.emitidaEn)&r.objetivoEn.le(s.time.max());r.loc[~valido,'estadoReal']=np.nan
    r['resultado']=np.where(~valido,'No evaluable',np.where(r.estadoReal.eq(r.estadoPredicho),'Acertado','Incorrecto'))
    return r[['emitidaEn','objetivoEn','observadoEn','estadoPredicho','estadoReal','probabilidadOcupacion','resultado']]

def _iso(s):return [None if pd.isna(t) else t.isoformat() for t in s]

def _cortes(s,t,y,seg):
    s=s.sort_values(t);g=s[t].diff().dt.total_seconds().gt(seg)
    c=pd.DataFrame({t:s.loc[g,t]-pd.Timedelta(microseconds=1),y:np.nan})
    return pd.concat([s,c],ignore_index=True).sort_values(t)

def _resolucion(df,modo):
    if modo!='Auto':return modo
    if df.empty:return '1min'
    minutos=(df.time.max()-df.time.min()).total_seconds()/60
    return '1min' if minutos<=900 else '5min' if minutos<=4500 else '15min' if minutos<=13500 else '1h'

def _figura(datos,detalle=False,objetivo=False,superponer=False):
    vista=datos.get('_vista',{});df=pd.DataFrame(datos.get('mediciones',[]));p=pd.DataFrame([v for v in datos.get('predichas',[]) if v['tipo']=='estado_ocupacion']);a,e=_emparejar(datos)
    fig=make_subplots(rows=4,cols=1,shared_xaxes=True,row_heights=[.48,.16,.16,.20],vertical_spacing=.045,subplot_titles=('Voltajes · media y rango','Estado observado','Estado anticipado al emitir','Incidencias y avisos'))
    if not df.empty:
        df['time']=pd.to_datetime(df.time,format='ISO8601',utc=True)
        res=_resolucion(df,'Individual' if detalle else vista.get('resolucion','Auto'))
        if vista.get('rango') and not detalle and vista.get('resolucion','Auto')=='Auto':res='1min'
        for canal in ('a','b'):
            if vista.get('canal','Ambos') not in ('Ambos',canal):continue
            for receptor in ('voltageReceiver1','voltageReceiver2'):
                if vista.get('receptor','Ambos') not in ('Ambos',receptor):continue
                sub=df.loc[df.ttc_channel.eq(canal),['time',receptor]].dropna().sort_values('time');color=COLORES[canal,receptor];nombre=f'R{receptor[-1]} · {canal}'
                if sub.empty:continue
                if res=='Individual':
                    q=_cortes(sub,'time',receptor,120);fig.add_trace(go.Scattergl(x=_iso(q.time),y=q[receptor],name=nombre,line={'color':color,'width':1.5},mode='lines',connectgaps=False),row=1,col=1)
                else:
                    ag=sub.set_index('time')[receptor].resample(res).agg(['mean','min','max','count']);xx=_iso(ag.index);y=ag['mean']
                    fig.add_trace(go.Scatter(x=xx,y=ag['min'],mode='lines',line={'width':0},showlegend=False,hoverinfo='skip',legendgroup=nombre,connectgaps=False),row=1,col=1)
                    fig.add_trace(go.Scatter(x=xx,y=ag['max'],mode='lines',line={'width':0},fill='tonexty',fillcolor='rgba('+','.join(str(int(color[i:i+2],16)) for i in (1,3,5))+',0.10)',showlegend=False,hoverinfo='skip',legendgroup=nombre,connectgaps=False),row=1,col=1)
                    fig.add_trace(go.Scattergl(x=xx,y=y,name=f'{nombre} ({res})',legendgroup=nombre,mode='lines',line={'color':color,'width':1.8},connectgaps=False,customdata=ag[['min','max','count']].to_numpy(),hovertemplate='%{x}<br>Media %{y:.3f} V<br>Mín %{customdata[0]:.3f} · Máx %{customdata[1]:.3f}<br>n=%{customdata[2]}<extra></extra>'),row=1,col=1)
        s=df.dropna(subset=['estado']).drop_duplicates('time').sort_values('time')[['time','estado']];s=_cortes(s,'time','estado',90)
        # Conservar transiciones, extremos y cortes sin dibujar cada estado idéntico.
        keep=s.estado.ne(s.estado.shift())|s.estado.ne(s.estado.shift(-1));s=s.loc[keep]
        fig.add_trace(go.Scatter(x=_iso(s.time),y=s.estado,name='Estado observado (0/1)',mode='lines+markers' if len(s)<200 else 'lines',marker={'size':4},line={'shape':'hv','color':'#2563eb','width':3},connectgaps=False),row=2,col=1)
    if not p.empty:
        p['emitidaEn']=pd.to_datetime(p.emitidaEn,format='ISO8601',utc=True);q=_cortes(p,'emitidaEn','estadoPredicho',10)
        if len(q)>10000:
            keep=q.estadoPredicho.ne(q.estadoPredicho.shift())|q.estadoPredicho.ne(q.estadoPredicho.shift(-1));q=q.loc[keep]
        fig.add_trace(go.Scatter(x=_iso(q.emitidaEn),y=q.estadoPredicho,name='Estado anticipado (al emitir)',mode='lines+markers' if len(q)<200 else 'lines',marker={'size':4},line={'shape':'hv','dash':'dash','color':'#d97706','width':3},connectgaps=False,customdata=q[['objetivoEn','probabilidadOcupacion']].to_numpy(),hovertemplate='Emisión %{x}<br>Estado futuro %{y}<br>Objetivo %{customdata[0]}<br>Puntuación %{customdata[1]:.3f}<extra></extra>'),row=3,col=1)
        if superponer:fig.add_trace(go.Scatter(x=_iso(q.emitidaEn),y=q.estadoPredicho,name='Anticipado superpuesto',mode='lines+markers' if len(q)<200 else 'lines',line={'shape':'hv','dash':'dash','color':'#d97706','width':1.8},marker={'size':4,'symbol':'circle-open'},connectgaps=False),row=2,col=1)
        if objetivo:fig.add_trace(go.Scattergl(x=p.objetivoEn,y=p.estadoPredicho,name='Predicción en fecha objetivo',mode='markers',marker={'color':'#7c3aed','size':5,'symbol':'diamond'}),row=2,col=1)
    for i,tipo in enumerate(TIPOS):
        if not e.empty:
            sub=e[e.tipo.eq(tipo)]
            fig.add_trace(go.Scattergl(x=_iso(sub.confirmacion),y=[i]*len(sub),mode='markers',marker={'color':'#dc2626','symbol':'x','size':9},name='Detectado · '+tipo,customdata=sub[['inicio','resultado','avisos']].astype(str).to_numpy(),hovertemplate='Confirmación %{x}<br>Inicio %{customdata[0]}<br>%{customdata[1]}<br>Avisos %{customdata[2]}<extra></extra>'),row=4,col=1)
        if not a.empty:
            for estado,color in [('Acertado','#15803d'),('Falsa alarma','#dc2626'),('No evaluable','#64748b')]:
                sub=a[a.tipo.eq(tipo)&a.resultado.eq(estado)]
                if sub.empty:continue
                fig.add_trace(go.Scattergl(x=_iso(sub.emision),y=[i+2]*len(sub),mode='markers',marker={'color':color,'symbol':'circle-open','size':7},name=f'{tipo} · {estado}',customdata=sub[['hasta','inicio_incidencia','anticipacion_s','incidencias']].astype(str).to_numpy(),hovertemplate='Emisión %{x}<br>Hasta %{customdata[0]}<br>Primer inicio %{customdata[1]}<br>Anticipación (s) %{customdata[2]}<br>Eventos %{customdata[3]}<extra></extra>'),row=4,col=1)
    fig.update_xaxes(type='date',tickformat='%d/%m %H:%M',tickformatstops=[{'dtickrange':[None,60000],'value':'%H:%M:%S'},{'dtickrange':[60000,None],'value':'%d/%m %H:%M'}])
    fig.update_xaxes(rangeslider={'visible':True,'thickness':.045},rangeselector={'buttons':[{'count':15,'label':'15 min','step':'minute','stepmode':'backward'},{'count':1,'label':'1 h','step':'hour','stepmode':'backward'},{'count':1,'label':'1 día','step':'day','stepmode':'backward'},{'step':'all','label':'Todo'}]},row=4,col=1)
    fig.update_yaxes(title_text='V',row=1,col=1)
    for r in (2,3):fig.update_yaxes(tickvals=[0,1],ticktext=['0 · Ocupada','1 · Libre'],range=[-.18,1.18],row=r,col=1)
    fig.update_yaxes(tickvals=[0,1,2,3],ticktext=['Salto','Bloqueo','Aviso salto','Aviso bloqueo'],range=[-.5,3.5],row=4,col=1)
    if vista.get('rango'):fig.update_xaxes(range=vista['rango'])
    elif not df.empty:
        ini=df.time.min();fin=df.time.max()
        if not p.empty:
            ini=min(ini,p.emitidaEn.min());fin=max(fin,p.emitidaEn.max())
            if objetivo:fin=max(fin,pd.to_datetime(p.objetivoEn,format='ISO8601',utc=True).max())
        if ini==fin:fin+=pd.Timedelta(seconds=1)
        fig.update_xaxes(range=[ini.isoformat(),fin.isoformat()])
    foco=vista.get('evento')
    if foco:
        for campo,color in [('inicio','#dc2626'),('confirmacion','#9333ea'),('primera_emision','#15803d')]:
            valor=foco.get(campo)
            if valor is not None and not pd.isna(valor) and (campo!='confirmacion' or valor!=foco.get('inicio')):
                fig.add_shape(type='line',xref='x4',yref='paper',x0=valor,x1=valor,y0=0,y1=1,line={'color':color,'width':1.5,'dash':'dot'})
        if foco.get('primera_emision') is not None and not pd.isna(foco['primera_emision']):
            t=_fecha(foco['primera_emision']);fig.add_shape(type='rect',xref='x4',yref='paper',x0=t.isoformat(),x1=(t+pd.Timedelta(seconds=60)).isoformat(),y0=0,y1=1,line={'width':0},fillcolor='rgba(21,128,61,0.07)',layer='below')
    fig.update_layout(height=950,hovermode='closest',dragmode='zoom',legend={'orientation':'h','y':1.12},margin={'t':115,'b':100},title='Mediciones e incidencias (UTC)',uirevision=str(vista.get('rango', (df.time.min(),df.time.max()) if not df.empty else 'todo')))
    return fig
