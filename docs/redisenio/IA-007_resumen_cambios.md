# Resumen explícito del rediseño y de las correcciones posteriores
Comparación de `uml/UML_P2_G05_depurado.mdj` frente a `uml/UML_P2_G05_V2.mdj`: ocho clases en tres paquetes, 25 operaciones públicas, 12 dependencias (incluidas las dos parejas repetidas del modelo original). Comparación de IDs, origen y destino de las 12 dependencias: idénticos. No desaparecen clases ni paquetes; no se añaden clases ni paquetes; no se eliminan ni cambian relaciones. Los dos MDJ permanecen idénticos byte a byte a los incluidos en IS-P2-G05_organizado.zip. Revisión visual en StarUML pendiente.

| Clase | Cambio de miembros UML P1 → V2 | Ajuste IA-007 de código |
|---|---|---|
| VistaWeb | `_url: str`, `_pedir(metodo,ruta,kwargs)`, `_tiempo()` privados | `dibujarLineas` prioriza dos líneas de estado, voltajes opcionales |
| APIREST | `_mediciones`, `_analisis`, `_canal` privados tipados | Ninguno |
| ServicioAnalisis | `_motor`, `_mediciones`, `_canal` privados tipados | Usa sensor anterior opcional mediante la dependencia existente a ServicioMediciones y pasa datos al MotorML mediante la serie |
| MotorML | Ningún nuevo miembro | `predecir` selecciona HGB de estado si existe sensor explícitamente simulado; mantiene el predictor de un circuito y los dos de incidencias |
| Dispositivo | Ningún nuevo miembro | Ninguno |
| ServicioMediciones | Ningún nuevo miembro | Ninguno en IA-007; IA-006 incorporó cobertura temporal en datosGrafica |
| LectorCSV | Ningún nuevo miembro (clase sin estado interno, conserva leer) | Ninguno |
| CanalIncidencias | Ningún nuevo miembro | Ninguno |

## Componentes de implementación (no nuevas clases arquitectónicas)
- Nuevos: `src/cliente/_vista_estado.py` (episodios, trazado, horizonte de avisos); `src/servidor/_multicircuito.py` (variables causales del sensor opcional); `scripts/escenario_multicircuito.py` (simulación y entrenamiento offline); nuevos datos/modelo y seis pruebas.
- Modificados: `app_web.py`, `VistaWeb`, `ServicioAnalisis`, `MotorML`; documentación y .gitignore. Se conservan también los módulos auxiliares y ajustes previos de IA-006.
- Eliminados: ninguno. Ninguna relación UML añadida/eliminada/cambiada.

La firma pública y los atributos de las clases no varían; la regresión existente compara los miembros de Python contra el UML. Las nuevas funciones auxiliares son funciones de módulo dentro de los paquetes existentes. El diagrama de secuencia conserva las operaciones existentes; en la explicación de la secuencia se debe mencionar la consulta opcional al servicio de mediciones para recuperar el sensor simulado.
