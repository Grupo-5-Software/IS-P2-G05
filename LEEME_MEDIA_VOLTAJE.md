# Ajuste de visualización: medias de voltaje

Este parche requiere la versión que ya implementa la regresión numérica del voltaje (+60 s). Extraerlo en la raíz del repositorio y permitir la sustitución de los dos módulos del cliente. No sustituir app_web.py ni el backend, los modelos, datasets o UML.

## Uso

- Con Ambos canales y Ambos receptores, las cuatro mediciones reales permanecen visibles.
- Por defecto, dos curvas de predicción: media de R1 y R2 del canal A, y media de R1 y R2 del canal B.
- La casilla «Unificar predicción de voltaje en una sola media» permite mostrar la media de las cuatro señales seleccionadas.
- Si se filtra un canal o receptor, se usan exclusivamente las señales seleccionadas.
- Cada media se calcula sobre los pronósticos ya existentes, emitidos en el mismo instante y para el mismo horizonte. Si falta alguna de las señales requeridas se oculta esa media en ese instante, sin inventar datos.
- La evaluación individual de cada señal no cambia. Las marcas temporales se reajustan automáticamente con el zoom; en voltaje también hay subdivisiones menores. Seleccionar Individual para ver cada medición, no un promedio temporal de las observaciones.

## Ejecutar

No hace falta reentrenar ni volver a generar los CSV. Si el servidor ya está en ejecución no es necesario reiniciarlo para este cambio exclusivamente visual. Reiniciar o refrescar Streamlit:

    .\.venv\Scripts\python.exe -m streamlit run app_web.py

## Pruebas

    .\.venv\Scripts\python.exe -m pytest tests/test_media_prediccion_voltaje.py tests/test_prediccion_voltaje.py tests/test_panel_zoom.py -v

En el entorno de creación, 14 pruebas ejecutadas con unittest (Plotly 5.20.0, Streamlit simulado solamente para permitir la importación); comprobar la interacción visual real y realizar el testing de la aplicación con las dependencias del grupo.

## Git

    git add src/cliente/_voltaje_vista.py src/cliente/vistaWeb.py tests/test_media_prediccion_voltaje.py docs/testing/voltaje_media docs/uso_ia/IA-011_prompt.md docs/uso_ia/IA-011_registro.md LEEME_MEDIA_VOLTAJE.md
    git status
    git commit -m "Agrupar pronósticos de voltaje y mejorar eje temporal"
    git push

El UML no necesita rediseño: no hay clases ni relaciones nuevas. No se modifican firmas ni atributos.
