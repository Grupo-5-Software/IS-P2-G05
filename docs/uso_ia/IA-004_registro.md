# Registro IA-004

- Herramienta: ChatGPT (OpenAI), modelo GPT-6.2. Temperatura no expuesta en la interfaz; no se ha inventado configuración.
- Fase: desarrollo V2, evaluación ML y regresión del software.
- Entradas: requisitos y enunciado aportados en la conversación, UML original depurado, ZIP de clases StarUML, proyecto V1 y registros/pruebas IA-003, TTC_4.csv.
- Prompt literal: IA-004_prompt.md.
- Salida: código completo de este ZIP, modelo actualizado, dataset semisintético, resultados reales de entrenamiento y testing, UML actualizado y demo Plotly. No se alteró V1 ni el CSV original.
- Decisiones adoptadas por IA: horizonte 60 s, rejilla 10 s, máximo de antigüedad de status 90 s, cuatro bloques del entrenamiento, tres validaciones temporales, donantes disjuntos por bloque de simulación, semillas fijas, criterios de selección y umbral basados en validación, predicción de ocupación adicional a los dos tipos de incidencia. Véase informe técnico.
- Revisiones posteriores: se corrigió D-01, se actualizó el contrato del test de conteo al incorporar ocupación y se corrigió la pérdida de zona horaria en la representación de fechas de Plotly. Se preservan las ejecuciones preliminares.
- Limitaciones: rendimiento insuficiente para anticipar la entrada de trenes, evaluación semisintética y no independiente respecto al periodo original ya consultado en V1, falta de comprobación visual en Streamlit y StarUML.
- Evidencia pendiente del grupo: capturas reales de esta interacción, respuesta completa de ChatGPT, comprobación local de la aplicación y revisión humana del código/diagramas. No se han fabricado capturas.
