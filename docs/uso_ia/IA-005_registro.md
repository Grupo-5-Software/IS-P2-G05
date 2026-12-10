# IA-005 — Organización del repositorio

- Herramienta: ChatGPT (OpenAI), GPT-6.2. Temperatura no expuesta.
- Entrada: ZIP `IS-P2-G05.zip` con repositorio Git, V2, pruebas y documentación; enunciado de P2 disponible en la conversación.
- Fase: revisión y organización, no implementación ni testing.
- Salida: copia local organizada con historial Git preservado, documentación agrupada, registros incompletos identificados, recuperación del prompt y registro IA-003, exclusiones de archivos generados e instrucciones para continuar.
- No se han ejecutado tests, modificado código fuente, modelos, datos, UML o scripts de entrenamiento, ni realizado commits/push. El tester debe validar de forma independiente los resultados históricos.
- Conservar respuesta y captura si se incluye esta intervención administrativa en la documentación de IA.

- Se han archivado, sin editar su contenido, `test_sistema.py` y `generar_datos_fake.py` porque el primero importa módulos inexistentes en la implementación actual. Se añade `pytest.ini` para limitar la recogida a la suite vigente y excluir `historico/`. No se ha ejecutado pytest ni se han generado pruebas.
