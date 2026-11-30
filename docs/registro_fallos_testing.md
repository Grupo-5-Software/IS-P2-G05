# Registro de Testing (v1 -> v2)

| ID Test | Versión | Descripción del fallo detectado | Causa raíz | Solución aplicada en v2 | Estado |
| :--- | :--- | :--- | :--- | :--- | :--- |
| TEST-01 | v1 | *Ej: KeyError al leer timestamps con canales a y b simultáneos* | *El CSV tiene 2 instantes con 5 filas en lugar de 3* | *Agrupación por timestamp antes de pivotar en LectorCSV* | Resuelto |
| TEST-02 | v1 | *Ej: El modelo ML nunca predecía bloqueo prolongado* | *Dataset sin cortes > 120s y desbalanceo 99,7%* | *Ajuste de umbral / inyección sintética en train (80%)* | Resuelto |