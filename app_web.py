import streamlit as st
import pandas as pd
from urllib.parse import quote
from src.cliente.vistaWeb import VistaWeb
from src.cliente._visualizacion import _emparejar,_evaluar_estado
from src.cliente._vista_estado import _episodios,_figura_incidencia

st.set_page_config(page_title='Incidencias ferroviarias G05',layout='wide')
st.title('Gestión de incidencias ferroviarias')
st.caption('V2 · demostración académica. Predicción de estado como objetivo principal. Modelos no validados para operación ferroviaria.')
v=VistaWeb()
with st.sidebar:
    st.header('Importación')
    st.file_uploader('CSV de mediciones',type=['csv'],key='csv')
    st.text_area('Contexto opcional JSON (vía y posición)',value='null',key='contexto')
    if st.button('Importar CSV'):
        for k in ('resultado','grafica','seleccion','publicaciones'):st.session_state.pop(k,None)
        try:
            respuesta=v.importarCSV();st.session_state.archivo_importado=st.session_state.csv.name
            st.success(f"Importado: {st.session_state.archivo_importado} · {respuesta}")
        except Exception as e:
            st.error(str(e));st.info('Si estás cambiando entre copias original y semisintética del mismo circuito, reinicia FastAPI para vaciar la memoria y vuelve a importar. No se han sustituido los datos anteriores si la importación ha fallado.')
    if st.session_state.get('archivo_importado'):
        st.caption('Última importación correcta: '+st.session_state.archivo_importado)
        if st.session_state.get('csv') is not None and st.session_state.csv.name!=st.session_state.archivo_importado:
            st.warning('El archivo seleccionado todavía no es el que se ha importado. Pulsa Importar CSV.')
    st.header('Suscripciones')
    st.caption('El gestor consulta incidencias ya detectadas de los tipos suscritos. No recibe avisos predictivos ni notificaciones externas.')
    st.text_input('Identificador del gestor',key='gestor')
    tipo=st.selectbox('Tipo',['salto_voltaje','bloqueo_prolongado'])
    if st.button('Suscribirse'):
        try: st.success(v.suscribirse(tipo))
        except Exception as e: st.error(str(e))
    if st.button('Consultar publicaciones'):
        st.session_state.pop('publicaciones',None)
        try:
            gestor=quote(st.session_state.gestor.strip(),safe='')
            if not gestor:raise ValueError('Introduce un identificador de gestor')
            st.session_state.publicaciones=v._pedir('GET',f'/gestores/{gestor}/publicaciones');st.session_state.gestor_consulta=st.session_state.gestor.strip()
        except Exception as e: st.error(str(e))
try: ids=v._pedir('GET','/dispositivos')
except Exception as e: st.error(str(e));st.stop()
if ids:
    st.selectbox('Dispositivo',ids,key='dispositivo',index=ids.index('7') if '7' in ids else 0)
    if 'SIM-ANTERIOR-7' in ids: st.warning('Escenario MULTICIRCUITO SIMULADO: sensor anterior artificial. Selecciona 7 para predecir su estado. No equivale a datos reales adicionales.')
    a,b=st.columns(2)
    a.text_input('Inicio ISO 8601 (opcional)',placeholder='2025-04-04T22:00:00Z',key='inicio')
    b.text_input('Fin exclusivo (opcional)',placeholder='2025-04-04T23:00:00Z',key='fin')
    st.caption('Sin fechas: archivo completo. Inicio sin fin: instante exacto. Después del análisis puedes ampliar o enfocar eventos sin volver a ejecutar el modelo.')
    analizar=st.button('Analizar y mostrar resultados',type='primary');solo=st.button('Mostrar gráficas sin analizar')
    if analizar or solo:
        for k in ('resultado','grafica','seleccion'):st.session_state.pop(k,None)
        try:
            with st.spinner('Procesando mediciones y resultados…'):
                resultado=v.solicitarAnalisis() if analizar else None
                grafica=v._pedir('GET',f'/dispositivos/{quote(str(st.session_state.dispositivo),safe="")}/grafica',params=v._tiempo())
                grafica['_analizado']=analizar;st.session_state.grafica=grafica;st.session_state.seleccion=(str(st.session_state.dispositivo),st.session_state.get('inicio') or 'todo',st.session_state.get('fin') or 'todo')
                if resultado is not None:st.session_state.resultado=resultado
        except Exception as e:st.error(str(e))
else:
    for k in ('resultado','grafica','seleccion','archivo_importado'):st.session_state.pop(k,None)
    st.info('Importa un CSV para comenzar.')
if 'grafica' in st.session_state:
    g=st.session_state.grafica
    st.caption('Selección mostrada: '+ ' · '.join(st.session_state.get('seleccion',('sin selección',))))
    if not g.get('_analizado',False):st.info('Gráfica sin nuevo análisis: puede contener resultados históricos. No se declaran nuevas falsas alarmas ni eventos no anticipados hasta analizar la selección.')
    pestaña=st.radio('Vista',['Estado y voltajes','Avisos e incidencias','Evaluación del estado'],horizontal=True,label_visibility='collapsed')
    if pestaña=='Estado y voltajes':
        st.subheader('Estado de ocupación — gráfica principal')
        episodios=_episodios(g)
        opciones=list(range(len(episodios)))+[None]
        ep=st.selectbox('Paso de tren / cambio observado',opciones,format_func=lambda i:'Todo el intervalo analizado' if i is None else f'{i+1} · {episodios[i][0]:%d/%m %H:%M:%S} → {episodios[i][1]:%H:%M:%S} UTC')
        vista={}
        if ep is not None:
            antes=st.select_slider('Contexto a ambos lados',options=[1,2,3,5,10,15],value=2,format_func=lambda n:f'{n} min')
            a,b=episodios[ep];vista['rango']=[(a-pd.Timedelta(minutes=antes)).isoformat(),(b+pd.Timedelta(minutes=antes)).isoformat()]
        st.caption(f'{len(episodios)} episodios/cambios observados. Seleccionar uno no recalcula el modelo. Arrastra para ampliar; doble clic para restablecer.')
        modos={p.get('modo','un_circuito') for p in g.get('predichas',[]) if p['tipo']=='estado_ocupacion'}
        if 'multicircuito_simulado' in modos:st.warning('Predicción de estado con sensor anterior SIMULADO (no evidencia ferroviaria real).')
        a,b,c=st.columns(3);vista['resolucion']=a.selectbox('Voltaje: resolución',['Individual','Auto','1min','5min','15min','1h'],index=0 if ep is not None else 1);vista['canal']=b.selectbox('Voltaje: canal',['Ambos','a','b']);vista['receptor']=c.selectbox('Voltaje: receptor',['Ambos','voltageReceiver1','voltageReceiver2'])
        if ep is None and vista['resolucion']=='Individual':st.caption('La vista completa individual puede contener muchos puntos.')
        v.dibujarLineas({**g,'_vista':vista})
        st.caption('La selección del episodio es retrospectiva y no constituye una mejora de las métricas globales.')
    elif pestaña=='Avisos e incidencias':
        avisos,eventos=_emparejar(g)
        st.subheader('Emparejamiento retrospectivo')
        st.caption('Un aviso es correcto si una incidencia del mismo circuito y tipo comienza después de la emisión y antes o exactamente en su límite de 60 s. Un bloqueo se confirma más tarde, tras superar 120 s. Se evalúan solo eventos observados en la selección, no averías físicas desconocidas.')
        for t in ('salto_voltaje','bloqueo_prolongado'):
            a=avisos[avisos.tipo.eq(t)] if not avisos.empty else avisos;e=eventos[eventos.tipo.eq(t)] if not eventos.empty else eventos
            ac=int(a.resultado.eq('Acertado').sum()) if len(a) else 0;fp=int(a.resultado.eq('Falsa alarma').sum()) if len(a) else 0;pend=len(a)-ac-fp
            ant=int(e.resultado.eq('Anticipada').sum()) if len(e) else 0;no=int(e.resultado.eq('No anticipada').sum()) if len(e) else 0
            st.markdown(f'**{t} · {len(e)} incidencias detectadas**');c1,c2,c3,c4=st.columns(4);c1.metric('Avisos acertados',ac);c2.metric('Falsas alarmas',fp);c3.metric('Avisos sin evaluar',pend);c4.metric('Eventos anticipados',f'{ant}/{ant+no}' if ant+no else 'N/D')
        st.caption('Varios avisos pueden cubrir el mismo evento. En la tabla de incidencias se cuenta cada ID una sola vez; la tabla de avisos indica el primer inicio y el número total cubierto. Los límites de la selección pueden dejar casos no evaluables.')
        if not eventos.empty:
            st.markdown('**Consultar una incidencia observada**')
            i=st.selectbox('Incidencia',list(eventos.index),format_func=lambda i:f"{eventos.loc[i,'tipo']} · {eventos.loc[i,'inicio']}")
            e=eventos.loc[i];st.write(f"Inicio: {e.inicio} · Confirmación: {e.confirmacion} · {e.resultado}")
            coincidencias=pd.DataFrame()
            if not avisos.empty:
                coincidencias=avisos[avisos.ids_incidencias.fillna('').map(lambda ids:str(e.id_incidencia) in ids.split('; '))]
                st.dataframe(coincidencias[['emision','hasta','anticipacion_s','puntuacion','resultado']],use_container_width=True)
            st.plotly_chart(_figura_incidencia(e,coincidencias),use_container_width=True,config={'displaylogo':False})
            if e.avisos==0:st.info('Ningún aviso del mismo tipo y circuito cubre el inicio de esta incidencia.')
        st.caption('Ground truth operativo = incidencias reconstruidas con los umbrales sobre las mediciones; el manifiesto sintético es un registro independiente de las modificaciones, no una variable de entrada del ML.')
        st.dataframe(avisos,use_container_width=True);st.download_button('Descargar emparejamiento de avisos',avisos.to_csv(index=False),'avisos_evaluados.csv','text/csv')
        st.dataframe(eventos,use_container_width=True);st.download_button('Descargar cobertura de incidencias',eventos.to_csv(index=False),'incidencias_evaluadas.csv','text/csv')
    else:
        estados=_evaluar_estado(g)
        st.subheader('Estado previsto frente al observado en t+60 s')
        st.caption('Se compara con el último estado observado hasta la fecha objetivo, posterior a la emisión y con antigüedad máxima de 90 s. Si falta información, no se declara acierto ni error.')
        if not estados.empty:
            evaluados=estados[estados.resultado.ne('No evaluable')];ac=int(evaluados.resultado.eq('Acertado').sum());real=evaluados.estadoReal.eq(0);pred=evaluados.estadoPredicho.eq(0);tp=int((real&pred).sum());fp=int((~real&pred).sum());fn=int((real&~pred).sum());f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None
            a,b,c,d=st.columns(4);a.metric('Aciertos',f'{ac}/{len(evaluados)}');b.metric('F1 ocupada',f'{f1:.1%}' if f1 is not None else 'N/D');c.metric('Ocupadas no previstas',fn);d.metric('Sin evaluar',len(estados)-len(evaluados))
            st.dataframe(estados,use_container_width=True);st.download_button('Descargar evaluación de estado',estados.to_csv(index=False),'estado_evaluado.csv','text/csv')
        else:st.info('No hay predicciones de estado evaluables en la selección.')
if 'resultado' in st.session_state:
    r=st.session_state.resultado
    st.subheader('Resultados del último análisis')
    estados=[p for p in r['predichas'] if p['tipo']=='estado_ocupacion'];avisos=[p for p in r['predichas'] if p['tipo']!='estado_ocupacion']
    a,b,c=st.columns(3);a.metric('Incidencias detectadas',len(r['detectadas']));b.metric('Avisos predictivos',len(avisos));c.metric('Pronósticos de estado',len(estados))
    if st.checkbox('Mostrar tablas originales de la API',value=False):st.dataframe(r['detectadas']);st.dataframe(avisos);st.dataframe(estados)
if 'publicaciones' in st.session_state:
    st.subheader('Publicaciones del gestor '+st.session_state.get('gestor_consulta',''))
    st.caption('Incidencias detectadas y publicadas durante esta sesión del servidor, filtradas por los tipos suscritos.')
    st.dataframe(st.session_state.publicaciones)
