# Predicción de voltaje
Se añade una salida de regresión numérica complementaria a los clasificadores. El estado de ocupación sigue siendo la predicción principal.
Para las cuatro señales (R1/R2 × a/b), se estima el voltaje en t+60 s cada 10 s usando las características disponibles hasta t, nunca mediciones futuras. Como las medidas son irregulares, el objetivo de entrenamiento es la última medición posterior a t y no posterior a t+60 s, hasta 30 s antes de la fecha objetivo; si no existe, la muestra no se evalúa. No se extrapola más allá del fin del archivo para medir error. Se abstiene si el último voltaje o estado tiene más de 90 s de antigüedad. La inferencia puede producir pronósticos no evaluables porque no puede saber qué mediciones llegarán posteriormente.

Los modelos se entrenan en el circuito 7 con el 80 % cronológico establecido. El dataset no ha sido cambiado. Se prueban persistencia, RandomForestRegressor y HistGradientBoostingRegressor mediante tres folds expansivos temporales en train (separación de 780 s y exclusión de los últimos 180 s de validación). Se ajustan cuatro modelos locales y cuatro que además emplean el sensor anterior simulado cuando su estado tiene una antigüedad máxima de 15 s. Con semilla 42 se ponderan seis veces los cambios grandes; se limitan las ventanas estables del ajuste con ponderación compensatoria. La selección (0,6 MAE global + 0,4 MAE cuando el objetivo difiere al menos 0,5 V de la observación disponible) se guarda antes de abrir el test de evaluación. En los ocho casos se seleccionó RandomForestRegressor, 40 árboles de profundidad máxima 10.

## Test semisintético multicircuito

| Señal | n evaluable | MAE persistencia (V) | MAE regresión (V) | RMSE regresión (V) | MAE cambios persistencia (V) | MAE cambios regresión (V) |
|---|---:|---:|---:|---:|---:|---:|
| R1 a | 20956 | .01846 | .01554 | .05682 | 1.41034 | .25800 |
| R2 a | 20956 | .01261 | .01106 | .04930 | 1.19355 | .16826 |
| R1 b | 20972 | .01967 | .01634 | .05687 | 1.38824 | .32780 |
| R2 b | 20972 | .01374 | .01017 | .05378 | 1.14646 | .18620 |

Se reconstruyen 135 saltos de tensión según la regla original (87 caídas y 48 subidas; por señal, no por paso de tren). Una transición es evaluable para la anticipación direccional si hay pronóstico en los 60 s estrictamente anteriores y la última medición está a menos de 0,3 V del nivel previo. La anticipación consiste en pronosticar un cambio de al menos 0,3 V en la dirección correcta. En multicircuito se anticiparon 60/65 descensos evaluables y 48/48 ascensos. Los 22 descensos sin evidencia suficiente no se cuentan como aciertos. Esta métrica no demuestra que la amplitud o el instante exacto se hayan predicho correctamente. Hay falsas variaciones (411 ventanas-señal con cambio pronosticado >=0,3 V y objetivo con cambio <0,5 V), distintas de los avisos del clasificador original.

## Límites importantes
- El modelo local logra menor error en cambios grandes que la persistencia en el test semisintético, pero mayor MAE global. En el test original reservado no hay cambios de objetivo >=0,5 V, y la persistencia tiene menor MAE en las cuatro señales; el modelo local produce 178 falsas variaciones.
- El sensor anterior está simulado; su información ayuda a estimar el cambio de tensión, pero la calidad de ese escenario no representa validación de un sensor ferroviario real. No se ha fabricado ni retocado el test para este incremento. La evaluación describe la partición conocida, no una validación externa. Solo se dispone de entrenamiento para el circuito 7.
- No se puede pronosticar perfectamente un salto repentino sin señal previa. El umbral para el análisis direccional no cambia el de detección de incidencias.
- La gráfica en fecha de emisión representa la estimación de un valor futuro: la línea no es la observación real adelantada. Para comparar valores en el mismo instante se usa la fecha objetivo. El error se calcula siempre sobre el instante objetivo, aunque la curva esté trazada en la fecha de emisión.

## Diseño e impacto
- MotorML: carga el artefacto de regresión independiente en su atributo existente modeloEntrenado y añade registros con emisión, objetivo y un diccionario de valores previstos.
- ServicioAnalisis: separa los pronósticos numéricos de las predicciones anteriores; solo publica incidencias detectadas.
- ServicioMediciones: incluye la lista pronosticosVoltaje en datosGrafica.
- VistaWeb: añade líneas discontinuas al panel y tabla de error.
- _voltaje.py y _voltaje_vista.py son módulos de funciones auxiliares, no clases. No se modifican los métodos/constructores ni atributos de instancia de las cuatro clases anteriores, comprobados por AST. Las clases restantes, sus relaciones y el diagrama de secuencias de publicación no requieren cambios. Si el diagrama refleja el contrato de datos, documentar la nueva clave REST (extensión compatible).
- Los artefactos estado_multicircuito_sim.joblib y modelos_ajuste.joblib permanecen íntegros por comparación SHA-256. No se modifican datasets ni se retoca la aplicación web principal.

## Evidencias
metricas.json contiene todas las métricas por modelo y señal, selección antes del test y hashes de entrenamiento y test. El registro del entrenamiento y resultados de pruebas se adjuntan. Las pruebas de interfaz son estructurales sobre figuras de Plotly: realizar el ensayo manual con Streamlit en el entorno del grupo antes de la entrega.
