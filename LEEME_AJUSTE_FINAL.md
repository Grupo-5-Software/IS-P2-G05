# Actualización de V2: visualización, emparejamiento y ajuste de ML

Copia los archivos de este ZIP en la raíz de tu repositorio `IS-P2-G05`, manteniendo su estructura, y acepta sustituir los archivos homónimos. No incluye `.git`, ni reemplaza los CSV, el UML o el modelo original de V2. Si editaste alguno de los archivos desde el ZIP organizado, revisa el diff antes de sustituirlo. Conserva los cambios de tus compañeros.

## Arranque en Windows
1. Detén FastAPI y Streamlit con Ctrl+C. Si ya existe `.venv`, no hace falta volver a instalar dependencias.
2. Terminal 1: ` .\.venv\Scripts\python.exe -m uvicorn src.servidor.app:app --host 127.0.0.1 --port 8000`
3. Terminal 2: ` .\.venv\Scripts\python.exe -m streamlit run app_web.py`
4. Abre http://localhost:8501, importa `data/synthetic/test_synthetic.csv` y analiza el dispositivo 7. Para analizar todo, deja inicio y fin vacíos. Para otro dataset incompatible, reinicia FastAPI antes de importarlo.

El servidor carga por defecto `models/modelos_ajuste.joblib` si existe. El original `models/random_forests.joblib` sigue intacto; para reproducir V2 original, antes de arrancar FastAPI, en su terminal PowerShell: `$env:TTC_MODELO = "$PWD\models\random_forests.joblib"`. Para volver al ajuste, elimina la variable con `Remove-Item Env:TTC_MODELO` y reinicia. No uses modelos descargados de fuentes no fiables.

## Exploración
- Gráficas: resolución automática o 1/5/15/60 minutos, canal y receptor, zoom, controles temporales, foco de incidencias, medición individual, superposición opcional y marcadores en fecha objetivo. Las bandas de voltaje representan mínimos/máximos, no intervalos de confianza. La agregación oculta el detalle intraintervalo: usa 1 minuto o medición individual para investigar.
- Avisos e incidencias: tabla retrospectiva. Correcto si inicio de un evento registrado del mismo circuito/tipo cae en `(emisión, emisión+60 s]`. Para bloqueos se usa inicio de ausencia, no confirmación. Un aviso puede cubrir varios eventos y un evento recibir varios avisos. Los IDs permiten identificar todas las coincidencias. Cuando falta futuro o no se ha analizado la selección, no se declara una falsa alarma. Los eventos próximos al límite de selección pueden no ser evaluables.
- Estado: valor previsto a t+60 s. La línea anticipada se muestra al emitir, la observada nunca se desplaza. La tabla compara con el último estado registrado hasta el objetivo, posterior a la emisión y con antigüedad máxima de 90 s; se excluye el futuro sin observaciones. Es una etiqueta proxy, no un estado continuo conocido. La evaluación en la UI es retrospectiva local y no es idéntica al protocolo de evaluación offline (que además reserva una guarda final).
- Suscripciones: escribe un identificador de gestor, elige un tipo, pulsa Suscribirse y luego Consultar publicaciones. Se consultan incidencias detectadas ya publicadas, incluso si se detectaron antes de suscribirse; no se envían avisos ML, correos ni notificaciones automáticas. Los datos se mantienen en memoria y se pierden al reiniciar.

## Reproducir
`python -m scripts.ajustar_modelos` (desde la raíz, con el entorno virtual y los archivos originales de V2). El script compara candidatos sobre el 80 %, selecciona y guarda antes de evaluar el 20 %. Los resultados previos no se sobrescriben. El archivo `docs/ml/ajuste_final/metricas.json` es el informe nuevo. Los conjuntos de evaluación se reutilizan y no representan una nueva validación independiente.

## Pruebas
`$env:TTC_CSV = "$PWD\data\raw\TTC_4.csv"`
` .\.venv\Scripts\python.exe -m pytest -v --cov=src --cov-branch --cov-report=term-missing`
93 pruebas superadas y una omitida en el entorno de ejecución por falta de Streamlit. No se ha ejecutado Streamlit real aquí. Ver `docs/testing/ajuste_final/`. Falta comprobación visual local y revisión independiente del tester.

No se han cambiado miembros del UML. El informe de diseño y los CSV originales permanecen intactos. Se añaden metadatos de cobertura a la respuesta de gráfica sin cambiar la firma de ninguna clase ni los endpoints.
