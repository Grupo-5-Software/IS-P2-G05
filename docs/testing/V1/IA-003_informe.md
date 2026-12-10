# IA-003 — Testing de V1 (sin correcciones)

## Alcance y resultados
Se reutilizaron las 49 pruebas de IA-001 (incluida la reconstrucción exacta de TTC_4.csv) y se añadieron 26 casos de contratos, integración, API, ML y disponibilidad de la interfaz. Resultado final: 73 superados, 1 fallido, 1 omitido, 7,60 s. Cobertura combinada de líneas y ramas según pytest-cov: 83 %. El archivo de resultados contiene el registro completo. La interfaz Streamlit no se ha probado visualmente; el único caso de disponibilidad se omite porque no está instalada. No se modificó ningún fichero Python de la V1: se compararon los 15 archivos Python de src/ con los contenidos del ZIP original.

## D-01: avisos ausentes al consultar una gráfica de instante exacto
Prueba: test_prediccion_en_instante_coherente_con_grafica.
Pasos: importar el CSV controlado de la prueba, fijar los umbrales a cero SOLO en la fixture para que haya avisos, analizar 2025-01-01T00:02:35Z y consultar la gráfica del mismo instante. Esperado: dos avisos devueltos por el análisis disponibles en la consulta. Observado: cero avisos. MotorML emite en la rejilla de 10 s (00:02:30), pero Dispositivo.consultarResultados filtra por igualdad con 00:02:35. El umbral de la fixture no cambia el modelo persistente ni sus métricas. Propuesta: definir un contrato temporal consistente (última predicción causal y su instante de emisión, diferenciándolo de la fecha objetivo). No corregido en esta fase.

## ML-01: rendimiento insuficiente (evaluación histórica V1)
Según docs/ml/metricas.json de V1: 0/15 saltos y 0/15 bloqueos semisintéticos anticipados en el 20 % reservado. No se ha reentrenado ni reajustado el modelo durante IA-003. Esta evaluación no demuestra capacidad predictiva real. No se inventa un umbral de aceptación que el enunciado no fija.

## P-01: nueva funcionalidad propuesta
La predicción de status futuro (ocupación) no está implementada en V1; el enunciado escrito exige predecir los dos tipos de incidencia. Se trata de una aclaración del profesor transmitida de forma tentativa por el usuario; confirmar si es adicional o si redefine el objetivo. Mantener los dos tipos de incidencia mientras no haya confirmación. Mostrar estado real, estado anticipado y fecha de emisión/objetivo en la gráfica sin desplazar observaciones reales.

## Diagnóstico de TTC_4.csv
138448 estados: 138063 libres y 385 ocupados; 44 rachas de ocupación observada (no necesariamente 44 trenes distintos). Todo el estado ocupado está en el 80 % inicial. En ese conjunto, el percentil 90 de intervalos entre registros de status es 59,077 s; 27611 intervalos son >=30 s. La última muestra R1-a estrictamente anterior a cada una de las 44 entradas en ocupación tiene mediana 1,729 V; solo 6 de 44 están por debajo de 1 V. No demuestra ausencia de precursores en otras señales, pero desaconseja asumir que siempre existe una caída anticipada de tensión. Los fallos simulados no se validan como averías ferroviarias reales.

## Próxima iteración
Conservar V1; revisar D-01. Modelar estado observado futuro y transiciones, no solo estado actual; evaluar horizontes y modelos con validación cronológica dentro del 80 %. Usar persistencia como baseline, Random Forest y HistGradientBoosting; si hay evidencia, características de hora del día y fase de ráfagas, sin memorizar fechas. Para bloqueos simular pérdidas de ráfagas completas, no exclusivamente ventanas aleatorias de pocos segundos. Simular pasos de tren mediante fragmentos multicanal de ocupación del entrenamiento, variando duración/amplitud de forma coherente, con controles y casos repentinos. No utilizar el 20 % ya consultado para escoger parámetros; para una evaluación definitiva, solicitar nuevos datos o usar una evaluación independiente predefinida, con la limitación de que la base del 20 % es la misma si se generan otros escenarios. No se ha modificado el UML ni implementado V2.
