"""Único rediseño documental: incorporar los miembros privados reales.
No se cambia el modelo original ni las operaciones públicas ni el diagrama de secuencia.
"""
import json,uuid,base64,copy
from pathlib import Path

def _id():return base64.b64encode(uuid.uuid4().bytes).decode()
def _ref(x):return {'$ref':x['_id']}
def main():
    p=Path('uml/UML_P2_G05_depurado.mdj');x=json.loads(p.read_text());m=x['ownedElements'][0];main=m['ownedElements'][0]
    clases={c['name']:c for pkg in m['ownedElements'] if pkg['_type']=='UMLPackage' for c in pkg.get('ownedElements',[]) if c['_type']=='UMLClass'}
    vistas={v['model']['$ref']:v for v in main['ownedViews'] if v['_type']=='UMLClassView'}
    cambios={'APIREST':{'_mediciones':'ServicioMediciones','_analisis':'ServicioAnalisis','_canal':'CanalIncidencias'},'ServicioAnalisis':{'_motor':'MotorML','_mediciones':'ServicioMediciones','_canal':'CanalIncidencias'},'VistaWeb':{'_url':'str'}}
    plantilla=next(s for s in vistas[clases['CanalIncidencias']['_id']]['subViews'] if s['_type']=='UMLAttributeCompartmentView')['subViews'][0]
    for nombre,attrs in cambios.items():
        c=clases[nombre];v=vistas[c['_id']];av=next(s for s in v['subViews'] if s['_type']=='UMLAttributeCompartmentView');ov=next(s for s in v['subViews'] if s['_type']=='UMLOperationCompartmentView')
        for i,(n,tipo) in enumerate(attrs.items()):
            at=dict(_type='UMLAttribute',_id=_id(),_parent=_ref(c),name=n,visibility='private',type=_ref(clases[tipo]) if tipo in clases else tipo)
            c.setdefault('attributes',[]).append(at)
            vista=copy.deepcopy(plantilla);vista.update(_id=_id(),_parent=_ref(av),model=_ref(at),left=av['left']+5,top=av['top']+5+15*i,width=av['width']-10,text=f'-{n}: {tipo}')
            av.setdefault('subViews',[]).append(vista)
        delta=(8+15*len(attrs))-av['height'];av['height']+=delta;ov['top']+=delta;v['height']+=delta
        for s in ov.get('subViews',[]):s['top']+=delta
        if nombre=='ServicioAnalisis':
            v['width']=220
            for s in v['subViews'][:3]:
                s['width']=221
                for item in s.get('subViews',[]):
                    if item.get('visible',True):item['width']=211
        if nombre=='VistaWeb':
            for i,(n,params) in enumerate([('_pedir',['metodo','ruta','kwargs']),('_tiempo',[])],start=len(ov['subViews'])):
                op=dict(_type='UMLOperation',_id=_id(),_parent=_ref(c),name=n,visibility='private')
                if params:op['parameters']=[dict(_type='UMLParameter',_id=_id(),_parent=_ref(op),name=a,type='',**({'documentation':'Argumentos de palabra clave variables (**kwargs)'} if a=='kwargs' else {})) for a in params]
                c['operations'].append(op);vista=copy.deepcopy(ov['subViews'][0]);vista.update(_id=_id(),_parent=_ref(ov),model=_ref(op),top=ov['top']+5+i*15,text=f'-{n}({", ".join(params)})');ov['subViews'].append(vista)
            ov['height']+=30;v['height']+=30
            # Ensanchar dentro del paquete, dejando separación respecto al servidor.
            v['left']=24;v['width']=202
            for s in v['subViews'][:3]:
                s['left']=24;s['width']=203
                for item in s.get('subViews',[]):
                    if item.get('visible',True):item['left']=29;item['width']=193
            pkg=next(z for z in main['ownedViews'] if z['_type']=='UMLPackageView' and z['model']['$ref']==c['_parent']['$ref'])
            pkg['width']=216
            for s in pkg['subViews']:
                if s['_type']=='UMLNameCompartmentView':
                    s['width']=217
                    for item in s.get('subViews',[]):
                        if item.get('visible',True):item['width']=207
    clases['MotorML']['documentation']='modeloEntrenado almacena los tres predictores (ocupación futura, salto y bloqueo). predecir devuelve también pronósticos de estado con instante de emisión, horizonte y objetivo. Los dos tipos de incidencia permanecen inalterados.'
    clases['Dispositivo']['documentation']='predicciones contiene avisos de incidencia y pronósticos de estado. Consulta exacta de predicciones: última rejilla causal (t-10 s,t]; mediciones e incidencias mantienen coincidencia exacta.'
    clases['VistaWeb']['documentation']='Dibuja estado observado y estado futuro anticipado en la fecha de emisión; fecha objetivo visible en el detalle.'
    clases['ServicioMediciones']['documentation']='datosGrafica devuelve mediciones y resultados almacenados, incluidos pronósticos de estado.'
    clases['ServicioAnalisis']['documentation']='Coordina las tres predicciones a través de MotorML; publica solo incidencias detectadas.'
    # Comprobar unicidad y referencias internas antes de guardar.
    ids=[];refs=[]
    def visita(o):
        if isinstance(o,dict):
            if '_id' in o:ids.append(o['_id'])
            if '$ref' in o:refs.append(o['$ref'])
            for v in o.values():visita(v)
        elif isinstance(o,list):
            for v in o:visita(v)
    visita(x);assert len(ids)==len(set(ids));assert set(refs)<=set(ids),set(refs)-set(ids)
    salida=Path('uml/UML_P2_G05_V2.mdj');salida.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8');print(salida,'referencias verificadas:',len(refs),'elementos:',len(ids))
if __name__=='__main__':main()
