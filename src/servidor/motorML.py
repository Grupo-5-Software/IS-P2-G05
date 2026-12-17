from pathlib import Path
import os
import joblib
import pandas as pd
from ._series import _eventos, _caracteristicas, _salto, _id, TIPOS, HORIZONTE, OBJETIVOS, MAX_EDAD_ESTADO, _puntuacion
from .dispositivo import _limites

class MotorML:
    def __init__(self):
        self.modeloEntrenado = None

    def detectar(self, serie, tiempo):
        inicio, fin, exacto = _limites(tiempo)
        # No se extrapola más allá del archivo sin un reloj explícito del llamante.
        hasta = inicio if exacto else (fin-pd.Timedelta(nanoseconds=1) if fin is not None else None)
        if hasta is not None and not serie.empty: hasta = min(hasta, serie.time.max())
        eventos = _eventos(serie, hasta)
        return [e for e in eventos if (inicio is None or e['momento']>=inicio)
                and (not exacto or e['momento']==inicio) and (fin is None or e['momento']<fin)]

    def predecir(self, serie, tiempo):
        if serie.empty:
            return []
        if self.modeloEntrenado is None:
            carpeta = Path(__file__).resolve().parents[2]/'models'
            preferido = carpeta/'modelos_ajuste.joblib'
            ruta = Path(os.environ.get('TTC_MODELO', preferido if preferido.is_file() else carpeta/'random_forests.joblib'))
            if not ruta.is_file():
                raise RuntimeError('No hay modelo entrenado. Ejecuta python -m scripts.entrenar_modelos')
            # Solo cargar artefactos locales de confianza.
            self.modeloEntrenado = joblib.load(ruta)
            # Artefacto independiente; no sobrescribe los clasificadores existentes.
            ruta_v = Path(os.environ.get('TTC_MODELO_VOLTAJE', carpeta/'regresores_voltaje.joblib'))
            if ruta_v.is_file():
                self.modeloEntrenado['regresores_voltaje'] = joblib.load(ruta_v)
        inicio, fin, exacto = _limites(tiempo)
        hasta = inicio if exacto else (fin-pd.Timedelta(nanoseconds=1) if fin is not None else None)
        if hasta is not None:
            if exacto and hasta > serie.time.max(): return []
            hasta = min(hasta, serie.time.max())
        anterior_simulado = serie.attrs.get('anterior_simulado')
        serie = serie.copy(deep=False); serie.attrs = {}
        x = _caracteristicas(serie, hasta)
        if x.empty: return []
        if exacto:
            # Última rejilla causal disponible al instante solicitado.
            x = x.tail(1)
        else:
            if inicio is not None: x = x.loc[x.index>=inicio]
            if fin is not None: x = x.loc[x.index<fin]
        if x.empty: return []
        b = self.modeloEntrenado
        x_completo = x
        x = x.reindex(columns=b['columnas'])
        objetivos = tuple(t for t in OBJETIVOS if t in b['modelos'])
        dispositivo = str(serie.ttc_id.iloc[0]); predichas=[]
        for tipo in objetivos:
            p = _puntuacion(b,tipo,x)
            umbral = b['umbrales'][tipo]
            modo = 'un_circuito'
            if tipo=='estado_ocupacion' and anterior_simulado is not None:
                from ._multicircuito import _puntuar_multicircuito
                ruta_sim = Path(__file__).resolve().parents[2]/'models'/'estado_multicircuito_sim.joblib'
                if not ruta_sim.is_file():
                    raise RuntimeError('Falta el modelo multicircuito simulado; ejecuta scripts.escenario_multicircuito')
                else:
                    sim = joblib.load(ruta_sim)
                    p = _puntuar_multicircuito(sim,x,anterior_simulado)
                    umbral = sim['umbral']; modo = 'multicircuito_simulado' 
            for i,(t,prob) in enumerate(zip(x.index,p)):
                if tipo=='estado_ocupacion':
                    # No se emite un estado anticipado si el último status es demasiado antiguo.
                    if pd.isna(prob) or pd.isna(x.edad_estado.iloc[i]) or x.edad_estado.iloc[i]>MAX_EDAD_ESTADO: continue
                elif prob < umbral: continue
                registro=dict(id=_id(dispositivo,tipo,t,'pred'),idDispositivo=dispositivo,
                    tipo=tipo,emitidaEn=t,hasta=t+pd.Timedelta(seconds=HORIZONTE),
                    horizonteSegundos=HORIZONTE,probabilidad=float(prob),umbral=float(umbral))
                if tipo=='estado_ocupacion':
                    registro.update(modo=modo, estadoPredicho=0 if prob>=umbral else 1,
                        objetivoEn=registro['hasta'],estadoObservado=int(x.estado_ultimo.iloc[i]),
                        probabilidadOcupacion=float(prob))
                predichas.append(registro)
        if 'regresores_voltaje' in b:
            from ._voltaje import _registros_voltaje
            predichas.extend(_registros_voltaje(b['regresores_voltaje'], x_completo, dispositivo, anterior_simulado))
        return sorted(predichas,key=lambda p:(p['emitidaEn'],p['tipo']))

    def esBloqueo(self, duracion):
        return duracion > 120

    def esSalto(self, anterior, actual):
        return _salto(anterior, actual)
