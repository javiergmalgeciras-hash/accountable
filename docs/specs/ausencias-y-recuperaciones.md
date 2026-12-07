# Ausencias y recuperaciones

## 2. Requisitos funcionales

| ID    | Requisito                                                                                                                                                                                                                                                                                    |
| ----- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-07 | Un alumno puede comunicar una ausencia antes del inicio de una de sus clases y la administradora puede registrarla. Se acepta si cumple el preaviso mínimo vigente; si no, se rechaza y no genera derecho de recuperación.                                                                   |
| RF-08 | Una ausencia elegible genera exactamente un derecho de recuperación. El alumno o la administradora pueden reservarlo por adelantado en una clase con plaza del mismo tipo: individual con individual o grupal con grupal. El nivel y la modalidad no restringen la compatibilidad.           |
| RF-09 | El derecho puede usarse durante el período configurado en días naturales después de la fecha de la clase original. El valor inicial es siete días; el séptimo día está incluido. Los derechos no utilizados vencen al final del período; no se acumulan, no se transfieren ni se reutilizan. |
| RF-10 | Antes de confirmar una reserva se muestra un resumen. El alumno no puede cancelar una recuperación confirmada. Las correcciones administrativas siguen el registro de auditoría definido en [Administración](administracion.md).                                                             |

## 3. Reglas de negocio

- La ausencia debe comunicarse antes del inicio de la clase y cumplir el preaviso mínimo configurado. Una ausencia que no cumple ambas condiciones no libera una plaza ni genera un derecho de recuperación.
- Cada ausencia elegible genera exactamente un derecho. Su período y el preaviso aplicable quedan asociados al registrarse la ausencia; los cambios posteriores de política no los modifican.
- Una recuperación necesita una plaza disponible, una fecha dentro del período aplicable después de la fecha de la clase original y el mismo tipo que la clase original. El único criterio de compatibilidad es individual con individual o grupal con grupal; nivel y modalidad no restringen la reserva.
- Se puede reservar una recuperación antes de que tenga lugar la clase original si la ausencia ya se registró y es elegible.
- El alumno no puede cancelar una recuperación confirmada. Si se pierde una clase de recuperación confirmada, el derecho se consume y no genera otro derecho.
- Las solicitudes concurrentes no pueden sobreocupar una clase ni consumir dos veces el mismo derecho.
- Los derechos vencidos no pueden acumularse, transferirse ni reutilizarse.

## 4. Modelo de información

- **Ausencia:** ID, alumno, clase habitual afectada, fecha y hora de registro, estado y condiciones de política aplicables al registrarla.
- **Derecho de recuperación:** ID de la ausencia de origen, período aplicable, fecha de vencimiento y estado de uso o vencimiento. Cada ausencia elegible produce exactamente uno.
- **Reserva de recuperación:** ID del derecho, clase alternativa y estado. Una reserva confirmada incrementa las plazas reservadas de la clase; perderla consume el derecho.

## 5. Flujos principales

### Ausencias

El alumno selecciona una de sus clases y comunica la ausencia antes de que empiece. La administradora puede hacer lo mismo mediante la búsqueda rápida descrita en [Administración](administracion.md). El sistema compara el momento del registro con el inicio de la clase usando el preaviso vigente. Si la ausencia es elegible, la confirma, libera la plaza y genera un único derecho de recuperación con las condiciones de política vigentes. Si se comunica después del inicio o no cumple el preaviso, rechaza la ausencia sin liberar la plaza ni generar un derecho.

### Recuperaciones

Desde un derecho elegible, el alumno o la administradora busca clases con plaza del mismo tipo que la clase original y fecha dentro del período aplicable. Selecciona una opción, revisa el resumen y confirma. La reserva actualiza los totales de plazas. El alumno no puede cancelar una reserva confirmada.

## 8. Criterios de aceptación

6. La ausencia comunicada antes de la clase y con el preaviso mínimo vigente libera una plaza y genera un derecho; una ausencia que incumple cualquiera de esas condiciones no genera derecho. Con el valor inicial, exactamente 24 horas de preaviso se aceptan.
7. Las recuperaciones requieren plaza, coinciden en tipo de clase y caen dentro del período en días naturales posterior a la clase original. No se restringen por nivel o modalidad.
8. Una ausencia elegible puede reservarse por adelantado. Cada ausencia genera un solo derecho; los derechos vencen, no se acumulan ni transfieren, y una reserva confirmada perdida consume el derecho.
9. Las solicitudes concurrentes no sobreocupan clases ni consumen dos veces el mismo derecho; el alumno no puede cancelar una recuperación confirmada.
