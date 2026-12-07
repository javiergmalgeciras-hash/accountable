# Calendario del centro

## 2. Requisitos funcionales

| ID    | Requisito                                                                                                                                                                                                                    |
| ----- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-11 | La administradora puede marcar festivos y distinguirlos visualmente. Las clases recurrentes continúan en esas fechas; un festivo no las cancela ni impide las reservas. Las clases puntuales se distinguen en el calendario. |

## 3. Reglas de negocio

- Los festivos son informativos. Las clases recurrentes continúan según su horario y los festivos no cancelan clases ni impiden reservas.
- Las clases puntuales y los festivos son visualmente distinguibles en el calendario.

## 4. Modelo de información

- **Día de calendario:** fecha y estado lectivo o no lectivo, con las sesiones habilitadas que correspondan.
- **Configuración del centro:** parámetros necesarios para horarios y calendario, sin opciones que impongan decisiones aún pendientes.

## 5. Flujos principales

### Calendario del centro

La administradora marca fechas festivas o no lectivas. La aplicación las distingue visualmente y muestra las clases programadas en esas fechas. Las recurrencias continúan y el alumno puede consultar y reservar según las reglas habituales.

## 8. Criterios de aceptación

9. Los festivos se distinguen visualmente, las clases recurrentes continúan y las fechas festivas no impiden reservar. Las clases puntuales también se identifican en el calendario.
