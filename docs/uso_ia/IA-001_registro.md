# IA-001 — Primer incremento: adaptación del dataset

- Fecha: 03/12/2026.
- Herramienta: ChatGPT (OpenAI), GPT-6.2.
- Configuración: temperatura no expuesta; nivel de razonamiento seleccionado no verificado.
- Fase: desarrollo y generación/ejecución de pruebas.
- Material de entrada: enunciado de la P2 y requisitos de P1 en la conversación, UML_P2_G05_depurado.mdj, src.zip (esqueleto generado con StarUML), TTC_4.csv.
- Prompt literal: IA-001_prompt.md.
- Salida generada: código completo en src/, tests/, README.md y requirements.txt, y log de ejecución en ../testing/IA-001_ejecucion_01.txt. Este registro describe la salida, no sustituye la transcripción del chat.
- Evidencia adicional pendiente: guardar la respuesta visible completa de ChatGPT y capturas reales de la interacción; registrar las revisiones y modificaciones realizadas por los miembros del grupo. No se han generado capturas ficticias.
- Resultado del entorno de ejecución: Python 3.13.5, pandas 2.2.3, numpy 2.3.5, pytest 9.0.2; 49 pruebas superadas (48 casos sobre datos sintéticos y una prueba de integración sobre el CSV completo), 3,94 s. No es una evaluación de la V1 completa ni un resultado ML.
- Rediseño: ninguno. Se han contrastado las firmas de los métodos de todas las clases con las del ZIP original mediante AST; se conservan. Se normalizó el nombre de la carpeta `Acceso a datos` a `acceso_datos`. Las cinco clases ajenas al incremento permanecen sin cambios.
- Decisiones no especificadas: usar ttc_id como identificador textual, preservar ttc_name, representación tabular, tiempo en UTC, intervalo semiabierto [inicio, fin), contexto opcional por circuito, política de duplicados y conflictos, almacenamiento de resultados como diccionarios (sin producirlos). Véase README.md para los contratos y limitaciones.
