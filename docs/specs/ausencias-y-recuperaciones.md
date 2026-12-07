# Ausencias y recuperaciones

## 2. Requisitos funcionales

| ID    | Requisito                                                                                                                                                                                                                                        |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| RF-07 | La administradora puede registrar una ausencia para un alumno asignado a una sesión. Se acepta solo si se registra al menos 24 horas antes del inicio. Al aceptarla, se libera la plaza. Si no cumple el plazo, se rechaza con un mensaje claro. |
| RF-08 | Una ausencia comunicada antes de la sesión original puede tener una recuperación reservada por adelantado. La sesión alternativa debe tener plaza y coincidir en nivel y modalidad con la sesión original.                                       |
| RF-09 | La sesión de recuperación debe celebrarse dentro de los siete días naturales posteriores a la fecha de la sesión original; el séptimo día está incluido.                                                                                         |
| RF-10 | Antes de confirmar una recuperación, la aplicación muestra un resumen. Una recuperación confirmada no ofrece una acción de cancelación desde la interfaz. Las correcciones administrativas siguen pendientes de definición.                      |

## 3. Reglas de negocio

3. Una ausencia libera una plaza solo después de superar la validación del preaviso mínimo de 24 horas.
4. Una recuperación requiere plaza disponible, el mismo nivel y modalidad que la sesión original y una fecha dentro del plazo inclusivo de siete días naturales.
5. Se puede reservar una recuperación antes de que tenga lugar la sesión original si la ausencia se registró a tiempo.
6. La interfaz no permite cancelar una recuperación confirmada.

## 4. Modelo de información

- **Ausencia:** ID, alumno, sesión habitual afectada, fecha y hora de registro y estado.
- **Recuperación:** ID, ausencia de origen, sesión alternativa y estado. Una reserva confirmada incrementa la ocupación de la sesión alternativa.

## 5. Flujos principales

### Ausencias

Desde una sesión habitual, la administradora selecciona un alumno asignado. El sistema compara el momento del registro con el inicio de la clase. Con al menos 24 horas de preaviso, confirma la ausencia y libera la plaza. Con menos tiempo, rechaza la operación sin modificar la sesión.

### Recuperaciones

Desde una ausencia elegible, la administradora busca sesiones con plaza, nivel y modalidad coincidentes y fecha dentro del plazo. Selecciona una opción, revisa el resumen y confirma. La ocupación se actualiza y la interfaz no ofrece cancelar la recuperación.

## 8. Criterios de aceptación

6. Una ausencia registrada exactamente 24 horas antes se acepta y libera una plaza; con menos preaviso se rechaza sin modificar la sesión.
7. Las recuperaciones propuestas coinciden en nivel y modalidad, tienen plaza y caen dentro de los siete días naturales posteriores, incluido el séptimo.
8. Se puede reservar por adelantado una recuperación para una ausencia válida anterior a la sesión original; la confirmación ocupa plaza y no se puede cancelar desde la interfaz.

## 9. Decisiones pendientes

2. **Correcciones:** definir cuándo puede revertirse un error administrativo que afecta una recuperación confirmada.
3. **Derecho de recuperación:** confirmar si cada ausencia genera como máximo una recuperación y qué ocurre si no se utiliza.
