# Administración

## Requisitos funcionales

| ID    | Requisito                                                                                                                                                                                                                        |
| ----- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-15 | La búsqueda global encuentra alumnos y grupos con consultas parciales que ignoran mayúsculas; la acción rápida permite buscar un alumno y elegir una de sus clases para registrar una ausencia.                                  |
| RF-16 | La administradora configura una política global con preaviso mínimo entero no negativo, inicialmente 24 horas, y un período entero positivo en días naturales, inicialmente 7 días; los cambios no son retroactivos.             |
| RF-17 | La administradora puede auditar y corregir errores, obtener copias semanales y exportaciones JSON; las correcciones conservan la trazabilidad, capacidad y derechos, y las copias y exportaciones son solo para administradoras. |

## Búsqueda y operación rápida

- La búsqueda global de la administradora encuentra alumnos por nombre o teléfono, y grupos por nombre, nivel o modalidad cuando corresponda.
- Las búsquedas admiten fragmentos de texto, no distinguen mayúsculas y minúsculas y se comportan igual con SQLite y PostgreSQL.
- La acción rápida de ausencia permite buscar al alumno, elegir una de sus clases y registrar la ausencia.

## Política del centro

La administradora configura una política global de recuperaciones:

- El preaviso mínimo para una ausencia es un número entero de horas no negativo; el valor inicial es 24 horas.
- El período para utilizar una recuperación es un número entero positivo de días naturales; el valor inicial es 7 días.
- Los cambios de política se aplican a ausencias registradas después del cambio. Las ausencias existentes conservan las condiciones que tenían al registrarse.

## Registro de cambios y datos

- Los registros de negocio pertinentes conservan quién los creó y quién realizó su última modificación.
- La administradora puede corregir errores administrativos. Cada corrección registra quién la hizo, cuándo y por qué, y conserva la trazabilidad histórica, la capacidad de las clases y la consistencia de los derechos de recuperación.
- Las administradoras pueden obtener copias de seguridad semanales y exportaciones JSON. Ambas funciones son exclusivas de la administradora.
- Los requisitos de copias semanales y exportación JSON son permanentes. Las decisiones técnicas sobre almacenamiento, restauración y estructura del JSON se dejan para la planificación de implementación; no se presupone una integración con Drive.

## Criterios de aceptación

- La búsqueda global encuentra alumnos y grupos con consultas parciales que ignoran mayúsculas y se comportan igual en SQLite y PostgreSQL.
- La acción rápida encuentra a un alumno y permite elegir la clase afectada antes de registrar su ausencia.
- La política valida los límites enteros indicados y no modifica las condiciones guardadas para ausencias anteriores.
- Las correcciones guardan actor, fecha y motivo sin romper el historial, el aforo ni los derechos de recuperación.
- Solo la administradora puede generar copias semanales y exportaciones JSON.
