# Agenda

## 2. Requisitos funcionales

| ID     | Requisito                                                                                                                                                                                               |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-05  | La agenda permite consultar clases por fecha o semana, con hora, grupo, nivel, modalidad, capacidad total, plazas reservadas y disponibles, ausencias y recuperaciones.                                 |
| RF-06  | Las plazas reservadas se calculan a partir de las asignaciones, descontando ausencias aceptadas y sumando recuperaciones confirmadas. La ocupación nunca puede superar la capacidad de la clase.        |
| ACC-01 | El alumno puede consultar sus propias clases y reservas y ver la capacidad total, las plazas reservadas y disponibles de cada clase, sin nombres, teléfonos ni reservas individuales de otras personas. |

## 3. Reglas de negocio

- La capacidad se valida al modificar asignaciones, registrar ausencias o confirmar recuperaciones. Los cambios de plazas se aplican de forma consistente para evitar sobreocupación.
- Revocar una ausencia errónea restaura la plaza de la clase original; se rechaza atómicamente si la ocupación superaría el aforo. Corregir una recuperación confirmada futura libera la plaza anterior y ocupa la nueva en una sola transacción, sin modificar el derecho consumido.
- La agenda administrativa puede mostrar los detalles necesarios para gestionar el centro. La vista del alumno solo muestra sus datos y reservas individuales; los totales agregados de capacidad y plazas se muestran para cada clase.

## 4. Modelo de información

- **Sesión:** ID, grupo, fecha, hora de inicio, duración cuando está especificada, aforo aplicable y disponibilidad en el calendario. Conserva el nivel y la modalidad con los que se creó.

## 5. Flujos principales

### Agenda

La administradora navega por fecha o semana. Cada clase muestra hora, grupo, nivel, modalidad y ocupación numérica, como «7 de 10 · 3 plazas libres». Puede abrir el detalle para consultar participantes, ausencias y recuperaciones e iniciar las acciones disponibles. El alumno consulta sus propias clases y reservas y puede ver, para cada clase, los totales de capacidad, plazas reservadas y disponibles, sin los datos identificativos ni las reservas individuales de otros alumnos.

## 8. Criterios de aceptación

4. La agenda de administración muestra clases con hora, grupo, nivel, modalidad, participantes, ocupación y plazas libres; el alumno ve sus datos y los totales de capacidad de las clases sin información personal de terceros.
5. La ocupación nunca supera la capacidad y las clases completas se identifican con texto y número.
