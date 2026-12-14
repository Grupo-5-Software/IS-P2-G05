import streamlit as st
import pandas as pd
from urllib.parse import quote
from src.cliente.vistaWeb import VistaWeb
from src.cliente._visualizacion import _emparejar,_evaluar_estado

st.set_page_config(page_title='Incidencias ferroviarias G05',layout='wide')
st.title('Gestión de incidencias ferroviarias')
st.caption('V2 · ajuste final · demostración académica. Modelos semisintéticos, no validados para operación ferroviaria.')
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
    st.selectbox('Dispositivo',ids,key='dispositivo')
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
    avisos,eventos=_emparejar(g)
    estados=_evaluar_estado(g)
    tabs=st.tabs(['Gráficas','Avisos e incidencias','Evaluación del estado'])
    with tabs[0]:
        st.subheader('Explorador temporal')
        a,b,c=st.columns(3)
        resolucion=a.selectbox('Resolución de voltajes',['Auto','1min','5min','15min','1h'],help='Auto adapta la agregación a la duración. La banda conserva mínimos y máximos de cada intervalo.')
        canal=b.selectbox('Canal',['Ambos','a','b']);receptor=c.selectbox('Receptor',['Ambos','voltageReceiver1','voltageReceiver2'])
        vista={'resolucion':resolucion,'canal':canal,'receptor':receptor}
        if not eventos.empty:
            opciones=[None]+list(eventos.index)
            sel=st.selectbox('Enfocar una incidencia (±5 minutos)',opciones,format_func=lambda i:'Vista completa / zoom libre' if i is None else f"{eventos.loc[i,'tipo']} · {eventos.loc[i,'inicio']} · {eventos.loc[i,'resultado']}")
            if sel is not None:
                ini=eventos.loc[sel,'inicio'];fin=eventos.loc[sel,'confirmacion'];vista['rango']=[(ini-pd.Timedelta(minutes=5)).isoformat(),(fin+pd.Timedelta(minutes=5)).isoformat()]
                vista['evento']=eventos.loc[sel].to_dict()
                st.caption('Foco: línea roja = inicio; morada = confirmación del bloqueo; verde = primer aviso acertado. La banda verde representa su horizonte de 60 s.')
        v.dibujarLineas({**g,'_vista':vista})
    with tabs[1]:
        st.subheader('Emparejamiento retrospectivo')
        st.caption('Un aviso es correcto si una incidencia del mismo circuito y tipo comienza después de la emisión y antes o exactamente en su límite de 60 s. Un bloqueo se confirma más tarde, tras superar 120 s. Se evalúan solo eventos observados en la selección, no averías físicas desconocidas.')
        for t in ('salto_voltaje','bloqueo_prolongado'):
            a=avisos[avisos.tipo.eq(t)] if not avisos.empty else avisos;e=eventos[eventos.tipo.eq(t)] if not eventos.empty else eventos
            ac=int(a.resultado.eq('Acertado').sum()) if len(a) else 0;fp=int(a.resultado.eq('Falsa alarma').sum()) if len(a) else 0;pend=len(a)-ac-fp
            ant=int(e.resultado.eq('Anticipada').sum()) if len(e) else 0;no=int(e.resultado.eq('No anticipada').sum()) if len(e) else 0
            st.markdown('**'+t+'**');c1,c2,c3,c4=st.columns(4);c1.metric('Avisos acertados',ac);c2.metric('Falsas alarmas',fp);c3.metric('Avisos sin evaluar',pend);c4.metric('Eventos anticipados',f'{ant}/{ant+no}' if ant+no else 'N/D')
        st.caption('Varios avisos pueden cubrir el mismo evento. En la tabla de incidencias se cuenta cada ID una sola vez; la tabla de avisos indica el primer inicio y el número total cubierto. Los límites de la selección pueden dejar casos no evaluables.')
        st.dataframe(avisos,use_container_width=True);st.download_button('Descargar emparejamiento de avisos',avisos.to_csv(index=False),'avisos_evaluados.csv','text/csv')
        st.dataframe(eventos,use_container_width=True);st.download_button('Descargar cobertura de incidencias',eventos.to_csv(index=False),'incidencias_evaluadas.csv','text/csv')
    with tabs[2]:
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
    with st.expander('Resultados originales de la API'):st.dataframe(r['detectadas']);st.dataframe(avisos);st.dataframe(estados)
if 'publicaciones' in st.session_state:
    st.subheader('Publicaciones del gestor '+st.session_state.get('gestor_consulta',''))
    st.caption('Incidencias detectadas y publicadas durante esta sesión del servidor, filtradas por los tipos suscritos.')
    st.dataframe(st.session_state.publicaciones)
