
import streamlit as st
import pandas as pd

from urllib.parse import quote
from src.cliente.vistaWeb import VistaWeb
from src.cliente._visualizacion import _emparejar, _evaluar_estado
from src.cliente._vista_estado import _episodios


st.set_page_config(
    page_title="Incidencias ferroviarias G05",
    layout="wide"
)

st.title("Gestión de incidencias ferroviarias")
st.caption("Ingeniería del Software · Grupo 05")

v = VistaWeb()

TIPOS = {
    "salto_voltaje": "Salto de voltaje",
    "bloqueo_prolongado": "Bloqueo prolongado"
}

SECCIONES = {
    "estado": "Estado de ocupación",
    "voltajes": "Voltajes",
    "incidencias": "Incidencias y avisos"
}


# --------------------------------------------------
# Importación y suscripciones
# --------------------------------------------------

with st.sidebar:
    st.header("Datos")

    st.file_uploader(
        "CSV de mediciones",
        type=["csv"],
        key="csv"
    )

    with st.expander("Contexto del dispositivo"):
        st.text_area(
            "Contexto JSON opcional",
            value="null",
            key="contexto"
        )

    if st.button("Importar CSV", use_container_width=True):
        try:
            respuesta = v.importarCSV()

            for k in (
                "resultado", "grafica",
                "seleccion", "publicaciones"
            ):
                st.session_state.pop(k, None)

            st.session_state.archivo_importado = (
                st.session_state.csv.name
            )

            st.success("CSV importado correctamente")

        except Exception as e:
            st.error(str(e))
            st.info(
                "Si cambias de dataset para el mismo circuito, "
                "reinicia el servidor FastAPI antes de importar."
            )

    if st.session_state.get("archivo_importado"):
        st.caption(
            "Archivo importado: "
            + st.session_state.archivo_importado
        )

        if (
            st.session_state.get("csv") is not None
            and st.session_state.csv.name
            != st.session_state.archivo_importado
        ):
            st.warning("El nuevo CSV todavía no se ha importado.")

    st.divider()

    st.header("Visualización")

    visibles = st.multiselect(
        "Gráficas visibles",
        options=list(SECCIONES),
        default=list(SECCIONES),
        format_func=lambda s: SECCIONES[s]
    )

    with st.expander("Opciones de las gráficas"):
        objetivo = st.checkbox(
            "Alinear la predicción con su fecha objetivo",
            value=False
        )

        resolucion = st.selectbox(
            "Resolución de voltajes",
            ["Individual", "1min", "5min", "15min", "1h"],
            index=0,
            format_func=lambda r: {
                "Individual": "Todas las mediciones",
                "1min": "Resumen por minuto",
                "5min": "Resumen cada 5 minutos",
                "15min": "Resumen cada 15 minutos",
                "1h": "Resumen por hora"
            }[r]
        )

        canal = st.selectbox(
            "Canal",
            ["Ambos", "a", "b"]
        )

        receptor = st.selectbox(
            "Receptor",
            [
                "Ambos",
                "voltageReceiver1",
                "voltageReceiver2"
            ]
        )

    st.divider()

    st.header("Suscripciones")

    st.text_input(
        "Identificador del gestor",
        key="gestor"
    )

    tipo = st.selectbox(
        "Tipo de incidencia",
        list(TIPOS),
        format_func=lambda t: TIPOS[t]
    )

    if st.button("Suscribirse", use_container_width=True):
        try:
            v.suscribirse(tipo)
            st.success("Suscripción registrada")
        except Exception as e:
            st.error(str(e))

    if st.button(
        "Consultar publicaciones",
        use_container_width=True
    ):
        st.session_state.pop("publicaciones", None)

        try:
            gestor = st.session_state.gestor.strip()

            if not gestor:
                raise ValueError(
                    "Introduce un identificador de gestor"
                )

            gestor_url = quote(gestor, safe="")

            st.session_state.publicaciones = v._pedir(
                "GET",
                f"/gestores/{gestor_url}/publicaciones"
            )

            st.session_state.gestor_consulta = gestor

        except Exception as e:
            st.error(str(e))


# --------------------------------------------------
# Selección de dispositivo y análisis
# --------------------------------------------------

try:
    ids = v._pedir("GET", "/dispositivos")
except Exception as e:
    st.error(f"No se puede conectar con FastAPI: {e}")
    st.stop()

if not ids:
    for k in (
        "resultado", "grafica",
        "seleccion", "archivo_importado"
    ):
        st.session_state.pop(k, None)

    st.info("Importa un CSV para comenzar.")
    st.stop()

if (
    st.session_state.get("dispositivo")
    and st.session_state.dispositivo not in ids
):
    st.session_state.pop("dispositivo", None)

st.selectbox(
    "Dispositivo",
    ids,
    key="dispositivo",
    index=ids.index("7") if "7" in ids else 0
)

if "SIM-ANTERIOR-7" in ids:
    st.warning(
        "Escenario multicircuito simulado. "
        "Selecciona el dispositivo 7 para analizar "
        "las predicciones de estado con el sensor anterior artificial. "
        "No representa una validación con dos circuitos reales."
    )

with st.expander("Limitar el análisis por fechas (opcional)"):
    c1, c2 = st.columns(2)

    c1.text_input(
        "Inicio ISO 8601",
        key="inicio",
        placeholder="2025-04-24T11:00:00Z"
    )

    c2.text_input(
        "Fin exclusivo ISO 8601",
        key="fin",
        placeholder="2025-04-24T12:00:00Z"
    )

    st.caption(
        "Deja ambos campos vacíos para analizar el CSV completo."
    )

    solo = st.button("Visualizar sin ejecutar un nuevo análisis")

analizar = st.button(
    "Analizar y mostrar resultados",
    type="primary"
)

if analizar or solo:
    try:
        with st.spinner("Procesando mediciones y predicciones..."):

            resultado = (
                v.solicitarAnalisis()
                if analizar
                else None
            )

            dispositivo = quote(
                str(st.session_state.dispositivo),
                safe=""
            )

            grafica = v._pedir(
                "GET",
                f"/dispositivos/{dispositivo}/grafica",
                params=v._tiempo()
            )

        grafica["_analizado"] = analizar

        st.session_state.grafica = grafica

        st.session_state.seleccion = (
            str(st.session_state.dispositivo),
            st.session_state.get("inicio") or "Inicio del archivo",
            st.session_state.get("fin") or "Fin del archivo"
        )

        st.session_state.revision_analisis = (
            st.session_state.get("revision_analisis", 0) + 1
        )

        if resultado is not None:
            st.session_state.resultado = resultado
        else:
            st.session_state.pop("resultado", None)

    except Exception as e:
        st.error(str(e))


# --------------------------------------------------
# Panel principal
# --------------------------------------------------

if "grafica" in st.session_state:
    g = st.session_state.grafica

    st.caption(
        "Análisis mostrado: "
        + " · ".join(st.session_state.seleccion)
    )

    if (
        str(st.session_state.dispositivo)
        != st.session_state.seleccion[0]
    ):
        st.warning(
            "Has cambiado el dispositivo seleccionado. "
            "Pulsa Analizar para actualizar los resultados."
        )

    if not g.get("_analizado", False):
        st.info(
            "Visualización sin nuevo análisis. "
            "Los resultados predictivos pueden corresponder "
            "a análisis anteriores."
        )

    avisos, eventos = _emparejar(g)

    if not eventos.empty:
        eventos = eventos.sort_values(
            "inicio"
        ).reset_index(drop=True)

    pronosticos = [
        p for p in g.get("predichas", [])
        if p["tipo"] == "estado_ocupacion"
    ]

    episodios = _episodios(g)

    saltos = sum(
        e["tipo"] == "salto_voltaje"
        for e in g.get("detectadas", [])
    )

    bloqueos = sum(
        e["tipo"] == "bloqueo_prolongado"
        for e in g.get("detectadas", [])
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Saltos detectados", saltos)
    c2.metric("Bloqueos detectados", bloqueos)
    c3.metric("Avisos predictivos", len(avisos))
    c4.metric("Pronósticos de estado", len(pronosticos))

    if any(
        p.get("modo") == "multicircuito_simulado"
        for p in pronosticos
    ):
        st.caption(
            "Modelo de ocupación con circuito anterior simulado."
        )

    # La primera opción siempre es el dataset completo.
    opciones = [None]

    opciones.extend(
        ("paso", i) for i in range(len(episodios))
    )

    opciones.extend(
        ("incidencia", i) for i in eventos.index
    )

    def nombre_enfoque(opcion):
        if opcion is None:
            return "Todo el intervalo analizado"

        clase, i = opcion

        if clase == "paso":
            inicio, fin = episodios[i]

            return (
                f"Paso de tren {i+1} · "
                f"{inicio:%d/%m %H:%M:%S} "
                f"— {fin:%H:%M:%S}"
            )

        e = eventos.loc[i]

        return (
            f"Incidencia {i+1} · "
            f"{TIPOS.get(e.tipo, e.tipo)} · "
            f"{e.inicio:%d/%m %H:%M:%S}"
        )

    enfoque = st.selectbox(
        "Ampliar zona de interés (opcional)",
        opciones,
        format_func=nombre_enfoque,
        key=(
            "enfoque_"
            + str(st.session_state.revision_analisis)
        )
    )

    vista = {
        "secciones": visibles,
        "objetivo": objetivo,
        "resolucion": resolucion,
        "canal": canal,
        "receptor": receptor,
        "revision": st.session_state.revision_analisis
    }

    evento_seleccionado = None

    if enfoque is not None:
        clase, i = enfoque

        if clase == "paso":
            inicio, fin = episodios[i]

        else:
            evento_seleccionado = eventos.loc[i]

            inicio = evento_seleccionado.inicio
            fin = evento_seleccionado.confirmacion

            vista["inicio_incidencia"] = inicio.isoformat()

            if fin != inicio:
                vista["confirmacion_incidencia"] = fin.isoformat()

        margen = pd.Timedelta(minutes=2)

        vista["rango"] = [
            (inicio - margen).isoformat(),
            (fin + margen).isoformat()
        ]

    if visibles:
        v.dibujarLineas({
            **g,
            "_vista": vista
        })

    else:
        st.info("Selecciona alguna gráfica en la barra lateral.")

    st.caption(
        "Azul: estado observado. "
        "Naranja: pronóstico de ocupación a +60 s. "
        "La selección y el zoom son únicamente visuales: "
        "no modifican los datos ni recalculan las métricas."
    )

    # --------------------------------------------------
    # Detalle opcional de una incidencia elegida
    # --------------------------------------------------

    if evento_seleccionado is not None:
        e = evento_seleccionado

        st.subheader("Incidencia seleccionada")

        c1, c2, c3 = st.columns(3)
        c1.metric(
            "Tipo",
            TIPOS.get(e.tipo, e.tipo)
        )
        c2.metric("Resultado", e.resultado)

        c3.metric(
            "Anticipación",
            f"{e.anticipacion_s:.1f} s"
            if pd.notna(e.anticipacion_s)
            else "Sin anticipo"
        )

        st.write(
            f"Inicio: {e.inicio} · "
            f"Confirmación: {e.confirmacion}"
        )

        if not avisos.empty:
            asociados = avisos.loc[
                avisos.ids_incidencias.fillna("").map(
                    lambda ids: str(e.id_incidencia)
                    in ids.split("; ")
                )
            ]

            if not asociados.empty:
                st.dataframe(
                    asociados[
                        ["emision", "hasta", "anticipacion_s",
                         "puntuacion", "resultado"]
                    ],
                    use_container_width=True
                )
            else:
                st.info(
                    "No existe ningún aviso asociado "
                    "a esta incidencia."
                )


    # --------------------------------------------------
    # Evaluación global de incidencias
    # --------------------------------------------------

    st.divider()
    st.subheader("Resultados de incidencias del intervalo completo")

    resumen = []

    for tipo, nombre in TIPOS.items():
        aa = (
            avisos.loc[avisos.tipo.eq(tipo)]
            if not avisos.empty else avisos
        )

        ee = (
            eventos.loc[eventos.tipo.eq(tipo)]
            if not eventos.empty else eventos
        )

        anticipadas = (
            int(ee.resultado.eq("Anticipada").sum())
            if len(ee) else 0
        )

        no_anticipadas = (
            int(ee.resultado.eq("No anticipada").sum())
            if len(ee) else 0
        )

        correctos = (
            int(aa.resultado.eq("Acertado").sum())
            if len(aa) else 0
        )

        falsos = (
            int(aa.resultado.eq("Falsa alarma").sum())
            if len(aa) else 0
        )

        resumen.append({
            "Tipo": nombre,
            "Detectadas": len(ee),
            "Anticipadas": anticipadas,
            "No anticipadas": no_anticipadas,
            "Eventos no evaluables": (
                len(ee) - anticipadas - no_anticipadas
            ),
            "Avisos correctos": correctos,
            "Falsas alarmas": falsos,
            "Avisos no evaluables": (
                len(aa) - correctos - falsos
            )
        })

    st.dataframe(
        pd.DataFrame(resumen),
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "Un aviso es correcto si una incidencia del mismo "
        "dispositivo y tipo comienza durante los 60 segundos "
        "posteriores a su emisión. Varios avisos pueden "
        "corresponder a una misma incidencia."
    )

    st.markdown("**Registro completo de incidencias**")

    st.dataframe(
        eventos,
        use_container_width=True,
        height=320,
        hide_index=True
    )

    st.download_button(
        "Descargar incidencias",
        eventos.to_csv(index=False),
        "incidencias_evaluadas.csv",
        "text/csv"
    )

    st.markdown("**Registro completo de avisos predictivos**")

    st.dataframe(
        avisos,
        use_container_width=True,
        height=280,
        hide_index=True
    )

    st.download_button(
        "Descargar avisos",
        avisos.to_csv(index=False),
        "avisos_evaluados.csv",
        "text/csv"
    )

    # --------------------------------------------------
    # Evaluación global de la ocupación
    # --------------------------------------------------

    st.divider()
    st.subheader("Evaluación de la predicción de ocupación")

    estados = _evaluar_estado(g)

    if not estados.empty:
        evaluados = estados.loc[
            estados.resultado.ne("No evaluable")
        ]

        real = evaluados.estadoReal.eq(0)
        predicho = evaluados.estadoPredicho.eq(0)

        tp = int((real & predicho).sum())
        fp = int((~real & predicho).sum())
        fn = int((real & ~predicho).sum())

        aciertos = int(
            evaluados.resultado.eq("Acertado").sum()
        )

        f1 = (
            2 * tp / (2 * tp + fp + fn)
            if 2 * tp + fp + fn else None
        )

        c1, c2, c3, c4 = st.columns(4)

        c1.metric(
            "Aciertos",
            f"{aciertos}/{len(evaluados)}"
        )

        c2.metric(
            "F1 de ocupación",
            f"{f1:.1%}" if f1 is not None else "N/D"
        )

        c3.metric(
            "Ocupadas no previstas",
            fn
        )

        c4.metric(
            "Sin evaluar",
            len(estados) - len(evaluados)
        )

        st.caption(
            "Las métricas comparan la predicción con el estado "
            "observado en el instante objetivo, no con el estado "
            "en el instante de emisión."
        )

        st.dataframe(
            estados,
            use_container_width=True,
            height=300,
            hide_index=True
        )

        st.download_button(
            "Descargar evaluación del estado",
            estados.to_csv(index=False),
            "estado_evaluado.csv",
            "text/csv"
        )

    else:
        st.info(
            "No hay predicciones de ocupación evaluables "
            "en el intervalo analizado."
        )


# --------------------------------------------------
# Publicaciones
# --------------------------------------------------

if "publicaciones" in st.session_state:
    st.divider()

    st.subheader(
        "Publicaciones del gestor "
        + st.session_state.get("gestor_consulta", "")
    )

    st.caption(
        "Incidencias detectadas durante la sesión del servidor, "
        "filtradas por los tipos de incidencia suscritos."
    )

    st.dataframe(
        st.session_state.publicaciones,
        use_container_width=True
    )
