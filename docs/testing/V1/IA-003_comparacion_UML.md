# Comparación estática de StarUML con V1

## LectorCSV
Firmas originales conservadas: __init__(self), leer(self, csv, contexto).
Atributos originales: ninguno.
Atributos añadidos: ninguno.
Métodos añadidos: ninguno.

## VistaWeb
Firmas originales conservadas: __init__(self), importarCSV(self), solicitarAnalisis(self), suscribirse(self, tipo), dibujarLineas(self, datos).
Atributos originales: ninguno.
Atributos añadidos: _url.
Métodos añadidos: _pedir(self, metodo, ruta, **kwargs), _tiempo(self).

## APIREST
Firmas originales conservadas: __init__(self), importar(self, csv, contexto), analizar(self, idDispositivo, tiempo), suscribir(self, idGestor, tipo), consultarGráfica(self, dispositivo, tiempo), consultarPublicaciones(self, idGestor).
Atributos originales: ninguno.
Atributos añadidos: _analisis, _canal, _mediciones.
Métodos añadidos: ninguno.

## CanalIncidencias
Firmas originales conservadas: __init__(self), publicar(self, Incidencia), suscribir(self, idGestor, tipo), consultarPublicaciones(self, idGestor).
Atributos originales: publicaciones, suscripciones.
Atributos añadidos: ninguno.
Métodos añadidos: ninguno.

## Dispositivo
Firmas originales conservadas: __init__(self), registrarMediciones(self, datos), obtenerMediciones(self, tiempo), registrarResultados(self, detectadas, predichas), consultarResultados(self, tiempo).
Atributos originales: id, idVia, incidencias, mediciones, posicionMetros, predicciones.
Atributos añadidos: ninguno.
Métodos añadidos: ninguno.

## MotorML
Firmas originales conservadas: __init__(self), detectar(self, serie, tiempo), predecir(self, serie, tiempo), esBloqueo(self, duracion), esSalto(self, anterior, actual).
Atributos originales: modeloEntrenado.
Atributos añadidos: ninguno.
Métodos añadidos: ninguno.

## ServicioAnalisis
Firmas originales conservadas: __init__(self), analizar(self, dispositivo, tiempo).
Atributos originales: ninguno.
Atributos añadidos: _canal, _mediciones, _motor.
Métodos añadidos: ninguno.

## ServicioMediciones
Firmas originales conservadas: __init__(self), importar(self, csv, contexto), datosGrafica(self, dispositivo, tiempo), obtenerDispositivo(self, id).
Atributos originales: dispositivos.
Atributos añadidos: ninguno.
Métodos añadidos: ninguno.
