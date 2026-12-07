# Plan: especificación del producto multi-user

## Alcance

Actualizar el resumen y las fichas para que describan el producto objetivo de `intent.md` después de integrar el cambio multi-user. La intención es la fuente de los nuevos roles, flujos y reglas; se conservan las reglas anteriores cuando la intención no las reemplaza.

## Pasos

1. Actualizar `docs/spec.md` como resumen e índice del producto con roles de administradora y alumno.
2. Revisar las fichas existentes y añadir las áreas de usuarios y acceso, y administración.
3. Incorporar en las áreas correspondientes cuentas autenticadas, privacidad por alumno, búsqueda, clases puntuales y recurrentes, política configurable de recuperaciones, derechos y vencimientos, festivos informativos, auditoría, copias semanales y exportación JSON.
4. Aplicar la identidad visual y las pautas de accesibilidad de `.agents/skills/brand/SKILL.md`, sin trasladar a la especificación de producto las restricciones de la skill que la intención reemplaza.
5. Registrar el estado y revisar consistencia, enlaces y cobertura de cada requisito y criterio de la intención.

## Decisiones para planificación de implementación

Los requisitos de copias semanales y exportación JSON permanecen en el producto. La planificación de implementación decidirá el almacenamiento de las copias, cómo se restauran y la estructura JSON. Esas decisiones técnicas no deben eliminar ni rebajar las funciones requeridas.

La baja de un alumno desactiva su acceso y conserva el registro y el historial de negocio. La baja no borra datos históricos.

## Fase

Esta tarea se limita a Plan/Design y a la documentación de producto y arquitectura. No iniciar Build ni modificar código hasta completar y revisar la alineación con la skill de marca.

## Verificación

Comprobar manualmente que el índice apunta a cada ficha y que la intención, la especificación, `docs/TECH_STACK.md` y la skill de marca cubren los resultados, restricciones y criterios de éxito acordados. No ejecutar pruebas automatizadas: el cambio afecta únicamente documentación.
