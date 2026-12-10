Dados el enunciado de la Práctica 2, los requisitos, el diseño UML, las clases Python generadas mediante StarUML y el dataset `TTC_4.csv`, desarrolla una primera versión completamente funcional del sistema.

**Implementación:**

- Implementa las ocho clases y todos sus métodos, respetando exactamente sus nombres, firmas, constructores, atributos, responsabilidades y relaciones. No realices ningún rediseño. Utiliza funciones auxiliares privadas cuando sea necesario.
- Adapta el CSV mediante pandas, conservando los estados, voltajes, tiempos, dispositivos y canales.
- Implementa la comunicación HTTP/REST mediante FastAPI y la interfaz web mediante Streamlit y Plotly.
- Implementa la detección, predicción, publicación, suscripción y visualización de incidencias según los requisitos y el diagrama de secuencia.

**Machine Learning:**

- Conserva el CSV original y realiza una división cronológica 80/20 antes de generar incidencias sintéticas independientes en ambos conjuntos.
- Simula saltos de al menos 0,5 V, precedidos en algunos casos por inestabilidad o deriva, y bloqueos superiores a 120 segundos, precedidos en algunos casos por pérdidas intermitentes de mediciones. Incluye también incidencias repentinas y degradaciones sin incidencia posterior.
- Utiliza semillas reproducibles, registra las incidencias generadas y conserva los rangos de voltaje y la estructura temporal del dataset.
- Implementa dos clasificadores Random Forest, uno por incidencia, y compáralos con regresión logística mediante validación temporal dentro del entrenamiento. Predice incidencias en los próximos 60 segundos utilizando exclusivamente características históricas de ventanas de 30, 60 y 120 segundos, evitando fugas de información.
- Realiza las predicciones sobre el 20 % reservado, distinguiendo los resultados reales de los sintéticos y documentando sus limitaciones.

**Entrega:**

Proporciona el código fuente completo, los scripts de generación y entrenamiento, las dependencias, las instrucciones de ejecución y una breve justificación de las decisiones adoptadas.

No generes ni ejecutes todavía pruebas unitarias, de integración o de sistema. El testing del software y el posible rediseño se realizarán en la siguiente fase.
