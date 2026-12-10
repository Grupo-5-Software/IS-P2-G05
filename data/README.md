# Datos locales

- `raw/TTC_4.csv`: original del profesor; no modificar ni redistribuir sin permiso.
- `processed/`: separación cronológica original 80/20.
- `synthetic/`: copias semisintéticas, manifiesto CSV y metadatos de generación.

Los CSV se ignoran en Git, pero se conservan completos en la copia local. Tras clonar, colocar el fichero autorizado `TTC_4.csv` en `data/raw/` y ejecutar `python -m scripts.generar_dataset --csv data/raw/TTC_4.csv` desde la raíz con las dependencias instaladas. No modificar los archivos de evidencia histórica. Para reproducir V2 se necesitan también los modelos y resultados de entrenamiento (ver README raíz).
