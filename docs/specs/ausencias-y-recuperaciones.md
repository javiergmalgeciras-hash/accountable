# Ausencias y recuperaciones

## 2. Requisitos funcionales

| ID    | Requisito                                                                                                                                                                                                                                                                                                                                                                                 |
| ----- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-07 | Un alumno puede comunicar una ausencia antes del inicio de una de sus clases y la administradora puede registrarla. Se acepta si cumple el preaviso mínimo vigente; si no, se rechaza y no genera derecho de recuperación.                                                                                                                                                                |
| RF-08 | Una ausencia elegible genera exactamente un derecho de recuperación. El alumno o la administradora pueden reservarlo por adelantado en una clase con plaza del mismo tipo: individual con individual o grupal con grupal. El nivel y la modalidad no restringen la compatibilidad.                                                                                                        |
| RF-09 | El derecho puede usarse durante el período configurado en días naturales desde la fecha local de la clase original; se admite esa misma fecha si la recuperación empieza después de terminar la clase original. El valor inicial es siete días; el séptimo día está incluido. Los derechos no utilizados vencen al final del período; no se acumulan, no se transfieren ni se reutilizan. |
| RF-10 | Antes de confirmar una reserva se muestra un resumen. El alumno no puede cancelar una recuperación confirmada. Las correcciones administrativas siguen el registro de auditoría definido en [Administración](administracion.md).                                                                                                                                                          |

## 3. Reglas de negocio

- La ausencia debe comunicarse antes del inicio de la clase y cumplir el preaviso mínimo configurado. Una ausencia que no cumple ambas condiciones no libera una plaza ni genera un derecho de recuperación.
- Cada ausencia elegible genera exactamente un derecho. Su período y el preaviso aplicable quedan asociados al registrarse la ausencia; los cambios posteriores de política no los modifican.
- Para conservar el historial y respetar la unicidad por alumno y clase, un registro previo —también si fue revocado— impide volver a comunicar esa misma ausencia. La API responde conflicto y conserva el registro y su derecho revocados.
- Una recuperación necesita una plaza disponible, una fecha local no anterior a la fecha original y no posterior al último día aplicable, y el mismo tipo que la clase original. Puede celebrarse en la misma fecha local que la clase original solo si empieza después de que termine esa clase. En fechas posteriores, la última fecha permitida es la fecha local original más el número de días configurado, inclusive. El único criterio de compatibilidad es individual con individual o grupal con grupal; nivel y modalidad no restringen la reserva.
- Se puede reservar una recuperación antes de que tenga lugar la clase original si la ausencia ya se registró y es elegible.
- Al aceptar una ausencia elegible, la misma transacción crea exactamente un derecho disponible con el preaviso, período y vencimiento aplicables. Se puede reservar por adelantado una sesión que esté dentro del período aunque la clase original todavía no haya ocurrido. La fecha de la sesión de recuperación, no la fecha en que se solicita la reserva, debe quedar dentro del período.
- Al confirmar una recuperación, la misma transacción confirma la reserva y cambia el derecho de disponible a consumido. Los derechos disponibles y sin reserva vencen al final del último día local aplicable; una reserva confirmada mantiene el derecho consumido y no se anula por el posterior vencimiento. Si se pierde la clase, el derecho sigue consumido y no genera otro derecho.
- Una corrección administrativa de ausencia o reserva sigue las transiciones auditadas definidas en [Administración](administracion.md). Un derecho consumido no se modifica.
- Las solicitudes concurrentes no pueden sobreocupar una clase ni consumir dos veces el mismo derecho.
- Los derechos vencidos no pueden acumularse, transferirse ni reutilizarse.

## 4. Modelo de información

- **Ausencia:** ID, alumno, clase habitual afectada, fecha y hora de registro, estado y condiciones de política aplicables al registrarla.
- **Derecho de recuperación:** ID de la ausencia de origen, política aplicada, fecha de inicio/período, vencimiento y estado disponible, consumido, revocado o vencido. Cada ausencia elegible produce exactamente uno; solo se puede reservar mientras esté disponible y la sesión destino cumpla los límites.
- **Reserva de recuperación:** ID del derecho, clase alternativa y estado. Una reserva confirmada incrementa las plazas reservadas de la clase y consume ese derecho en la misma transacción.

## 5. Flujos principales

### Ausencias

El alumno selecciona una de sus clases y comunica la ausencia antes de que empiece. En su portal identifica cada ausencia por su clase de origen, fecha y hora, para distinguirla de otras ausencias y de sus recuperaciones. La administradora puede hacer lo mismo mediante la búsqueda rápida descrita en [Administración](administracion.md). El sistema compara el momento del registro con el inicio de la clase usando el preaviso vigente. Si la ausencia es elegible, la confirma, libera la plaza y genera un único derecho de recuperación con las condiciones de política vigentes. Si se comunica después del inicio o no cumple el preaviso, rechaza la ausencia sin liberar la plaza ni generar un derecho.

### Recuperaciones

Desde un derecho elegible, el alumno o la administradora busca clases futuras con plaza del mismo tipo que la clase original y fecha local desde el día original hasta el vencimiento inclusive. Puede elegir una clase el mismo día original solo si empieza después de finalizar la clase original. Puede reservar esa sesión por adelantado, antes de la clase original, si la ausencia ya se registró y la sesión destino cumple el período. Selecciona una opción, revisa el resumen y confirma. En una transacción se actualizan las plazas, se confirma la reserva y se consume el derecho. El vencimiento solo cambia derechos disponibles sin reserva a vencidos. El alumno no puede cancelar una reserva confirmada.

## 8. Criterios de aceptación

6. La ausencia comunicada antes de la clase y con el preaviso mínimo vigente libera una plaza y genera un derecho; una ausencia que incumple cualquiera de esas condiciones no genera derecho. Con el valor inicial, exactamente 24 horas de preaviso se aceptan.
7. Las recuperaciones requieren plaza, coinciden en tipo y caen dentro del período de días naturales aplicado a la fecha original; nivel y modalidad no restringen. En la misma fecha local, la recuperación empieza después del final de la clase original. El último día del período es inclusivo.
8. Una ausencia elegible puede reservarse por adelantado. Cada ausencia genera un solo derecho disponible; al confirmar una reserva se consume en la misma transacción. Los derechos no reservados vencen al final del último día, no se acumulan ni transfieren, y una reserva confirmada perdida no genera otro derecho.
9. Las solicitudes concurrentes no sobreocupan clases ni consumen dos veces el mismo derecho; el alumno no puede cancelar una recuperación confirmada.
