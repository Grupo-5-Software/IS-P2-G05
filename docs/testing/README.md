# Testing y evidencias

- `IA-001_ejecucion_01.txt`: pruebas de la adaptación inicial.
- `V1/`: informe, comparación UML y salida completa de IA-003 (73 superadas, 1 fallida, 1 omitida). La suite V1 original está en `../../historico/IA003_testing_V1.zip` en la copia local.
- `V2/`: informe y logs preliminares y final de IA-004 (84 superadas, 1 omitida).
- `../../tests/`: suite actual de regresión V2, no la suite histórica exacta de V1.

Próximo paso: revisión y ejecución independiente por el tester, y validación manual de Streamlit, API, gráficos y UML. Guardar nuevas salidas aquí bajo un nombre que distinga fecha y autor. No sobrescribir evidencias históricas. Véanse instrucciones de ejecución en el README raíz.

Los borradores originales de Gemini (`test_sistema.py` y `generar_datos_fake.py`) están en `../../historico/tests_iniciales/`. No forman parte de los 85 casos registrados en IA-004; sus imports y contratos no corresponden a V2. `pytest.ini` impide que interfieran con la recogida normal.
