# Alcance general

## 1. Usuarios y alcance

- **Administradora:** única usuaria funcional del centro. Mantiene los registros y resuelve las solicitudes que recibe de los alumnos.
- **Alumnos:** personas registradas para que la administradora gestione sus grupos, ausencias y recuperaciones. No tienen cuenta ni acceso de autoservicio.

El producto incluye:

- Alta, consulta, edición, búsqueda y baja de alumnos.
- Gestión de grupos, niveles, modalidades, horarios semanales, aforos y asignaciones.
- Consulta de sesiones por fecha o semana, con participantes, ausencias, recuperaciones, ocupación y plazas libres.
- Registro de ausencias, validación del preaviso y liberación de plazas.
- Búsqueda y reserva anticipada de recuperaciones compatibles.
- Gestión de días no lectivos y habilitación manual de sesiones en ellos.
- Datos ficticios para desarrollo y demostración.
- Interfaz en español, mobile-first y con identidad Regimental Blue.
- Alternancia entre modo claro y oscuro en todas las páginas y áreas de la aplicación, con la preferencia visual recordada al recargar.

No se recopilan correos electrónicos, domicilios, fechas de nacimiento ni información médica. Nombre y teléfono son datos personales; antes de utilizar datos reales deben revisarse las medidas de protección y conservación aplicables.

Quedan fuera del MVP: acceso de alumnos, registro público, varias cuentas funcionales del centro, exportación JSON semanal, correo, copias en Drive, PWA, instalación, operación sin conexión, sincronización automática con el modo del dispositivo y asistente de IA. La exportación JSON puede reevaluarse después del MVP. El diseño adaptable a móvil no requiere instalación ni funcionamiento sin conexión.

## 8. Criterios de aceptación

1. La aplicación local inicia con datos ficticios y permite recorrer Agenda, Alumnos, Grupos y horarios, Ausencias y recuperaciones, y Calendario del centro.

## 9. Decisiones pendientes

5. **Privacidad:** revisar las medidas de protección y conservación de datos antes de usar información real.
6. **Exportación JSON:** reevaluar después del MVP; no forma parte de la versión actual.
