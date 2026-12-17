# Incremento: predicción numérica de voltaje (+60 s)

Extraer el ZIP en la raíz del repositorio G05 sobre la última versión con panel de zoom enlazado, permitiendo sustituir los archivos especificados. No se sobrescriben app_web.py, UML, datasets, modelos anteriores ni dependencias.

## Arranque
1. Detener FastAPI y Streamlit (Ctrl+C).
2. Extraer los archivos. Comprobar que models/regresores_voltaje.joblib existe.
3. En terminales PowerShell distintas desde la raíz:

    .\.venv\Scripts\python.exe -m uvicorn src.servidor.app:app --host 127.0.0.1 --port 8000

    .\.venv\Scripts\python.exe -m streamlit run app_web.py

4. Importar data/simulacion_multicircuito/test_multicircuito.csv, elegir dispositivo 7, analizar todo el intervalo, sin fechas de inicio/fin. Activar Estado, Voltajes e Incidencias si el panel permite seleccionarlas. Para distinguir las dos curvas de voltaje, elegir resolución Individual, receptor R1, canal a. Las cuatro señales están disponibles seleccionando Ambos.
5. Curva continua = medición; discontinua = valor previsto a +60 s. En modo emisión se muestra la predicción cuando se calcula, no cuando se observa el valor objetivo. La opción de fecha objetivo (si la interfaz la ofrece) alinea por t+60 s para comparar errores.
6. La barra inferior permite recorrer el test, el botón «Ver test completo» recupera la vista global. La tabla de evaluación de voltaje se refiere al intervalo analizado, no al zoom.

## Entrenamiento opcional
El archivo joblib incluido ya está entrenado. El original y los conjuntos 80/20 no se han modificado. Para reproducir con los mismos datos:

    .\.venv\Scripts\python.exe -m scripts.entrenar_voltaje

Solo se crea el nuevo modelo y resultados en docs/ml/voltaje/. No regenerar datasets. Usar únicamente archivos joblib de confianza. Para evaluar el escenario real sin sensor simulado, importar data/processed/test_original.csv en una sesión nueva; se usa el modelo local.

## Testing
Instalar requirements-dev.txt y ejecutar:

    .\.venv\Scripts\python.exe -m pytest tests/test_prediccion_voltaje.py tests/test_panel_zoom.py -v

Después, como tester, ejecutar la suite completa:

    .\.venv\Scripts\python.exe -m pytest -v

## Git
El repositorio público ignora models/*.joblib. No subir datasets ni modelos derivados sin confirmar permiso; entregar el artefacto junto al código por campus virtual o generarlo localmente. Si se reproduce el entrenamiento, añadir a .gitignore:

    docs/ml/voltaje/predicciones_test.csv

Preparar el commit con las rutas del parche (sin añadir artefactos privados):

    git add src/servidor/_voltaje.py src/servidor/motorML.py src/servidor/servicioAnalisis.py src/servidor/servicioMediciones.py src/cliente/_voltaje_vista.py src/cliente/vistaWeb.py scripts/entrenar_voltaje.py tests/test_prediccion_voltaje.py tests/test_panel_zoom.py docs/ml/voltaje docs/uso_ia/IA-010_prompt.md docs/uso_ia/IA-010_registro.md LEEME_PREDICCION_VOLTAJE.md
    git status
    git commit -m "Añadir regresión de voltajes a 60 segundos y visualización temporal"
    git push

No hay nuevas clases UML ni cambios de firmas, atributos de instancia o relaciones entre clases existentes. El contrato de los datos REST incluye la nueva clave pronosticosVoltaje. El diagrama de paquetes puede anotar los módulos auxiliares si representa componentes internos. Véase docs/ml/voltaje/informe.md.
