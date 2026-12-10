# IA-004 — Único rediseño parcial V2

## Motivo
El testing V1 encontró D-01: se consultaba una predicción por igualdad con un instante que no coincidía con la rejilla causal de emisión. La revisión de V1 también identificó miembros privados que no estaban explícitamente dibujados en el UML P1. La aclaración del usuario sobre la predicción del estado futuro se incorpora como objetivo adicional, sin retirar los dos tipos de incidencia del enunciado.

## Cambios exactos
| Clase | Cambio de lógica respecto a V1 | Cambio en UML V2 respecto a P1 |
|---|---|---|
| LectorCSV | Ninguno | Ninguno |
| Dispositivo | consultarResultados: para instante exacto, predicciones emitidas en (t-10 s,t]; las mediciones y detecciones conservan igualdad. | Documentación de predicciones y contrato temporal, ningún nuevo miembro. |
| MotorML | predecir: incorpora el tercer objetivo y devuelve estado futuro, objetivo y puntuación; se abstiene si el último status es demasiado antiguo. | Documentación de modeloEntrenado y predecir; ningún nuevo miembro. |
| VistaWeb | dibujarLineas: líneas de ocupación observada y anticipada, fecha objetivo y UTC explícito; no se desplazan observaciones. | Atributo privado `_url: str`, operaciones privadas `_pedir(metodo, ruta, kwargs)` (kwargs representa **kwargs) y `_tiempo()`, ya presentes en V1; documentación. |
| APIREST | Ninguno | `_mediciones: ServicioMediciones`, `_analisis: ServicioAnalisis`, `_canal: CanalIncidencias`, privados, ya presentes en V1. |
| ServicioAnalisis | Ninguno: el método existente coordina los tres objetivos y publica solo detectadas. | `_motor: MotorML`, `_mediciones: ServicioMediciones`, `_canal: CanalIncidencias`, privados, ya presentes en V1; documentación. |
| ServicioMediciones | Ninguno: el método existente incluye los resultados del Dispositivo. | Documentación de datosGrafica; ningún nuevo miembro. |
| CanalIncidencias | Ninguno | Ninguno |

Se modifican `src/servidor/_series.py` (funciones de apoyo), `src/servidor/app.py` (versión del adaptador) y `app_web.py` (resumen de pronósticos separado). No son nuevas clases arquitectónicas. Los scripts offline no alteran las interfaces del sistema.

Se mantienen las ocho clases principales, sus 25 operaciones públicas, 8 constructores y parámetros originales, y todos los atributos originales. El UML V2 explicita siete atributos privados y dos operaciones privadas que ya estaban presentes en V1. Se conserva el diagrama de secuencia, porque el flujo de mensajes no cambia: predecir devuelve los tres objetivos a través de la misma operación; registrarResultados los almacena y publicar se aplica únicamente a las incidencias detectadas. Los elementos conceptuales auxiliares del modelo original (por ejemplo Predicción) no se han convertido en clases de código: se mantienen fuera del modelo principal de ocho clases; los pronósticos utilizan diccionarios. No hay un segundo rediseño.

`uml/UML_P2_G05_depurado.mdj` se conserva intacto. `uml/UML_P2_G05_V2.mdj` es una copia con los miembros privados y sus representaciones gráficas; el script `scripts/actualizar_uml.py` valida unicidad de IDs y referencias internas. La prueba de correspondencia comprueba miembros del modelo y código. **No se ha podido abrir visualmente StarUML en este entorno**: verificar el tamaño y colocación de las cajas y flechas en la aplicación antes de exportar las imágenes.
