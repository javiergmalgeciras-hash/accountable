# Calendario del centro

## 2. Requisitos funcionales

| ID    | Requisito                                                                                                                                                                                |
| ----- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-11 | La administradora puede marcar fechas como festivas o no lectivas y habilitar sesiones en ellas. La conducta predeterminada de las recurrencias en festivos sigue pendiente de decisión. |

## 3. Reglas de negocio

10. En días no lectivos la aplicación permite habilitar sesiones manualmente. No se presupone si las recurrencias se suspenden o continúan.

## 4. Modelo de información

- **Día de calendario:** fecha y estado lectivo o no lectivo, con las sesiones habilitadas que correspondan.
- **Configuración del centro:** parámetros necesarios para horarios y calendario, sin opciones que impongan decisiones aún pendientes.

## 5. Flujos principales

### Calendario del centro

La administradora marca fechas festivas o no lectivas y puede habilitar sesiones en ellas. La aplicación muestra etiquetas textuales para las fechas y sesiones; la conducta automática de las recurrencias en festivos sigue pendiente.

## 8. Criterios de aceptación

9. La administradora puede marcar días no lectivos y habilitar sesiones en ellos sin aplicar una política automática pendiente a las recurrencias.

## 9. Decisiones pendientes

1. **Festivos:** decidir si las sesiones recurrentes se suspenden por defecto y cómo se reactivan.
