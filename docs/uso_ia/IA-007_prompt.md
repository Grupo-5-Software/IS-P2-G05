vale varias cosas , no se si me gusta demasiado como se permite ampliar una region simultaneamente , parece poco intuitivo y pesado , a lo mejor se podria hacer ampliando , o de otra forma. Otra cosa es que tocavia no entiendo como las incidencias y avisos se asignan al groundtruth o que significa que un aviso salga o no , osea como emparejarlas si es que es lo que hay que hacer o como funcione, luego ademas necesito realmente que la prediccion de los estados realmente se predigan bien , ya sea modificando el dataset creando una relacion entre saltos de voltaje o bloqueos o lo alguna columna o lo que tu creas que es mejor y justificable con eso ya que es importante para el profesor , te paso el correo que ha mandado:

Hola buenos días

Dado que hay varios grupos que no están haciendo totalmente bien las cosas y otros que sino aparecen por clase no se enteran de lo que sucede, aclaro algunos aspectos esenciales:

-La gráfica principal a mostrar es la de cambios de estado, no de voltajes. Es la gráfica principal a predecir de manera que debe mostrar dos lineas claras que son las el voltaje real y la predicción.

-Si las ventanas de tiempo son demasiado amplias, no es posible observar la predicción, es decir, hay que seleccionar aquellas ventanas de tiempo donde haya cambios de estado de 1 a 0 y de 0 a 1 y tomar suficientes marcas de tiempo por minuto para observar los cambios y la predicción

-Sino es posible predecir las incidencias como la de voltajes al menos hay que indicar cuantas hay, su tipo y cuando se producen.

-El testing del código cuenta un 40% de la nota. Es decir, hay que explicar bien como se ha hecho y solucionado que errores y como

-El rediseño del UML en base al código debe indicar claramente que clases y componentes son nuevos, cuales desaparecen y que relaciones se han cambiado, eliminado o añadido. Se puede añadir una tabla resumen de los cambios. Las clases que no contengan los atributos y métodos se dan por inválidas.

Saludos

Rafa
