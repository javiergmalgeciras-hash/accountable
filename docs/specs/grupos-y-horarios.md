# Grupos y horarios

## 2. Requisitos funcionales

| ID    | Requisito                                                                                                                                                                                                               |
| ----- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-04 | La administradora puede crear y modificar grupos con nombre, nivel, modalidad, tipo de clase, aforo, alumnos y horarios semanales con hora y duración independientes por día.                                           |
| RF-18 | La administradora puede crear una clase puntual para una fecha y configurar una fecha final opcional para un grupo recurrente. Después de esa fecha no se generan nuevas clases; los registros históricos se conservan. |

## 3. Reglas de negocio

- Al cambiar un grupo, las sesiones futuras generadas sin reservas se regeneran. Las sesiones habilitadas manualmente y las vinculadas a ausencias o recuperaciones conservan su ID, fecha, hora, duración y relaciones.
- La corrección administrativa de un grupo conserva su identificador, asignaciones e historial. No modifica sesiones pasadas, manuales o vinculadas a reservas; una capacidad nueva no puede quedar por debajo de la ocupación o los compromisos de sesiones afectadas.
- Los horarios y sesiones existentes sin duración guardada conservan ese dato pendiente. No se asigna una duración predeterminada; al editar el grupo se puede completar.
- Una clase individual tiene capacidad 1. Una clase grupal tiene capacidad superior a 1.
- Una clase puntual tiene una sola fecha seleccionada. Un grupo recurrente puede terminar en una fecha configurada; no se generan clases posteriores y el historial sigue disponible.
- Al guardar un horario recurrente se generan clases semanales para las próximas seis semanas, limitadas por la fecha final si se ha definido.

## 4. Modelo de información

- **Grupo:** ID, nombre, nivel, modalidad, aforo y alumnos asignados.
- **Tipo de clase:** individual o grupal; una clase individual tiene capacidad 1 y una grupal capacidad superior a 1.
- **Horario semanal:** día de la semana, hora de inicio y duración en minutos. Un grupo tiene como máximo un horario por día.
- **Programación puntual o final:** fecha única de una clase puntual o fecha final opcional de un grupo recurrente.
- **Asignación:** relación entre alumno y grupo, utilizada para mostrar participantes y calcular ocupación.

## 5. Flujos principales

### Grupos y horarios

La administradora define nombre, nivel, modalidad, tipo de clase, aforo y alumnos. Selecciona uno o varios días de lunes a domingo; puede seleccionar todos los días o de lunes a viernes, copiar la hora y duración de un día al resto y ajustar cada día individualmente. El resumen muestra intervalos, por ejemplo: lunes 09:00–10:00 y miércoles 11:00–12:00. También puede crear una clase puntual con una fecha o definir una fecha final para un grupo recurrente.

Al guardar, el sistema genera clases semanales para las próximas seis semanas y respeta la fecha final configurada. Al editar el horario, regenera las clases futuras sin reservas; conserva las clases manuales o vinculadas a ausencias y recuperaciones. Las sesiones antiguas sin duración siguen identificadas como pendientes hasta que la administradora la complete.

## 8. Criterios de aceptación

- La administradora puede gestionar clases individuales y grupales, sus aforos, días semanales múltiples, horas y duraciones independientes, selección rápida, copia de horarios, resumen por intervalos, nivel, modalidad y alumnos.
- Se pueden crear clases puntuales y limitar la generación de un grupo recurrente por fecha final; los registros anteriores se conservan.
