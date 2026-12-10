# IA-004 — Regresión y defectos de V2

V1 intacta: 73 superadas, 1 fallida, 1 omitida; cobertura 83 % (IA-003).

D-01: se obtenían predicciones en la rejilla de 10 s pero la consulta exacta buscaba igualdad de timestamp. V2 cambia `Dispositivo.consultarResultados` para que una consulta exacta t recupere las predicciones emitidas en (t-10 s,t]. Se mantiene la fecha de emisión original y no se incluye una emisión futura ni obsoleta. La prueba original de D-01 ahora pasa y se añade una prueba de fronteras temporales.

Regresión preliminar: 73 superadas, 1 fallida y 1 omitida; el fallo corresponde al antiguo test de manifiesto que solo admitía dos tipos de escenario y debe incluir las nuevas ocupaciones. Se preserva la prueba original en el ZIP IA-003, se actualiza la expectativa para la especificación de V2. No se modifica la expectativa de D-01.

Segunda ejecución: 82 superadas, 1 fallida y 1 omitida. Plotly convertía un Timestamp de pandas en datetime64 sin zona explícita; se corrige pasando fechas ISO 8601 con offset UTC en las líneas de la gráfica. El test comprueba el instante de emisión y el objetivo +60 s. La siguiente ejecución dio 83 superadas y 1 omitida.

Última ejecución: 85 pruebas recopiladas, 84 superadas, 0 fallidas, 1 omitida (Streamlit no instalado), 9,22 s y cobertura combinada de líneas/ramas del 87 %. Se añade la comprobación estática de correspondencia entre ocho clases y miembros UML, firmas y diagrama de secuencia. Se conserva el registro íntegro en IA-004_regresion.txt y las ejecuciones preliminares. Se ejecutaron tests de datos reales, causalidad, API/integración, umbrales, nuevas etiquetas, abstención ante datos ausentes y trazado real de Plotly mediante stub de Streamlit. También se exportó una demo de un episodio semisintético con la implementación de VistaWeb y las clases reales.

No se ha arrancado Streamlit ni revisado su interacción visual real. Se debe instalar, iniciar servidor y cliente y realizar la comprobación manual por el tester del grupo, incluyendo carga de CSV, análisis, línea de estado, zoom, suscripciones y publicaciones. No se ha abierto gráficamente el MDJ. La cobertura no garantiza ausencia de defectos. Las métricas de ML no son pruebas unitarias aprobadas: la anticipación de entradas sigue siendo insuficiente.
