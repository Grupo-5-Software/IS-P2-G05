"""Adaptador HTTP: sin nuevas clases de dominio. Un proceso, memoria local."""
import io
import json
from threading import RLock
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Body
from .aPIREST import APIREST
from ._serializar import _json

app = FastAPI(title='Incidencias ferroviarias G05',version='1.0')
_api = APIREST()
_lock = RLock()

def _ejecutar(fn,*args):
    try:
        with _lock: return _json(fn(*args))
    except KeyError as e: raise HTTPException(404,str(e)) from e
    except (ValueError,TypeError) as e: raise HTTPException(422,str(e)) from e
    except RuntimeError as e: raise HTTPException(503,str(e)) from e

def _tiempo(inicio,fin):
    if inicio is None and fin is None: return None
    if inicio is None: raise HTTPException(422,'Falta inicio')
    return inicio if fin is None else [inicio,fin]

@app.get('/dispositivos')
def dispositivos():
    with _lock:
        return list(_api._mediciones.dispositivos)

@app.post('/mediciones',status_code=201)
def importar(csv: UploadFile = File(...), contexto: str = Form('null')):
    try: c=json.loads(contexto)
    except json.JSONDecodeError as e: raise HTTPException(422,'Contexto JSON inválido') from e
    contenido=csv.file.read(100*1024*1024+1)
    if len(contenido)>100*1024*1024: raise HTTPException(413,'CSV superior a 100 MiB')
    return {'dispositivos':_ejecutar(_api.importar,io.BytesIO(contenido),c)}

@app.post('/dispositivos/{idDispositivo}/analisis')
def analizar(idDispositivo:str, inicio:str|None=None, fin:str|None=None):
    return _ejecutar(_api.analizar,idDispositivo,_tiempo(inicio,fin))

@app.get('/dispositivos/{idDispositivo}/grafica')
def grafica(idDispositivo:str,inicio:str|None=None,fin:str|None=None):
    return _ejecutar(_api.consultarGráfica,idDispositivo,_tiempo(inicio,fin))

@app.put('/gestores/{idGestor}/suscripciones/{tipo}')
def suscribir(idGestor:str,tipo:str):
    return {'tipos':_ejecutar(_api.suscribir,idGestor,tipo)}

@app.get('/gestores/{idGestor}/publicaciones')
def publicaciones(idGestor:str):
    return _ejecutar(_api.consultarPublicaciones,idGestor)
