# IS-P2-G05 — V1: desarrollo inicial

Práctica 2 de Ingeniería del Software, Grado en Inteligencia Artificial, URJC.
Primera implementación de las ocho clases del UML de P1. **No se ha realizado el testing del software de V1**, ni se ha modificado el UML. El modelo experimental no es fiable para uso real: la evaluación reservada no anticipó los eventos sintéticos con los umbrales elegidos en entrenamiento. No usar para decisiones ferroviarias operativas.

## Arranque en Windows (PowerShell)

Descomprimir el ZIP y entrar en la carpeta `IS-P2-G05_V1`.

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Se recomienda Python 3.13 (el experimento se ejecutó en 3.13.5). Las dependencias de entrenamiento están fijadas a las versiones utilizadas. Streamlit no estaba instalado en el entorno de generación y su ejecución no se ha verificado. El ZIP incluye el CSV original, copias experimentales y los dos Random Forest ya entrenados. **No es necesario volver a entrenar para arrancar**. Solo cargar archivos joblib de confianza y con las versiones declaradas.

Terminal 1 (servidor, un único proceso debido al almacenamiento en memoria):

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.servidor.app:app --host 127.0.0.1 --port 8000
```

Terminal 2 (cliente, desde la misma carpeta):

```powershell
.\.venv\Scripts\python.exe -m streamlit run app_web.py
```

Abrir `http://localhost:8501`. La documentación interactiva de FastAPI se expone en `http://127.0.0.1:8000/docs`. Si se modifica el puerto del servidor, definir `$env:TTC_API_URL="http://127.0.0.1:8000"` antes de iniciar Streamlit.

En la interfaz: subir `data/raw/TTC_4.csv`; seleccionar dispositivo 7; opcionalmente indicar inicio y fin UTC, por ejemplo `2025-04-04T22:00:00Z` y `2025-04-04T23:00:00Z`; pulsar analizar. Crear una suscripción con un identificador de gestor y consultar publicaciones. Para observar bloqueos artificiales, **reiniciar el servidor** y subir `data/synthetic/test_synthetic.csv` en lugar del original: la importación de datos contradictorios sobre el mismo dispositivo se rechaza para preservar la integridad. El análisis del archivo entero puede ser más pesado; se recomienda consultar intervalos. Los resultados permanecen en memoria mientras se ejecuta el servidor. No hay autenticación, persistencia ni actualización en tiempo real; es una demostración académica local con un dataset histórico.

## Arquitectura y clases

| Paquete | Clase | Métodos públicos (además de __init__) |
|---|---|---|
| acceso_datos | LectorCSV | leer(csv, contexto) |
| servidor | Dispositivo | registrarMediciones(datos), obtenerMediciones(tiempo), registrarResultados(detectadas, predichas), consultarResultados(tiempo) |
| servidor | ServicioMediciones | importar(csv, contexto), datosGrafica(dispositivo, tiempo), obtenerDispositivo(id) |
| servidor | MotorML | detectar(serie, tiempo), predecir(serie, tiempo), esBloqueo(duracion), esSalto(anterior, actual) |
| servidor | ServicioAnalisis | analizar(dispositivo, tiempo) |
| servidor | CanalIncidencias | publicar(Incidencia), suscribir(idGestor, tipo), consultarPublicaciones(idGestor) |
| servidor | APIREST | importar(csv, contexto), analizar(idDispositivo, tiempo), suscribir(idGestor, tipo), consultarGráfica(dispositivo, tiempo), consultarPublicaciones(idGestor) |
| cliente | VistaWeb | importarCSV(), solicitarAnalisis(), suscribirse(tipo), dibujarLineas(datos) |

Se conservan los constructores sin argumentos y los atributos de dominio (`id`, `idVia`, `posicionMetros`, `mediciones`, `incidencias`, `predicciones`, `dispositivos`, `modeloEntrenado`, `suscripciones`, `publicaciones`). Se añaden referencias privadas de composición para implementar las dependencias del UML (`_mediciones`, `_analisis`, `_canal`, `_motor`, `_url`) y funciones privadas auxiliares. No se añaden clases arquitectónicas ni se cambian firmas públicas. `app.py` y `app_web.py` son adaptadores/arranque, no clases nuevas. Se conserva `uml/UML_P2_G05_depurado.mdj` sin cambios y el ZIP original de StarUML; solo se normaliza el nombre de la carpeta `Acceso a datos` para importaciones Python. `ServicioAnalisis` utiliza las instancias compartidas de `ServicioMediciones` y `CanalIncidencias` que le proporciona `APIREST`: recuperar dispositivo y mediciones → detectar y predecir → registrar resultados → publicar detectadas → devolver resultado.

La comunicación cliente/servidor utiliza HTTP/JSON y carga multipart de CSV. Endpoints: `GET /dispositivos`, `POST /mediciones`, `POST /dispositivos/{idDispositivo}/analisis`, `GET /dispositivos/{idDispositivo}/grafica`, `PUT /gestores/{idGestor}/suscripciones/{tipo}`, `GET /gestores/{idGestor}/publicaciones`. Los tipos son `salto_voltaje` y `bloqueo_prolongado`. Un gestor consulta las publicaciones de los tipos a los que se ha suscrito; no se envían notificaciones externas.

### Contratos de datos y tiempo

`LectorCSV` lee el formato original, normaliza UTC y realiza pivot/merge por circuito, instante y canal. Estado ALL asociado a ambos canales cuando coinciden; ausencia de receptor/estado se mantiene nula. El identificador de dispositivo se interpreta como `ttc_id` (hipótesis para TTC_4); `ttc_name` se conserva. `idVia` y `posicionMetros` no se inventan: opcionalmente se aportan mediante JSON `{ "7": { "idVia": "V1", "posicionMetros": 200 } }` con los datos REALES que proporcione el grupo. La consulta temporal admite `None` (todo), instante ISO 8601 UTC o `[inicio, fin)`; el análisis utiliza la historia previa a la selección para no perder diferencias en sus fronteras. En un instante exacto, la predicción utiliza la última rejilla causal disponible. No se deduce un bloqueo más allá del último registro de un archivo histórico. Se almacenan resultados y publicaciones con identificadores deterministas para evitar duplicados de reanálisis.

Para el salto se comparan dos muestras consecutivas del mismo receptor/canal mediante el umbral inclusivo de 0,5 V. El bloqueo requiere un hueco estrictamente superior a 120 s en **todos** los registros del circuito. Su comienzo se etiqueta en la última muestra anterior al hueco; se confirma estrictamente después de 120 segundos. Las incidencias detectadas son eventos de reglas RF4.1, no averías ferroviarias verificadas. No se combinan automáticamente eventos simultáneos de varios receptores. La detección usa reglas exactas y la predicción usa ML. La interfaz incluye medias por minuto con mínimo, máximo y recuento en hover, detalle de cada muestra y descarga; conserva estados de ocupación observados y muestra marcadores de incidencias/avisos en un panel separado, sin asignar a un bloqueo un voltaje ficticio.

## Reproducir la generación y el experimento ML

```powershell
.\.venv\Scripts\python.exe -m scripts.generar_dataset --csv data/raw/TTC_4.csv
.\.venv\Scripts\python.exe -m scripts.entrenar_modelos
```

**Metodología**: se divide por instantes únicos, cronológicamente, antes de simular (110.758/27.690 instantes; 332.278/83.070 registros). Corte 2025-04-24T00:30:47.094Z. Semillas independientes 42 y 907. Se utiliza el rango observado en entrenamiento para acotar las perturbaciones, no para ajustar el modelo con datos del test. Se eligen intervalos libres de tren y de saltos previos, con guardas temporales para separar eventos. Las pérdidas intermitentes se simulan mediante ráfagas temporales (en una serie irregular algunas ráfagas pueden no contener registros). Los saltos tienen amplitud objetivo 0,55–0,90 V, con deriva, ruido o inicio repentino y recuperación gradual. Se generan bloqueos de 150–360 s eliminando registros completos; controles con perturbaciones subumbral y pérdidas breves. Se comprueba que la simulación cumple el criterio del tipo y no introduce saltos adicionales dentro de la ventana seleccionada. No se modifica la fecha ni se introducen valores de estado falsos. Se registran parámetros y eventos en `data/synthetic/incidencias_inyectadas.csv`.

| Partición | Origen | Saltos | Bloqueos |
|---|---|---:|---:|
| 80% | Original | 267 | 0 |
| 80% | Semisintético | 327 | 60 |
| 20% | Original | 0 | 0 |
| 20% | Semisintético | 15 | 15 |

Hay 150 incidencias añadidas y 74 controles (224 modificaciones registradas). El CSV real tiene 415.348 filas. En `metadatos.json` se registran rangos, hash SHA-256 y recuentos. **No se deben confundir los 267 cruces del umbral originales con 267 averías físicas independientes**. Los escenarios artificiales son hipótesis, no observaciones ferroviarias validadas.

Se construyen 143 características causales sobre rejilla de 10 s y ventanas históricas de 30, 60 y 120 s: nivel, dispersión, extremos, cambios, tendencias, diferencias entre receptores, estado, recuento/edad e intervalos de recepción. Se excluye el calentamiento y el tramo final que no permite observar 60 s de horizonte más 120 s de confirmación de bloqueo. Se entrena con el 80% semisintético; dentro de este se comparan dos Random Forest binarios (64 árboles, profundidad máxima 10) y dos regresiones logísticas mediante tres folds temporales con una guarda de 300 s. El imputador de mediana, los indicadores de nulos y el escalado de la regresión se ajustan solo con entrenamiento. Se incluyen todos los positivos y se submuestrean hasta 20 negativos por positivo exclusivamente durante el ajuste; la validación y la evaluación conservan todas las ventanas. Los umbrales se eligen maximizando F1 en las predicciones fuera de fold del 80%, sin retocarlos con el 20% reservado. Las probabilidades del modelo son puntuaciones no calibradas (el submuestreo y la ponderación afectan a su interpretación). El modelo no recibe identificadores de simulación, fechas absolutas ni el registro de incidencias artificiales como características. Se evalúa por separado la copia original y semisintética del mismo 20% (son dos escenarios del mismo período, no dos muestras independientes).

### Resultados reales de la ejecución

| Tipo | Modelo | Average precision CV | F1 CV |
|---|---|---:|---:|
| Salto | Random Forest | 0,2721 | 0,4219 |
| Salto | Regresión logística | 0,1702 | 0,2934 |
| Bloqueo | Random Forest | 0,0036 | 0,0317 |
| Bloqueo | Regresión logística | 0,0020 | 0,0045 |

Resultados fuera de fold, umbrales determinados en entrenamiento. Se mantiene Random Forest para los dos objetivos porque obtiene mayor AP y F1 en esta comparación, aunque el resultado de bloqueos es especialmente pobre.

| Escenario reservado | Tipo | Ventanas positivas | TP | FP | FN | AP | Eventos anticipados |
|---|---|---:|---:|---:|---:|---:|---|
| Original | Salto | 0 | 0 | 0 | 0 | N/D | N/D |
| Original | Bloqueo | 0 | 0 | 13 | 0 | N/D | N/D |
| Semisintético | Salto | 90 | 0 | 0 | 90 | 0,06494 | 0/15 |
| Semisintético | Bloqueo | 90 | 0 | 13 | 90 | 0,00206 | 0/15 |

Cada conjunto reservado tiene 41.335 ventanas evaluables. Los 13 FP son ventanas de alerta, no necesariamente 13 falsas alarmas independientes; aproximadamente 0,113 ventanas falsas por hora. La precisión es indefinida cuando no existen avisos y el recall/F1 son indefinidos cuando no hay positivos. En el conjunto semisintético el recall y F1 son 0 para ambos. No se ha reajustado el modelo después de observar estos resultados. La AP de los saltos supera la prevalencia de positivos (~0,00218) aunque el umbral no generaliza; en bloqueos el ranking queda cerca o por debajo de esa prevalencia. Posibles causas a investigar: cambio temporal entre tramos, saltos naturales ligados a la ocupación, precursores débiles o no observables y periodicidad de ráfagas (~59 s entre muchas ráfagas). No se puede predecir de forma fiable un evento abrupto sin señal antecedente. No afirmar capacidad predictiva real. Para V2, discutir los escenarios de simulación con el profesor, optimizar exclusivamente con entrenamiento/validación y reservar un conjunto realmente nuevo para una nueva evaluación no sesgada. Esta V1 se congela con los resultados desfavorables.

`docs/ml/metricas.json`: matrices de confusión, precisión, recall, F1, AP, umbrales, fechas y métricas por evento. `predicciones_original.csv` y `predicciones_semisintetico.csv`: etiquetas, puntuaciones y decisiones por instante. `generacion.txt` y `entrenamiento.txt`: salidas reales. Una ejecución inicial de entrenamiento emitió avisos de desbordamiento en el recuento de etiquetas int8; se corrigió el recuento a `np.count_nonzero` y se repitió la misma configuración, sin modificar datos, parámetros ni umbrales. La salida inicial se conserva para trazabilidad. También se flexibilizó el filtro de ventanas base de 20 a 100 s durante el desarrollo de la simulación porque el archivo normal presenta intervalos de ~59 s; esa corrección ocurrió antes del entrenamiento.

## Trazabilidad de requisitos

- RF1: conjunto de las ocho clases, cliente y adaptador HTTP.
- RF2: LectorCSV, ServicioMediciones.importar.
- RF3: Dispositivo y ServicioMediciones.obtenerDispositivo; información física opcional no disponible.
- RF4/RF4.1: MotorML y scripts de ML; resultados predictivos actualmente insuficientes.
- RF5/RF6: CanalIncidencias, APIREST, VistaWeb.
- RF7/RF7.1: ServicioMediciones.datosGrafica, VistaWeb.dibujarLineas.
- RD1: FastAPI y cliente HTTP mediante requests.

## Testing y uso de IA

Esta entrega corresponde a IA-002. Se ejecutó el experimento ML solicitado, **no** el testing del software. No se han creado tests de V1 ni se ha iniciado el servidor o el cliente para hacer pruebas. No se ha verificado la aplicación completa de extremo a extremo; el entorno carecía de Streamlit. Las pruebas, el análisis de defectos y la decisión de rediseño corresponden a la siguiente fase y al tester del grupo. No se deben presentar como realizadas. Los registros previos IA-001 se conservan como evidencia histórica, no como prueba de V1. `docs/uso_ia` contiene el prompt literal, registro y la descripción de la salida. El equipo debe añadir capturas reales de la interacción, archivar la respuesta completa y documentar las revisiones manuales. Se recomienda conservar V1 en un commit/tag antes del testing.

Referencias metodológicas: Paparrizos et al., *TSB-UAD* (2022); GutenTAG (TimeEval), https://github.com/TimeEval/GutenTAG; Breiman, *Random Forests* (2001); scikit-learn, https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html y https://scikit-learn.org/stable/common_pitfalls.html. La simulación se inspira en la inyección de anomalías en series temporales, no reproduce un modelo físico certificado de circuitos de vía.
