# Alumnos

## 2. Requisitos funcionales

| ID    | Requisito                                                                                                                                                                                                                                                        |
| ----- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-01 | La administradora puede crear, consultar, editar y dar de baja un alumno. El nombre completo y el teléfono son obligatorios. Los nombres pueden repetirse; los teléfonos son únicos tras normalizarlos. Dar de baja desactiva el acceso y conserva el historial. |
| RF-02 | Cada alumno tiene un identificador interno estable e inmutable, independiente del nombre, teléfono y correo. Editar sus datos no cambia el identificador ni rompe relaciones o historial.                                                                        |
| RF-03 | La administradora puede buscar alumnos por nombre o teléfono y asignarlos o retirarlos de grupos. El teléfono no sustituye al identificador interno del alumno.                                                                                                  |

## 3. Reglas de negocio

1. El nombre completo y el teléfono son obligatorios. Los nombres pueden duplicarse. El teléfono se normaliza a E.164 antes de comprobar que sea único; los números sin prefijo internacional explícito usan España como región predeterminada. El teléfono no es el identificador interno del alumno.
2. Las relaciones entre registros utilizan el identificador interno estable, no el nombre, teléfono o correo. Dar de baja a un alumno desactiva su acceso a la aplicación y conserva la integridad de sus asignaciones e historial.

## 4. Modelo de información

- **Alumno:** identificador interno inmutable, nombre completo, teléfono E.164 y estado de alta o baja. El nombre puede repetirse.

## 5. Flujos principales

La baja exige un motivo y registra actor, hora del servidor y valores anteriores y nuevos del alumno y sus asignaciones en la misma transacción que desactiva la cuenta y conserva el historial.

### Alumnos

La administradora busca por nombre o teléfono, crea el registro con nombre completo y teléfono, y lo asigna a grupos. También crea la cuenta autenticada del alumno según el flujo de [usuarios y acceso](usuarios-y-acceso.md). Puede editar sus datos o darlo de baja; al hacerlo, se desactiva su acceso y las referencias históricas conservan el mismo identificador interno.

## 8. Criterios de aceptación

2. Los nombres duplicados se aceptan; los teléfonos repetidos tras normalización se rechazan. Editar el nombre o teléfono conserva el identificador interno y las relaciones. Dar de baja bloquea el acceso protegido, incluso con una sesión previa, sin borrar el historial.
