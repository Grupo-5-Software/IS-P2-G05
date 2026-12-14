# Ajuste de Machine Learning sobre V2

Objetivo: buscar mejoras reales sin cambiar la dificultad del conjunto de evaluación. No se modifican los cinco CSV ni la inyección semisintética. Se mantienen los mismos folds cronológicos, 780 s de guarda, variables, horizonte 60 s y paso 10 s. Se conservan el modelo V2 y sus resultados.

Candidatos nuevos: Extra Trees (todas las variables, 96 árboles, profundidad 12 y hoja mínima 3), Random Forest especializado por objetivo (96 árboles, mismas restricciones; para bloqueos únicamente variables de recepción, edades e intervalos; para voltaje/estado se conservan voltajes y estado), y RF condicional para estado (modelos diferentes cuando la vía está libre u ocupada). Semilla 42, imputación por mediana ajustada dentro de cada fold y muestreo de negativos solo en ajuste. Se selecciona por el mismo criterio V2 (AP OOF, y media de AP global y AP con estado actual libre para ocupación). Umbral F1 sobre predicciones OOF. El original se conserva si ningún candidato gana. La primera exploración se conserva en `exploracion_inicial`; después se añadió el candidato condicional como exploración explícita. No se seleccionó por el rendimiento reservado. El test de V2 ya se había observado, por lo que toda la comparación posterior es descriptiva, no confirmatoria ni independiente.

| Objetivo | Modelo seleccionado | Criterio CV V2 | Ajuste | F1 test V2 | F1 test ajuste |
|---|---|---:|---:|---:|---:|
| Salto | Extra Trees | 0.5924 | 0.6129 | 0.5327 | 0.5434 |
| Bloqueo | RF especialista | 0.4402 | 0.4719 | 0.6020 | 0.5699 |
| Ocupación | Random Forest V2 (sin modificar) | 0.3978 | 0.3978 | 0.6861 | 0.6861 |

La mejora de F1 de salto es pequeña y la precisión baja (0.6413 a 0.5423), aumenta recall (0.4556 a 0.5444). Bloqueo empeora en la evaluación reutilizada pese a mejorar en CV (10/15 a 9/15 eventos explícitos anticipados). Saltos explícitos: 2/15 en ambas. Estado: 0/11 entradas y 12/12 salidas anticipadas; el RF condicional no supera el criterio del original (0.3658 frente a 0.3978). No afirmar una mejora general. Los positivos de test original son cero; no se puede estimar recall real de incidencias/ocupación. En ambos conjuntos de evaluación se ha congelado el ajuste antes de calcular los resultados. El fichero de métricas contiene los recuentos completos y `seleccion_pre_evaluacion.json` registra la selección anterior a la evaluación de cada ejecución.

No se inventan precursores de entrada ni se añaden ocupaciones fácilmente predecibles para elevar métricas. La vía libre de un circuito puede no contener señal sobre un tren que aún no ha llegado. Sería razonable adquirir datos de circuitos anteriores, mayor diversidad de episodios reales, marcas de llegada y velocidades. La simulación actual representa hipótesis académicas, no averías verificadas por un especialista. La detección por umbrales sigue siendo determinista.

Referencias metodológicas: https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html ; https://scikit-learn.org/stable/modules/classification_threshold.html ; https://plotly.com/python/time-series/ ; https://plotly.com/python/range-slider/ .
