# IS-P2-G05 — V2: desarrollo, rediseño y regresión

Universidad Rey Juan Carlos · Ingeniería del Software · Práctica 2 (2026–2027).

**Demostración académica local, no validada para decisiones ferroviarias reales.** V2 conserva las ocho clases y 25 métodos públicos de P1, corrige D-01, añade pronósticos de ocupación futura y conserva la detección y predicción de ambos tipos de incidencia. La copia local completa incluye modelos entrenados; no hace falta volver a entrenarlos si están disponibles. El clon de GitHub no incluye los datos ni modelos ignorados. La anticipación de entradas en ocupación sigue siendo insuficiente; véanse resultados y límites en `docs/ml/informe_V2.md`.

## Ejecutar en Windows (PowerShell)

Abrir una terminal en la raíz de `IS-P2-G05` (la carpeta que contiene `app_web.py`). Se utilizó Python 3.13.5 y scikit-learn 1.8.0. Cargar solo los ficheros joblib de confianza incluidos en esta entrega.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Terminal 1 (servidor, un proceso):

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.servidor.app:app --host 127.0.0.1 --port 8000
```

Terminal 2 (cliente, desde la raíz):

```powershell
.\.venv\Scripts\python.exe -m streamlit run app_web.py
```

Interfaz: http://localhost:8501 · API: http://127.0.0.1:8000/docs.

Subir `data/raw/TTC_4.csv` para analizar datos originales. Para demostrar la simulación y las predicciones, reiniciar el servidor y subir `data/synthetic/test_synthetic.csv` (no importar encima del CSV original del mismo circuito). Seleccionar dispositivo `7` e indicar este intervalo UTC, correspondiente al primer episodio de ocupación con entrada y salida evaluables en el experimento reservado:

- Inicio: `2025-04-24T11:27:56Z`
- Fin exclusivo: `2025-04-24T11:34:36Z`

Pulsar «Analizar y mostrar resultados»; marcar «Ver mediciones individuales» si se desea detalle. La gráfica naranja muestra el estado pronosticado a +60 s en el instante de emisión, y su fecha objetivo aparece al pasar el cursor. La gráfica azul conserva las observaciones en sus fechas reales. También se ofrece la opción de mostrar los pronósticos en su instante objetivo. La demo interactiva exportada con Plotly se abre directamente en `docs/ml/demo_estado.html`. Es una salida real del código y los modelos; no es una captura de Streamlit.

No hay autenticación, persistencia en disco ni ingestión en tiempo real; los resultados residen en memoria mientras el servidor está activo. No se inventan idVia o posición si el CSV no los proporciona. Se recomienda analizar intervalos en vez de todo el fichero por el volumen de datos gráficos.

## Código y arquitectura

- `src/acceso_datos/lectorCSV.py`: importación y validación CSV, conserva cada canal y receptor, UTC y valores ausentes.
- `src/servidor/`: las seis clases originales, detección exacta por reglas y predicción ML, coordinación, publicaciones, suscripciones, API. `_series.py` y `_serializar.py` son funciones de apoyo sin nuevas clases de dominio.
- `src/cliente/vistaWeb.py`: interfaz HTTP y Plotly. `app_web.py` y `src/servidor/app.py` son adaptadores/arranque.
- `uml/UML_P2_G05_depurado.mdj`: modelo P1 sin cambios; `uml/UML_P2_G05_V2.mdj`: único rediseño documentado. La prueba estática comprueba las ocho clases, sus miembros, las firmas originales y la conservación del diagrama de secuencia. Revisar visualmente el MDJ con StarUML antes de entregar.
- `models/random_forests.joblib`: tres Random Forest seleccionados por validación temporal. Las puntuaciones no están calibradas.
- `historico/`: ZIP original de V1 y testing IA-003, íntegros en la copia local; se excluyen del repositorio remoto por contener datos o evidencias locales.

Los endpoints y firmas públicas se mantienen. `analizar` y `consultarGráfica` devuelven `detectadas` y `predichas`; los pronósticos de ocupación se distinguen mediante `tipo=estado_ocupacion` e incluyen `estadoPredicho`, `estadoObservado`, `emitidaEn`, `objetivoEn`, `probabilidadOcupacion`. Los pronósticos de estado **no** son incidencias y no se publican ni se permiten como tipo de suscripción. `status` conserva 0 ocupada y 1 libre. En `MotorML` la detección por umbrales sigue siendo determinista, la predicción usa ML.

## Reproducir el experimento

```powershell
.\.venv\Scripts\python.exe -m scripts.generar_dataset --csv data/raw/TTC_4.csv
.\.venv\Scripts\python.exe -m scripts.entrenar_modelos
.\.venv\Scripts\python.exe -m scripts.exportar_demo
```

No es necesario repetir estas operaciones para utilizar los modelos adjuntos a la copia local. En un clon limpio de GitHub hay que obtener el CSV autorizado y copiar los modelos de confianza o reproducir la generación y el entrenamiento antes de usar las predicciones y la suite completa. La generación es reproducible con semillas fijas. El corte 80/20 se hace antes de simular; `data/processed` contiene los datos originales divididos y `data/synthetic` las copias con fallos y ocupaciones. No se utiliza el manifiesto como característica de entrada. La simulación se diseña para cubrir distintos escenarios, no para reproducir la tasa real de averías. Se conservan las métricas de los resultados desfavorables.

## Testing

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:TTC_CSV = "$PWD\data\raw\TTC_4.csv"
.\.venv\Scripts\python.exe -m pytest -v --cov=src --cov-branch --cov-report=term-missing
```

`docs/testing/V2/IA-004_regresion.txt` conserva la última ejecución; también se conservan las ejecuciones preliminares y el histórico IA-003. La prueba de disponibilidad de Streamlit se omitió en el entorno de ejecución; la generación de las trazas se verificó con Plotly real y un adaptador mínimo de Streamlit. Probar manualmente la interfaz con Streamlit instalado antes de entregar.

## Documentación

- `docs/redisenio/IA-004_redisenio.md`: cambios del código y UML.
- `docs/ml/informe_V2.md`: metodología, comparación, resultados reales y limitaciones.
- `docs/uso_ia/IA-004_prompt.md` y `IA-004_registro.md`: entrada literal y registro. Conservar respuesta completa de la conversación y capturas reales; no se han inventado capturas.
- `docs/testing/V2/IA-004_informe.md`: resolución de los defectos y regresión.

No publicar el dataset o los modelos en un repositorio público sin permiso sobre su redistribución. El `.gitignore` excluye datos y artefactos generados.

## Organización y estado de validación

- `docs/registro_ia.md`: índice de intervenciones IA y evidencias pendientes.
- `docs/registro_fallos_testing.md`: registro real de defectos y limitaciones, con referencias a los logs.
- `docs/testing/V1/` y `docs/testing/V2/`: evidencias por versión; `tests/` contiene la suite vigente V2.
- `docs/ml/V1/`: log preliminar histórico de V1; los resultados actuales de V2 están directamente en `docs/ml/`.
- Los tests ya se han generado y ejecutado en las fases anteriores. La validación independiente por el tester del grupo aún está pendiente. La organización del repositorio no modifica el código ni vuelve a ejecutar las pruebas.
- No incluir datos, modelos ni capturas personales en GitHub sin autorización. Un clon remoto es distinto de la entrega local completa: consultar `data/README.md` y `models/README.md`. Revisar también si la publicación de metadatos y resultados derivados está autorizada.

La configuración `pytest.ini` limita la recogida por defecto a `tests/` y excluye `historico/`. Los dos archivos de pruebas iniciales incompatibles con la implementación se conservan en `historico/tests_iniciales/` sin modificar; véase su README.
