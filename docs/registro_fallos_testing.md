# Registro de defectos y resultados de testing

Este índice recoge únicamente hechos respaldados por los registros existentes. No presenta ejemplos de la plantilla anterior como defectos comprobados.

| ID | Hallazgo | Resolución o estado |
|---|---|---|
| D-01 | V1: los avisos devueltos por el análisis no aparecían en la consulta gráfica del mismo instante fuera de la rejilla de 10 s. | V2 recupera la última emisión causal en (t-10 s,t]. La prueba de regresión pasa según el registro IA-004. |
| D-02 | Durante V2: pérdida de zona horaria explícita al representar determinados timestamps en Plotly. | Conversión a ISO 8601 con offset UTC; corregido según la regresión registrada. |
| T-01 | Durante V2: el test del manifiesto de V1 no contemplaba ocupaciones artificiales. | Se actualizó la expectativa por el nuevo escenario; no es un defecto funcional de V1. Se conserva la prueba original en el ZIP IA-003. |
| ML-01 | V1: 0/15 saltos y 0/15 bloqueos semisintéticos anticipados. | V2: 2/15 saltos y 10/15 bloqueos en escenarios nuevos. No es una comparación controlada sobre los mismos eventos. Sigue sin demostrarse generalización a averías reales. |
| ML-02 | V2: 0/11 entradas de ocupación evaluables anticipadas. | Pendiente; no debe presentarse como resuelto. Las 12/12 salidas anticipadas son un resultado distinto. |
| V-01 | Validación visual de Streamlit y StarUML no realizada en el entorno de IA. | Pendiente de comprobación local por el grupo. |

## Resultados históricos (no ejecutados de nuevo durante la organización)

- IA-001: 49 superadas. [Log](testing/IA-001_ejecucion_01.txt).
- IA-003 / V1: 73 superadas, 1 fallida, 1 omitida; cobertura 83 %. [Informe](testing/V1/IA-003_informe.md) y [log](testing/V1/IA-003_resultados.txt).
- IA-004 / V2: 84 superadas, 0 fallidas, 1 omitida; cobertura 87 %. [Informe](testing/V2/IA-004_informe.md) y [log final](testing/V2/IA-004_regresion.txt).

El tester debe ejecutar las pruebas en su entorno, revisar la cobertura y las expectativas, realizar las comprobaciones manuales de aceptación y registrar sus resultados reales. El enunciado permite un único rediseño; cualquier corrección posterior debe documentarse sin alterar el histórico.

Hallazgo de organización IA-005: el borrador inicial `test_sistema.py` importa módulos inexistentes en V2. Se ha archivado intacto con su generador en `historico/tests_iniciales/` y se ha delimitado la suite activa mediante `pytest.ini`. Es una incompatibilidad identificada por inspección estática, no una nueva ejecución ni un defecto funcional demostrado.
