"""Comprobaciones de los contratos de datos y del objetivo predictivo V1."""
import hashlib
import json
from pathlib import Path
import pandas as pd
import pytest
from src.servidor._series import _etiquetas

BASE=pd.Timestamp('2025-01-01T00:00:00Z')
ROOT=Path.cwd()

def test_etiqueta_no_usa_incidente_actual_como_futuro():
    g=pd.date_range(BASE,periods=15,freq='10s')
    eventos=[{'tipo':'salto_voltaje','inicio':BASE+pd.Timedelta(seconds=60)}]
    y=_etiquetas(g,eventos,g[-1])
    assert bool(y.loc[BASE,'salto_voltaje'])
    assert not bool(y.loc[BASE+pd.Timedelta(seconds=60),'salto_voltaje'])
    assert y.index.max()<=g[-1]-pd.Timedelta(seconds=60)

def test_particion_temporal_y_original_intacto():
    meta=json.loads((ROOT/'data/synthetic/metadatos.json').read_text())
    assert hashlib.sha256((ROOT/'data/raw/TTC_4.csv').read_bytes()).hexdigest()==meta['csv_sha256']
    tr=pd.read_csv(ROOT/'data/processed/train_original.csv',usecols=['time']); te=pd.read_csv(ROOT/'data/processed/test_original.csv',usecols=['time'])
    a=pd.to_datetime(tr.time,format='ISO8601',utc=True); b=pd.to_datetime(te.time,format='ISO8601',utc=True)
    assert a.max()<b.min()
    assert abs(a.nunique()/(a.nunique()+b.nunique())-.8)<1/(a.nunique()+b.nunique())
    assert a.nunique()+b.nunique()==meta['instantes_originales']

def test_semisintetico_particiones_independientes():
    meta=json.loads((ROOT/'data/synthetic/metadatos.json').read_text())
    assert meta['semillas']['test'] not in meta['semillas']['train']
    m=pd.read_csv(ROOT/'data/synthetic/incidencias_inyectadas.csv'); positivos=m[m.incidencia]
    assert positivos.groupby(['particion','tipo']).size().to_dict()=={('train','salto_voltaje'):60,('train','bloqueo_prolongado'):60,('test','salto_voltaje'):15,('test','bloqueo_prolongado'):15,('train','ocupacion'):48,('test','ocupacion'):12}
    corte=pd.Timestamp(meta['corte_utc']); ini=pd.to_datetime(m.inicio,format='ISO8601',utc=True); fin=pd.to_datetime(m.fin,format='ISO8601',utc=True)
    assert (fin[m.particion=='train']<corte).all()
    assert (ini[m.particion=='test']>=corte).all()
