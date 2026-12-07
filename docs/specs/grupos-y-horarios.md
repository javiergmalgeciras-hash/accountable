# Grupos y horarios

## 2. Requisitos funcionales

| ID    | Requisito                                                                                                                                                                                                                   |
| ----- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-04 | La administradora puede crear y modificar grupos con nombre, nivel, modalidad, aforo y alumnos asignados. Cada grupo puede tener uno o más días de clase por semana, cada uno con hora de inicio y duración independientes. |

## 3. Reglas de negocio

8. Al cambiar un grupo, las sesiones futuras generadas sin reservas se regeneran. Las sesiones habilitadas manualmente y las vinculadas a ausencias o recuperaciones conservan su ID, fecha, hora, duración y relaciones.
9. Los horarios y sesiones existentes sin duración guardada conservan ese dato pendiente. No se asigna una duración predeterminada inventada; al editar el grupo se puede completar.

## 4. Modelo de información

- **Grupo:** ID, nombre, nivel, modalidad, aforo y alumnos asignados.
- **Horario semanal:** día de la semana, hora de inicio y duración en minutos. Un grupo tiene como máximo un horario por día.
- **Asignación:** relación entre alumno y grupo, utilizada para mostrar participantes y calcular ocupación.

## 5. Flujos principales

### Grupos y horarios

La administradora define nombre, nivel, modalidad, aforo y alumnos. Selecciona uno o varios días de lunes a domingo; puede seleccionar todos los días o de lunes a viernes, copiar la hora y duración de un día al resto y ajustar cada día individualmente. El resumen muestra intervalos, por ejemplo: lunes 09:00–10:00 y miércoles 11:00–12:00.

Al guardar, el sistema genera sesiones semanales para las próximas seis semanas. Al editar el horario, regenera las sesiones futuras sin reservas; conserva las sesiones manuales o vinculadas a ausencias y recuperaciones. Las sesiones antiguas sin duración siguen identificadas como pendientes hasta que la administradora la complete.

## 8. Criterios de aceptación

3. La administradora puede gestionar grupos con días semanales múltiples, horas y duraciones independientes, selección rápida, copia de horarios, resumen por intervalos, nivel, modalidad, aforo y alumnos.
