# Administración

## Requisitos funcionales

| ID    | Requisito                                                                                                                                                                                                                                            |
| ----- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-15 | La búsqueda global encuentra alumnos y grupos con consultas parciales que ignoran mayúsculas; la acción rápida permite buscar un alumno y elegir una de sus clases para registrar una ausencia.                                                      |
| RF-16 | La administradora configura una política global con preaviso mínimo entero no negativo, inicialmente 24 horas, y un período entero positivo en días naturales, inicialmente 7 días; los cambios no son retroactivos.                                 |
| RF-17 | La administradora puede auditar y corregir errores, descargar copias de negocio semanales y exportaciones Excel/JSON; las correcciones conservan la trazabilidad, capacidad y derechos, y las descargas solo están disponibles para administradoras. |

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

### Correcciones administrativas

- La baja de un alumno también exige motivo y registra actor, hora del servidor y estado anterior/nuevo del alumno y sus asignaciones dentro de la transacción que desactiva la cuenta y conserva el historial.

- La administradora puede corregir nombre/teléfono del alumno y datos de grupos conservando sus identificadores y referencias. Los cambios de horarios no reescriben clases históricas, manuales o vinculadas a reservas.
- Una ausencia aceptada con un derecho sin usar (disponible o vencido) y sin reserva de recuperación se puede revocar. En una operación atómica, la ausencia pasa de aceptada a revocada, el derecho de disponible o vencido a revocado y se restaura la plaza de la clase original. Si restaurarla supera el aforo, la corrección completa se rechaza. No se elimina la fila ni su historial.
- Si la corrección incluye registrar la ausencia correcta, esta se valida con el flujo normal y la política aplicable en ese registro; solo una ausencia elegible crea un derecho. Si el reemplazo incluido no es elegible, se rechaza toda la operación combinada; la corrección separada de revocación sigue disponible si cumple sus propias reglas. No se permite backdating, transferencia ni creación manual de derechos. Una ausencia con derecho consumido o reserva asociada no se puede revocar. El derecho vencido pero no usado se puede revocar, sin reactivarlo.
- La administradora puede corregir una reserva de recuperación confirmada y futura cambiando solo su sesión de destino por otra futura elegible del mismo tipo, dentro del período original, posterior al fin de la clase original si es la misma fecha, y con plaza disponible. La reserva conserva ID y estado (confirmada → confirmada); el derecho permanece consumido. En una transacción, la plaza anterior se libera y la nueva se ocupa. No se cambia el alumno, la ausencia de origen ni el derecho; no se puede modificar un derecho consumido ni una reserva cuya sesión haya empezado o terminado. La alumna no puede cancelar reservas confirmadas.
- Las correcciones de perfil conservan identificadores, vínculo de cuenta y referencias históricas. Las de grupo preservan sus identificadores y sesiones pasadas, manuales o vinculadas; un aforo no puede quedar bajo la ocupación existente. Ninguna corrección desplaza participantes para forzar capacidad.
- Cada corrección registra actor obtenido del backend, fecha y hora generadas por el servidor, motivo obligatorio y valores anteriores/nuevos. El cambio de negocio, efectos en plazas/derechos y auditoría append-only son atómicos; ante conflicto no se aplica ninguno. Las correcciones conservan identificadores e historial.
- Las ediciones habituales de perfil de alumno —incluidas sus asignaciones— y de grupo usan la misma auditoría atómica: el backend obtiene el actor, exige el motivo y guarda los valores anteriores y nuevos en el mismo cambio. Ninguna ruta de edición puede omitir el evento.

### Copias de seguridad y exportación

La sección de administración se llama **Copias de seguridad y exportación** y ofrece dos descargas bajo demanda:

1. **Excel (.xlsx):** un libro con hojas separadas por entidad de negocio (cuentas de aplicación sin UUID Auth, alumnos, grupos, horarios, asignaciones, sesiones, ausencias, derechos, reservas y festivos), más hojas para ajustes y auditoría, con identificadores y relaciones pertinentes.
2. **JSON versionado:** copia de negocio con versión de esquema, fecha de generación, identificadores estables, relaciones, ajustes e historial de auditoría necesarios para restaurar esos datos.

Ambos archivos incluyen una marca temporal en el nombre y se generan desde una instantánea consistente que no mezcla escrituras concurrentes. Incluyen los datos de cuenta necesarios para volver a vincular registros —identificador interno estable, alumno relacionado, correo de inicio de sesión y estado previo como dato informativo—, pero no incluyen UUID Auth reemplazables, contraseñas, hashes, tokens, claves ni secretos de infraestructura. El correo es dato personal y el archivo se protege como tal. El Excel escribe todo texto aportado por usuarios como texto literal; las exportaciones no generan fórmulas.

La sección es adaptable a móvil y escritorio y presenta estados de carga, descarga correcta y error. La autorización se aplica en el backend para ambas rutas.

La administradora descarga manualmente un JSON cada semana y conserva las cuatro copias más recientes en una ubicación local o en la nube protegida. Es responsable de limitar el acceso, proteger las copias y eliminarlas de forma segura cuando dejen de ser necesarias. No hay programación automática ni integración con almacenamiento externo.

El procedimiento documentado permite restaurar los datos de negocio desde JSON en un esquema PostgreSQL migrado y vacío, preservando IDs, relaciones y auditoría; si el destino tiene datos de negocio, el procedimiento aborta y no los borra ni mezcla. Las cuentas se restauran desactivadas y sin UUID Auth. El estado exportado sirve como referencia para la revisión, nunca como autorización por sí solo. Si la copia contiene una fila Administradora, el operador la vuelve a vincular con una cuenta Auth verificada por correo, conservando el ID interno y exigiendo cambio inicial de contraseña; si no existe, aprovisiona manualmente la primera cuenta. Después, la Administradora recrea y vincula cuentas Auth de alumnos verificando ID interno y correo. El backend asigna rol/estado y exige cambio de contraseña inicial antes de permitir las rutas de negocio. El JSON no restaura Auth, configuración del proyecto ni infraestructura Supabase; esos elementos requieren recuperación de operador separada. No se requiere una interfaz de restauración.

## Criterios de aceptación

- La búsqueda global encuentra alumnos y grupos con consultas parciales que ignoran mayúsculas y se comportan igual en SQLite y PostgreSQL.
- La acción rápida encuentra a un alumno y permite elegir la clase afectada antes de registrar su ausencia.
- La política valida los límites enteros indicados y no modifica las condiciones guardadas para ausencias anteriores.
- Las correcciones admitidas aplican exactamente las transiciones descritas, verifican capacidad/tipo/plazo, conservan historial y rechazan cambios de derechos consumidos, sin cambios parciales ni auditoría parcial.
- Las dos descargas tienen prueba positiva de acceso Administradora y denegación para Alumno; las pruebas cubren cada entidad/ajuste/auditoría, relaciones, nombre de archivo, instantánea consistente, estado de UI y cadenas que podrían causar fórmula o enlace en Excel.
- La exportación JSON puede restaurarse en una base PostgreSQL aislada con los IDs/relaciones intactos, dejando las cuentas sin acceso hasta volver a vincularlas de forma segura.
- Solo la administradora puede descargar el Excel y el JSON versionado; la rutina manual retiene las últimas cuatro copias JSON semanales.
