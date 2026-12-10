import streamlit as st
from urllib.parse import quote
from src.cliente.vistaWeb import VistaWeb

st.set_page_config(page_title='Incidencias ferroviarias G05',layout='wide')
st.title('Gestión de incidencias ferroviarias')
st.caption('V2 · demostración académica · predicciones entrenadas con datos semisintéticos, no validadas para operación ferroviaria')
v=VistaWeb()
with st.sidebar:
    st.header('Importación')
    st.file_uploader('CSV de mediciones',type=['csv'],key='csv')
    st.text_area('Contexto opcional JSON (vía y posición)',value='null',key='contexto')
    if st.button('Importar CSV'):
        try: st.success(v.importarCSV())
        except Exception as e: st.error(str(e))
    st.header('Suscripciones')
    st.text_input('Identificador del gestor',key='gestor')
    tipo=st.selectbox('Tipo',['salto_voltaje','bloqueo_prolongado'])
    if st.button('Suscribirse'):
        try: st.success(v.suscribirse(tipo))
        except Exception as e: st.error(str(e))
    if st.button('Consultar publicaciones'):
        try:
            gestor=quote(st.session_state.gestor,safe='')
            st.session_state.publicaciones=v._pedir('GET',f'/gestores/{gestor}/publicaciones')
        except Exception as e: st.error(str(e))
try: ids=v._pedir('GET','/dispositivos')
except Exception as e: st.error(str(e)); st.stop()
if ids:
    st.selectbox('Dispositivo',ids,key='dispositivo')
    a,b=st.columns(2)
    a.text_input('Inicio ISO 8601 (opcional)',placeholder='2025-04-04T22:00:00Z',key='inicio')
    b.text_input('Fin exclusivo (opcional)',placeholder='2025-04-04T23:00:00Z',key='fin')
    st.caption('Sin fechas: archivo completo. Inicio sin fin: instante exacto. Para conjuntos grandes, selecciona un intervalo.')
    if st.button('Analizar y mostrar resultados'):
        try:
            resultado=v.solicitarAnalisis()
            st.session_state.resultado=resultado
            st.session_state.grafica=v._pedir('GET',f'/dispositivos/{quote(str(st.session_state.dispositivo),safe="")}/grafica',params=v._tiempo())
        except Exception as e: st.error(str(e))
    if st.button('Mostrar gráficas sin analizar'):
        try: st.session_state.grafica=v._pedir('GET',f'/dispositivos/{quote(str(st.session_state.dispositivo),safe="")}/grafica',params=v._tiempo())
        except Exception as e: st.error(str(e))
else: st.info('Importa un CSV para comenzar.')
if 'grafica' in st.session_state: v.dibujarLineas(st.session_state.grafica)
if 'resultado' in st.session_state:
    r=st.session_state.resultado
    st.subheader('Resultados del último análisis')
    estados=[p for p in r['predichas'] if p['tipo']=='estado_ocupacion']; avisos=[p for p in r['predichas'] if p['tipo']!='estado_ocupacion']
    a,b,c=st.columns(3); a.metric('Incidencias detectadas',len(r['detectadas'])); b.metric('Avisos predictivos',len(avisos)); c.metric('Pronósticos de estado',len(estados))
    st.dataframe(r['detectadas']); st.dataframe(avisos)
    with st.expander('Predicciones de estado (emisión y objetivo)'): st.dataframe(estados)
if 'publicaciones' in st.session_state:
    st.subheader('Publicaciones del gestor'); st.dataframe(st.session_state.publicaciones)
