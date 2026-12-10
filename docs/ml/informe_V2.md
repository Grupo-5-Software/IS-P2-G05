# Experimento ML V2 — resultados y límites

## Objetivos y criterios fijados antes de evaluar

Se conserva la definición de RF4.1: salto absoluto de al menos 0,5 V entre muestras consecutivas del mismo receptor/canal y ausencia completa de registros de un circuito superior a 120 s. Se añade la predicción del estado futuro de ocupación (0 ocupada, 1 libre), como complemento según la interpretación comunicada por el usuario. Las tres tareas utilizan una rejilla de 10 s y horizonte fijo de 60 s. En los dos tipos de incidencia la variable objetivo indica si comienza algún evento en (t,t+60]; para el bloqueo se toma como inicio la última medición previa al silencio y como confirmación el instante posterior a 120 s. El objetivo de ocupación es la última observación de status disponible hasta t+60, posterior a t (proxy del estado futuro, no observación continua). Se descartan etiquetas sin observación futura suficiente, objetivos más allá del archivo y casos con estado actual de antigüedad >90 s. No se asigna estado libre a un hueco. En inferencia se omite el pronóstico de ocupación si el status conocido es demasiado antiguo.

## Dataset y simulación

El archivo original permanece idéntico (SHA-256 en metadatos). División antes de modificar datos: 110.758 instantes de entrenamiento y 27.690 de evaluación (332.278 y 83.070 filas), corte 24-04-2025 00:30:47.094 UTC. Se simulan cuatro bloques cronológicos dentro del 80 %, con semillas 142–145, y un bloque de evaluación con semilla 1907. Las reglas son idénticas en las particiones, los escenarios tienen fechas y semillas distintas. Los límites de amplitud se calcularon sobre el 80 % original, no sobre el 20 %. Estos límites globales son parámetros del generador, por lo que la simulación de los folds no es una simulación completamente ajena al resto del 80 %; el ajuste de modelos y umbrales sí respeta los folds. No se usan fechas absolutas, identificadores de simulación, etiquetas, ni el manifiesto como características.

| Modificaciones programadas | Entrenamiento | Evaluación |
|---|---:|---:|
| Saltos | 60 | 15 |
| Bloqueos | 60 | 15 |
| Controles de salto/bloqueo | 56 | 14 |
| Ocupaciones trasplantadas | 48 | 12 |
| Controles de empalme sin ocupación | 24 | 6 |
| Total | 248 | 62 |

- Saltos: magnitud objetivo de 0,55–0,90 V, escenarios repentinos o con precursor de deriva/inestabilidad de 90–180 s; recuperación y controles subumbral. El generador comprueba los saltos efectivos, no solo el objetivo programado.
- Bloqueos: se eliminan todos los registros del dispositivo durante la interrupción. En casos no repentinos se eliminan progresivamente instantes completos de las últimas ráfagas (aprox. 25–75 % de sus instantes, conservando al menos uno); degradación programada de 180–300 s. Se conservan controles sin hueco superior a 120 s. La simulación se adapta a la cadencia real y evita crear mediciones falsas de voltaje cero para representar falta de datos.
- Ocupación: se trasplantan fragmentos reales multicanal que contienen status ocupado y su contexto libre previo y posterior, con transformación temporal común (factor 0,97–1,03), leve variación de amplitud y anclaje en inicio de ráfaga real. Se copian los cambios de estado y los cuatro voltajes conjuntamente, se comprueba la ausencia de huecos accidentales >120 s y se separan escenarios. No se fabrica un precursor universal antes de la entrada de trenes. Los donantes son episodios del bloque inicial del entrenamiento; se asignan donantes distintos a cada bloque semisintético, también a B4, y no se trasplantan hacia instantes anteriores a la disponibilidad del donante. El test usa plantillas que no fueron trasplantadas en entrenamiento, pero sus episodios reales pertenecen al 80 %: no son nuevos episodios reales independientes. Los controles de empalme trasladan fragmentos libres para no equiparar necesariamente empalme con ocupación.

Recuento por reglas, posterior a la simulación: en entrenamiento 840 comparaciones de salto y 60 bloqueos; en evaluación 135 comparaciones de salto y 15 bloqueos. Los saltos por ocupación/empalme cuentan bajo el criterio del requisito y no son necesariamente averías. Se distingue la evaluación de los 15 saltos explícitamente inyectados. Hay 92 entradas observadas de ocupación en entrenamiento (44 originales + 48) y 12 en evaluación. Véase `data/synthetic/incidencias_inyectadas.csv` para los eventos y controles con sus fechas, semilla y donantes; `metadatos.json` para recuentos y cortes.

## Características, comparación y selección

158 características: estadísticas y retardos causales sobre 30, 60 y 120 s; estado anterior y edad de datos, conteos de ráfagas en 60/120/300 s, edad de ráfaga, tamaño de última ráfaga completada, cambios relativos a una mediana causal de 600 s y duración acotada del estado. Se prueban características con prefijos truncados. Los cuatro modelos candidatos son persistencia (estado actual; para incidencias, condición reciente), regresión logística, Random Forest y HistGradientBoosting. Se ajustan los preprocesadores dentro de cada fold y se submuestrean negativos solo durante el ajuste (hasta 20 por positivo). Validación expansiva de tres bloques temporales, guarda de 780 s entre ajuste y validación y exclusión de etiquetas cercanas a los bordes. Los modelos y umbrales se eligen con predicciones fuera de fold del 80 %: AP global para incidencias; promedio de AP global y AP en instantes con estado actual libre para ocupación, para no premiar únicamente la persistencia. El umbral maximiza F1 fuera de fold; persistencia utiliza 0,5. El Random Forest usa 64 árboles, profundidad 10, hoja mínima 4, balanced_subsample y semilla 42. HistGradientBoosting usa 100 iteraciones y 15 hojas máximas, sin early stopping aleatorio. La regresión logística emitió dos avisos de convergencia con el límite de 400 iteraciones; se conservan en el log. La comparación de esta alternativa es por tanto limitada a esa configuración. No se seleccionan parámetros usando el 20 %.

| Algoritmo | AP salto | AP bloqueo | AP ocupación | AP ocupación con vía libre al emitir |
|---|---:|---:|---:|---:|
| Persistencia | 0,1798 | 0,0022 | 0,2952 | 0,0024 |
| Regresión logística | 0,3841 | 0,1364 | 0,4090 | 0,0076 |
| Random Forest | 0,5924 | 0,4402 | 0,6213 | 0,1742 |
| HistGradientBoosting | 0,5716 | 0,4332 | 0,6010 | 0,1454 |

Se selecciona Random Forest para los tres objetivos. Las puntuaciones no están calibradas. Umbrales fijados en entrenamiento: salto 0,66185, bloqueo 0,69395, ocupación 0,66049. El F1 OOF de los seleccionados es 0,6235, 0,6132 y 0,6801 respectivamente. Las métricas OOF se utilizan para selección, no se presentan como una evaluación independiente final.

## Resultados del 20 % reservado

| Objetivo | F1 semisintético | Precisión | Recall por ventana | AP | FP/ventanas |
|---|---:|---:|---:|---:|---:|
| Salto | 0,5327 | 0,6413 | 0,4556 | 0,6117 | 66 |
| Bloqueo | 0,6020 | 0,5566 | 0,6556 | 0,4413 | 47 |
| Ocupación futura | 0,6861 | 0,8704 | 0,5663 | 0,8314 | 14 |

Para ocupación, el baseline persistencia obtiene F1 0,5663 en el mismo conjunto. El nuevo modelo anticipa 12/12 salidas observadas evaluables (promedio 43,66 s), pero 0/11 entradas evaluables: una de las 12 entradas carecía de una ventana elegible con estado actual opuesto. La métrica de transición exige que antes del cambio el estado observado sea el contrario al estado anticipado; no basta con reconocer una vía ya ocupada. Los saltos se anticipan en 88/135 comparaciones (44,19 s de media); específicamente los 15 saltos inyectados se anticipan en 2/15 (40,29 s de media). Los bloqueos se anticipan en 10/15 (53,50 s de media). Se cuenta una anticipación si hubo algún aviso en los 60 s estrictamente anteriores al evento; no es una tasa de éxito de averías físicas independientes. El número de avisos erróneos por hora se refiere a ventanas de 10 s, no a alarmas agrupadas.

En el 20 % original no existen positivos de ninguno de los tres objetivos y no se emitieron avisos positivos con los umbrales fijados. F1, recall y AP de positivos no estimables; no se presenta la exactitud trivial como éxito.

## Interpretación y límites

- V1 obtuvo 0/15 anticipaciones de salto y 0/15 de bloqueo en SU simulación. V2 obtiene 2/15 y 10/15 en NUEVOS escenarios. Es una mejora del resultado experimental registrado, pero no una comparación controlada sobre los mismos eventos: el generador y los escenarios cambiaron. El 20 % original ya había sido examinado en V1; los escenarios V2 son nuevos, pero su fondo temporal no constituye un conjunto real independiente. No se ajustó el modelo a las métricas de evaluación de V2.
- El predictor de estado tiene valor para estudiar salidas, pero **no demuestra capacidad de anticipar la entrada de un tren**. Los voltajes de un circuito de vía dependen fuertemente de ocupación contemporánea; la llegada puede ser repentina. No se inventan caídas precursoras para elevar artificialmente el recall. Para validar la anticipación de entradas se necesitan más pasos reales y, si están disponibles, señales de circuitos anteriores, posición/velocidad o horarios fiables, sujeto a validación del dominio.
- No hay etiquetas de avería física ni positivos reales de bloqueo. Los resultados semisintéticos muestran capacidad bajo el generador, no seguridad operativa ni generalización real. La falta de datos observables condiciona el estado futuro proxy. Se requiere confirmación del profesor de la interpretación del objetivo de ocupación y de la validez de la metodología sintética.
- Se preservan métricas, predicciones completas y logs; no se descarta ningún resultado desfavorable. El modelo se guardó antes de abrir la evaluación. La demo se elige por ser el primer episodio con entrada y salida evaluables, no por el éxito de la predicción.
