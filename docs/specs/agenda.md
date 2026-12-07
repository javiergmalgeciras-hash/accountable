# Agenda

## 2. Requisitos funcionales

| ID    | Requisito                                                                                                                                                         |
| ----- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-05 | La agenda permite consultar sesiones por fecha y grupo, con hora, nivel, modalidad, lista de alumnos, ausencias, recuperaciones, ocupación y plazas libres.       |
| RF-06 | La ocupación se calcula a partir de las asignaciones, descontando las ausencias aceptadas y sumando las recuperaciones confirmadas. Nunca puede superar el aforo. |

## 3. Reglas de negocio

7. El aforo se valida al modificar asignaciones, registrar ausencias o confirmar recuperaciones. Los cambios de plazas se aplican de forma consistente para evitar sobreocupación.

## 4. Modelo de información

- **Sesión:** ID, grupo, fecha, hora de inicio, duración cuando está especificada, aforo aplicable y disponibilidad en el calendario. Conserva el nivel y la modalidad con los que se creó.

## 5. Flujos principales

### Agenda

La administradora navega por fecha o semana. Cada sesión muestra hora, grupo, nivel, modalidad y ocupación numérica, como «7 de 10 · 3 plazas libres». Puede abrir el detalle para consultar participantes, ausencias y recuperaciones e iniciar las acciones disponibles.

## 8. Criterios de aceptación

4. La agenda muestra sesiones con hora, grupo, nivel, modalidad, participantes, ocupación y plazas libres.
5. La ocupación nunca supera el aforo y las sesiones completas se identifican con texto y número.
