"""Cliente web V2: panel temporal de estados, voltajes y avisos.

Las predicciones de salto son indicadores de evento, no regresiones en voltios.
El eje temporal compartido nunca recorta las trazas ni modifica los resultados.
"""
import os
from urllib.parse import quote

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import requests
import streamlit as st

from ._vista_estado import _figura_estado, _figura_voltajes
from ._visualizacion import _emparejar, _iso
from ._voltaje_vista import _trazas_voltaje_previsto, _evaluar_voltajes

_COLORES_AVISO = {
    'Acertado': '#15803d',
    'Falsa alarma': '#ea580c',
    'No evaluable': '#64748b',
}
_NIVELES = {'salto_voltaje': 0, 'bloqueo_prolongado': 1}
_CONFIG_PANEL = {
    'displaylogo': False,
    'scrollZoom': False,
    'responsive': True,
    'doubleClick': 'reset',
    'modeBarButtonsToRemove': ['autoScale2d'],
}


def _trazas_incidencias(avisos, eventos):
    trazas = []
    if not eventos.empty:
        trazas.append(go.Scatter(
            x=_iso(eventos.inicio), y=eventos.tipo.map(_NIVELES),
            name='Incidencia detectada', mode='markers',
            marker=dict(color='#dc2626', symbol='x', size=10),
            customdata=eventos[['id_incidencia', 'tipo', 'confirmacion',
                                'resultado', 'avisos']].astype(str).to_numpy(),
            hovertemplate=('Inicio: %{x}<br>ID: %{customdata[0]}'
                           '<br>Tipo: %{customdata[1]}'
                           '<br>Confirmación: %{customdata[2]}'
                           '<br>Resultado: %{customdata[3]}'
                           '<br>Avisos asociados: %{customdata[4]}<extra></extra>')))
        bloqueos = eventos.loc[eventos.tipo.eq('bloqueo_prolongado')]
        if not bloqueos.empty:
            trazas.append(go.Scatter(
                x=_iso(bloqueos.confirmacion), y=[1]*len(bloqueos),
                name='Confirmación de bloqueo', mode='markers',
                marker=dict(color='#9333ea', symbol='diamond-open', size=9),
                customdata=bloqueos[['id_incidencia', 'inicio']].astype(str).to_numpy(),
                hovertemplate=('Confirmación: %{x}<br>ID: %{customdata[0]}'
                               '<br>Inicio: %{customdata[1]}<extra></extra>')))
    if not avisos.empty:
        for resultado, color in _COLORES_AVISO.items():
            sub = avisos.loc[avisos.resultado.eq(resultado)]
            if sub.empty:
                continue
            trazas.append(go.Scatter(
                x=_iso(sub.emision), y=sub.tipo.map(_NIVELES)+2,
                name='Aviso: '+resultado, mode='markers',
                marker=dict(color=color, symbol='circle-open', size=8, line=dict(width=2)),
                customdata=sub[['tipo', 'hasta', 'anticipacion_s',
                               'ids_incidencias', 'puntuacion']].astype(str).to_numpy(),
                hovertemplate=('Emisión: %{x}<br>Tipo: %{customdata[0]}'
                               '<br>Válido hasta: %{customdata[1]}'
                               '<br>Anticipación: %{customdata[2]} s'
                               '<br>Incidencias: %{customdata[3]}'
                               '<br>Puntuación: %{customdata[4]}<extra></extra>')))
    return trazas


def _trazas_saltos(datos, avisos):
    """Saltos medidos (V) y avisos de salto (eje auxiliar, sin unidad V)."""
    vista = datos.get('_vista', {})
    canal = vista.get('canal', 'Ambos')
    receptor = vista.get('receptor', 'Ambos')
    saltos = [e for e in datos.get('detectadas', [])
              if e['tipo'] == 'salto_voltaje' and e.get('actual') is not None
              and canal in ('Ambos', e.get('canal'))
              and receptor in ('Ambos', e.get('receptor'))]
    medidos = []
    if saltos:
        medidos.append(go.Scatter(
            x=[e['momento'] for e in saltos],
            y=[e['actual'] for e in saltos],
            name='Salto de voltaje detectado', mode='markers',
            marker=dict(color='#dc2626', symbol='x', size=9),
            customdata=[[e.get('canal'), e.get('receptor'), e.get('anterior'),
                         e.get('diferencia'), e.get('id')] for e in saltos],
            hovertemplate=('Salto detectado: %{x}<br>Valor medido: %{y:.3f} V'
                           '<br>Canal: %{customdata[0]}<br>Receptor: %{customdata[1]}'
                           '<br>Anterior: %{customdata[2]:.3f} V'
                           '<br>Diferencia: %{customdata[3]:.3f} V'
                           '<br>ID: %{customdata[4]}<extra></extra>')))
    pronosticos = []
    if not avisos.empty:
        for resultado, color in _COLORES_AVISO.items():
            sub = avisos.loc[avisos.tipo.eq('salto_voltaje') & avisos.resultado.eq(resultado)]
            if sub.empty:
                continue
            # Cada marcador representa una emisión de aviso para el circuito,
            # no un valor de voltaje ni una predicción por receptor/canal.
            pronosticos.append(go.Scatter(
                x=_iso(sub.emision), y=[1]*len(sub),
                name='Pred. salto: '+resultado, mode='markers',
                marker=dict(color=color, symbol='triangle-down', size=9),
                customdata=sub[['hasta', 'puntuacion', 'ids_incidencias',
                               'anticipacion_s']].astype(str).to_numpy(),
                hovertemplate=('Aviso de salto emitido: %{x}'
                               '<br>Horizonte hasta: %{customdata[0]}'
                               '<br>Puntuación ML: %{customdata[1]}'
                               '<br>Incidencias asociadas: %{customdata[2]}'
                               '<br>Anticipación: %{customdata[3]} s'
                               '<br>Indicador de aviso, no tensión predicha<extra></extra>')))
    return medidos, pronosticos


def _rango_voltaje(trazas):
    """Límites fijos a partir de las magnitudes medidas, ignorando los huecos."""
    limites = []
    for traza in trazas:
        if traza.y is None:
            continue
        y = np.asarray(traza.y, dtype=float)
        y = y[np.isfinite(y)]
        if y.size:
            limites.extend([float(y.min()), float(y.max())])
    if not limites:
        return [0, 1]
    inferior, superior = min(limites), max(limites)
    margen = max((superior-inferior)*0.08, abs(superior)*0.02, 0.02)
    minimo = inferior-margen
    if inferior >= 0:
        minimo = max(0, minimo)
    return [minimo, superior+margen]


def _limites_panel(datos, figura):
    cobertura = datos.get('cobertura', {})
    inicio = cobertura.get('inicioSeleccion') or cobertura.get('inicioDatos')
    fin = cobertura.get('finSeleccion') or cobertura.get('finDatos')
    if inicio and fin and not cobertura.get('exacto'):
        inicio, fin = pd.to_datetime([inicio, fin], format='ISO8601', utc=True)
        if datos.get('_vista', {}).get('objetivo'):
            fin += pd.Timedelta(seconds=60)
    else:
        fechas = []
        for traza in figura.data:
            if traza.x is not None and len(traza.x):
                valores = pd.to_datetime(list(traza.x), errors='coerce', format='ISO8601', utc=True).dropna()
                if len(valores):
                    fechas.extend([valores.min(), valores.max()])
        if not fechas:
            return None
        inicio, fin = min(fechas), max(fechas)
    if inicio >= fin:
        inicio, fin = min(inicio, fin)-pd.Timedelta(seconds=30), max(inicio, fin)+pd.Timedelta(seconds=30)
    return [inicio.isoformat(), fin.isoformat()]


def _figura_panel(datos):
    vista = datos.get('_vista', {})
    secciones = vista.get('secciones', ['estado', 'voltajes', 'incidencias'])
    orden = [s for s in ('estado', 'voltajes', 'incidencias') if s in secciones]
    if not orden:
        return go.Figure()
    titulos = {
        'estado': 'Estado observado y anticipado a +60 segundos',
        'voltajes': 'Voltajes medidos y previstos a +60 s · saltos y avisos',
        'incidencias': 'Incidencias y avisos predictivos',
    }
    alturas = {'estado': 290, 'voltajes': 310, 'incidencias': 205}
    filas = len(orden)
    fig = make_subplots(
        rows=filas, cols=1, shared_xaxes=True,
        specs=[[{'secondary_y': s == 'voltajes'}] for s in orden],
        row_heights=[alturas[s] for s in orden],
        subplot_titles=[titulos[s] for s in orden],
        vertical_spacing=0.11 if filas > 1 else 0,
    )
    # El foco sólo afecta al rango del eje, no a las series ni a la evaluación.
    vista_completa = dict(vista)
    vista_completa.pop('rango', None)
    d = {**datos, '_vista': vista_completa}
    avisos, eventos = _emparejar(datos)
    for fila, seccion in enumerate(orden, 1):
        if seccion == 'estado':
            for traza in _figura_estado(d, vista.get('objetivo', False)).data:
                fig.add_trace(traza, row=fila, col=1)
            fig.update_yaxes(tickvals=[0, 1], ticktext=['0 · Ocupada', '1 · Libre'],
                             range=[-.18, 1.18], autorange=False, fixedrange=True,
                             row=fila, col=1)
        elif seccion == 'voltajes':
            # SVG en lugar de WebGL para evitar posibles artefactos de redibujado
            # al combinar ejes enlazados, zoom y rangeslider. No se suprimen muestras.
            voltajes = []
            for traza in _figura_voltajes(d).data:
                propiedades = traza.to_plotly_json()
                propiedades.pop('type', None)
                voltajes.append(go.Scatter(**propiedades))
            regresion = _trazas_voltaje_previsto(d)
            medidos, previstos = _trazas_saltos(d, avisos)
            for traza in voltajes + regresion + medidos:
                fig.add_trace(traza, row=fila, col=1, secondary_y=False)
            for traza in previstos:
                fig.add_trace(traza, row=fila, col=1, secondary_y=True)
            # El zoom modifica el tiempo, nunca la escala de voltaje. Se fija
            # con extremos finitos reales, sin confundir el indicador de aviso con V.
            fig.update_yaxes(title_text='Voltaje (V)', range=_rango_voltaje(voltajes+regresion+medidos),
                             fixedrange=True, autorange=False, zeroline=False,
                             row=fila, col=1, secondary_y=False)
            fig.update_yaxes(range=[0, 1.12], autorange=False, fixedrange=True,
                             tickvals=[1], ticktext=['Avisos'] if previstos else [''],
                             showgrid=False, zeroline=False, showticklabels=bool(previstos),
                             row=fila, col=1, secondary_y=True)
        else:
            for traza in _trazas_incidencias(avisos, eventos):
                fig.add_trace(traza, row=fila, col=1)
            fig.update_yaxes(tickvals=[0, 1, 2, 3],
                             ticktext=['Saltos', 'Bloqueos', 'Avisos salto', 'Avisos bloqueo'],
                             range=[-.5, 3.5], fixedrange=True, autorange=False, row=fila, col=1)
    # Etiquetas temporales en todas las gráficas, no sólo en la inferior.
    # Mantener dtick automático: Plotly recalcula marcas al ampliar.
    # Más marcas principales en todos los ejes compartidos y subdivisiones
    # suaves en voltajes, sin cambiar la frecuencia real de las mediciones.
    fig.update_xaxes(type='date', tickmode='auto', nticks=16,
                     showticklabels=True, ticks='outside',
                     ticklabeloverflow='hide past div', title_text='Tiempo UTC',
                     tickformatstops=[
                         dict(dtickrange=[None, 1000], value='%H:%M:%S.%L'),
                         dict(dtickrange=[1000, 60000], value='%H:%M:%S'),
                         dict(dtickrange=[60000, 3600000], value='%H:%M'),
                         dict(dtickrange=[3600000, 86400000], value='%d/%m %H:%M'),
                         dict(dtickrange=[86400000, None], value='%d/%m/%Y')],
                     showgrid=True, title_standoff=6)
    if 'voltajes' in orden:
        fig.update_xaxes(minor=dict(showgrid=True,
                                    gridcolor='rgba(128,128,128,0.12)',
                                    ticks='inside', ticklen=3),
                         row=orden.index('voltajes')+1, col=1)
    completo = _limites_panel(datos, fig)
    if completo:
        visible = vista.get('rango') or completo
        a = max(pd.Timestamp(visible[0]), pd.Timestamp(completo[0]))
        b = min(pd.Timestamp(visible[1]), pd.Timestamp(completo[1]))
        visible = [a.isoformat(), b.isoformat()] if a < b else completo
        fig.update_xaxes(range=visible, autorange=False)
    slider = dict(visible=True, thickness=.065)
    if completo:
        slider['range'] = completo
        slider['autorange'] = False
    fig.update_xaxes(rangeslider=slider, row=filas, col=1)
    for marca, color in [(vista.get('inicio_incidencia'), '#dc2626'),
                         (vista.get('confirmacion_incidencia'), '#9333ea')]:
        if marca:
            fig.add_shape(type='line', xref='x', yref='paper', x0=marca, x1=marca,
                          y0=0, y1=1, line=dict(color=color, width=1.5, dash='dot'))
    fig.update_layout(
        height=sum(alturas[s] for s in orden)+250,
        hovermode='closest', dragmode='zoom',
        legend=dict(orientation='h', x=0, y=1.12, yanchor='bottom'),
        margin=dict(l=115, r=75, t=135, b=85),
        uirevision=str((vista.get('revision'), vista.get('rango'), vista.get('objetivo', False),
                        tuple(orden), vista.get('resolucion'), vista.get('canal'), vista.get('receptor'))),
    )
    # Un reset explícito restaura todo el rango X y mantiene intactos los ejes Y.
    if completo:
        cambios = {}
        for n in range(1, filas+1):
            eje = 'xaxis' if n == 1 else f'xaxis{n}'
            cambios[eje+'.range'] = completo
            cambios[eje+'.autorange'] = False
        fig.update_layout(updatemenus=[dict(type='buttons', direction='right',
            x=1, xanchor='right', y=1.205, yanchor='bottom', showactive=False,
            buttons=[dict(label='Ver test completo', method='relayout', args=[cambios])])])
    return fig


class VistaWeb:
    def __init__(self):
        self._url = os.environ.get('TTC_API_URL', 'http://127.0.0.1:8000').rstrip('/')

    def _pedir(self, metodo, ruta, **kwargs):
        r = requests.request(metodo, self._url+ruta, timeout=300, **kwargs)
        if not r.ok:
            raise RuntimeError(f'HTTP {r.status_code}: {r.text}')
        return r.json()

    def importarCSV(self):
        fichero = st.session_state.get('csv')
        if fichero is None:
            raise ValueError('Selecciona un CSV')
        return self._pedir('POST', '/mediciones',
            files={'csv': (fichero.name, fichero.getvalue(), 'text/csv')},
            data={'contexto': st.session_state.get('contexto', 'null') or 'null'})

    def solicitarAnalisis(self):
        idDispositivo = quote(str(st.session_state['dispositivo']), safe='')
        return self._pedir('POST', f'/dispositivos/{idDispositivo}/analisis', params=self._tiempo())

    def _tiempo(self):
        return {k: st.session_state[k] for k in ('inicio', 'fin') if st.session_state.get(k)}

    def suscribirse(self, tipo):
        gestor = quote(st.session_state.get('gestor', '').strip(), safe='')
        if not gestor:
            raise ValueError('Introduce un identificador de gestor')
        return self._pedir('PUT', f'/gestores/{gestor}/suscripciones/{quote(tipo, safe="")}')

    def dibujarLineas(self, datos):
        vista = dict(datos.get('_vista', {}))
        hay_voltajes = 'voltajes' in vista.get('secciones', ['estado','voltajes','incidencias'])
        if hay_voltajes and datos.get('pronosticosVoltaje') and vista.get('canal','Ambos')=='Ambos':
            global_ = st.checkbox('Unificar predicción de voltaje en una sola media',
                                  value=vista.get('media_voltaje')=='global',
                                  key='ttc_media_global_voltaje')
            vista['media_voltaje'] = 'global' if global_ else 'canal'
        datos = {**datos, '_vista': vista}
        fig = _figura_panel(datos)
        st.caption('Amplía o desplázate con la barra inferior. Doble clic: rango inicial. '
                   'Ver test completo: restaura todos los ejes de tiempo.')
        if 'voltajes' in datos.get('_vista', {}).get('secciones', ['estado', 'voltajes', 'incidencias']):
            st.caption('Voltaje: líneas continuas = mediciones; discontinuas = voltaje previsto a +60 s. '
                       'Por defecto, una media por canal; puedes unificarlas en una media global. '
                       'Se promedian las señales seleccionadas en cada instante, solo si están todas disponibles. '
                       '× rojas = saltos medidos; triángulos = avisos de salto (no magnitudes en voltios).')
            st.caption('Al ampliar aparecen marcas de tiempo más pequeñas, incluyendo segundos. '
                       'Para ver todas las mediciones individuales, selecciona resolución Individual.')
            if datos.get('pronosticosVoltaje'):
                if datos.get('_vista', {}).get('objetivo'):
                    st.caption('Eje temporal del pronóstico: fecha objetivo (emisión +60 s). Comparación directa con la medición futura.')
                else:
                    st.caption('Eje temporal del pronóstico: instante de emisión. La curva muestra qué voltaje se estima para dentro de 60 s; no es una medición desplazada.')
            elif datos.get('_analizado'):
                st.info('No hay pronósticos numéricos de voltaje para esta selección. Comprueba el modelo regresores_voltaje.joblib y vuelve a analizar.')
        st.plotly_chart(fig, use_container_width=True, config=_CONFIG_PANEL)
        if datos.get('pronosticosVoltaje') and 'voltajes' in datos.get('_vista', {}).get('secciones', ['estado','voltajes','incidencias']):
            st.subheader('Evaluación numérica del voltaje por señal')
            st.caption('Error en voltios sobre la última lectura posterior a la emisión y hasta la fecha objetivo, '
                       'con antigüedad máxima de 30 s. Las métricas abarcan el intervalo analizado, no el zoom.')
            st.dataframe(_evaluar_voltajes(datos), use_container_width=True, hide_index=True)
        return fig
