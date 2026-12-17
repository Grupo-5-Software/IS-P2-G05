# Registro de IA: ajuste de visualización del voltaje

Fecha: 17/12/2026. Herramienta: ChatGPT (GPT-6.2), temperatura no expuesta. Identificador sugerido IA-011; adaptar al registro correlativo del grupo.

Se modifican únicamente src/cliente/_voltaje_vista.py y src/cliente/vistaWeb.py. Las cuatro predicciones de regresión originales se conservan; las curvas discontinuas visualizan su media aritmética por canal A/B o, mediante la casilla de la interfaz, una media global. Se respeta el filtro de canal y receptor. No se promedian instantes distintos ni se sustituyen valores ausentes por ceros. Una agregación solo se emite si existen todas las predicciones seleccionadas; se mantienen los huecos temporales. Las métricas se siguen calculando individualmente. No se alteran modelos, datasets, detección, suscripciones, predicción de estado ni contrato de la API. Más marcas automáticas en los ejes temporales y subdivisiones menores en voltajes; el zoom no modifica las mediciones ni la escala vertical.

El nuevo código no incorpora clases ni altera firmas/atributos de VistaWeb; agrega una función auxiliar privada al módulo visual. No requiere rediseño estructural UML.

La salida de IA incluye el código de los dos módulos, pruebas adicionales, registro de ejecución y demostración HTML. El grupo debe revisar manualmente el resultado, comprobar Streamlit y registrar las capturas correspondientes.
