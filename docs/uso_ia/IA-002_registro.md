# IA-002 — Primera implementación completa (V1)

- Herramienta: ChatGPT (OpenAI), GPT-6.2. Temperatura y parámetros de muestreo no expuestos en la interfaz. Configuración de razonamiento no confirmada; no se inventa.
- Entradas: enunciado P2 aportado por el usuario, requisitos y decisiones P1 disponibles en la conversación, UML depurado, src.zip generado con StarUML y TTC_4.csv. Se reutilizaron LectorCSV, Dispositivo y ServicioMediciones de IA-001, completando sus métodos pendientes.
- Prompt literal: IA-002_prompt.md.
- Salida: código completo `src/`, `app_web.py`, scripts offline, modelos entrenados, datos y métricas, README. Se conserva el registro previo IA-001; las pruebas de aquella intervención no son el testing de la V1.
- Se utilizaron Python y el entorno de ejecución para generar los archivos, transformar los datos y entrenar/evaluar modelos. No se generaron ni ejecutaron pruebas unitarias, de integración o de sistema en IA-002. Streamlit no estaba instalado en el entorno: la interfaz y la API quedan pendientes de la fase de testing.
- No se modificó el UML. Se mantienen nombres y firmas públicas originales; se añaden atributos privados de composición para representar las dependencias y auxiliares privados/scripts, no clases de dominio nuevas. La carpeta con espacios se normaliza a `acceso_datos`.
- Resultados y limitaciones del ML: véase README y `docs/ml/metricas.json`. No se reajustó el umbral mirando el 20% final.
- Capturas de pantalla y respuesta completa de la conversación: deben ser aportadas por el grupo. El registro no sustituye esas evidencias.
- Revisión humana y correcciones manuales del grupo: pendientes de documentar por el equipo.
