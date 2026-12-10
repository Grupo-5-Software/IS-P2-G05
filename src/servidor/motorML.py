from pathlib import Path
import os
import joblib
import pandas as pd
from ._series import _eventos, _caracteristicas, _salto, _id, TIPOS, HORIZONTE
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
            ruta = Path(os.environ.get('TTC_MODELO', Path(__file__).resolve().parents[2]/'models'/'random_forests.joblib'))
            if not ruta.is_file():
                raise RuntimeError('No hay modelo entrenado. Ejecuta python -m scripts.entrenar_modelos')
            # Solo cargar artefactos locales de confianza.
            self.modeloEntrenado = joblib.load(ruta)
        inicio, fin, exacto = _limites(tiempo)
        hasta = inicio if exacto else (fin-pd.Timedelta(nanoseconds=1) if fin is not None else None)
        if hasta is not None:
            if exacto and hasta > serie.time.max(): return []
            hasta = min(hasta, serie.time.max())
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
        x = x.reindex(columns=b['columnas'])
        dispositivo = str(serie.ttc_id.iloc[0]); predichas=[]
        for tipo in TIPOS:
            p = b['modelos'][tipo].predict_proba(x)[:,1]
            umbral = b['umbrales'][tipo]
            for t, prob in zip(x.index,p):
                if prob >= umbral:
                    predichas.append(dict(id=_id(dispositivo,tipo,t,'pred'),idDispositivo=dispositivo,
                        tipo=tipo,emitidaEn=t,hasta=t+pd.Timedelta(seconds=HORIZONTE),
                        horizonteSegundos=HORIZONTE,probabilidad=float(prob),umbral=float(umbral)))
        return sorted(predichas,key=lambda p:(p['emitidaEn'],p['tipo']))

    def esBloqueo(self, duracion):
        return duracion > 120

    def esSalto(self, anterior, actual):
        return _salto(anterior, actual)
