# Alumnos

## 2. Requisitos funcionales

| ID    | Requisito                                                                                                                                                                                                      |
| ----- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-01 | La administradora puede crear, consultar, editar y dar de baja un alumno. Cada alumno tiene un identificador estable, un nombre obligatorio y único, y un teléfono de contacto opcional.                       |
| RF-02 | La unicidad del nombre se comprueba sin distinguir mayúsculas y minúsculas y normalizando espacios. Editar el nombre no cambia el identificador ni rompe referencias desde grupos, ausencias o recuperaciones. |
| RF-03 | La administradora puede buscar alumnos por nombre y asignarlos o retirarlos de grupos. El teléfono no es identificador del alumno.                                                                             |

## 3. Reglas de negocio

1. El nombre del alumno es obligatorio y único tras normalizar espacios y diferencias entre mayúsculas y minúsculas. El teléfono no identifica al alumno.
2. Las relaciones entre registros utilizan identificadores estables, no nombres visibles. Dar de baja a un alumno conserva la integridad de sus asignaciones y registros existentes.

## 4. Modelo de información

- **Alumno:** ID estable, nombre, valor normalizado para comprobar unicidad, teléfono opcional y estado de alta o baja.

## 5. Flujos principales

### Alumnos

La administradora busca por nombre para detectar registros existentes, crea el alumno con nombre y teléfono opcional, y lo asigna a grupos. Puede editar sus datos o darlo de baja. Las referencias históricas conservan el mismo ID aunque cambie el nombre.

## 8. Criterios de aceptación

2. Se rechazan nombres vacíos o repetidos tras normalizar espacios y mayúsculas; editar el nombre conserva el ID y las relaciones.

## 9. Decisiones pendientes

4. **Homónimos:** validar si el rechazo de nombres repetidos es aceptable para el centro.
