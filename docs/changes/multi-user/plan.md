# Plan: dividir la especificación por área

## Alcance

Conservar `docs/spec.md` como resumen e índice y mover el detalle actual a fichas en `docs/specs/`. La tarea reorganiza la documentación sin cambiar requisitos, reglas de negocio, decisiones pendientes ni código.

## Pasos

1. Separar el contenido existente entre alcance general, alumnos, grupos y horarios, agenda, ausencias y recuperaciones, calendario del centro, apariencia, interfaz y accesibilidad, y diseño técnico.
2. Conservar el texto funcional original en las fichas y ajustar únicamente los enlaces relativos que cambien al moverlos.
3. Actualizar `AGENTS.md` para consultar primero el resumen y después solo las áreas afectadas, y mantener esas fichas al día dentro del mismo cambio.
4. Actualizar `docs/REVIEW.md` para que las revisiones comparen el cambio con las fichas de área pertinentes.
5. Registrar la reorganización en `docs/STATUS.md` y revisar el diff, los enlaces y la presencia de todos los identificadores y decisiones.

## Verificación

Comprobar manualmente que el índice apunta a cada ficha y que el contenido detallado se conserva. No ejecutar pruebas automatizadas: el cambio afecta únicamente documentación.
