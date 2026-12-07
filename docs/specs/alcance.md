# Alcance general

## Usuarios y alcance

- **Administradora:** usuaria del centro con acceso de gestión a alumnos, cuentas, grupos, clases, horarios, ausencias, recuperaciones y ajustes.
- **Alumno:** usuario autenticado que puede consultar sus propias clases y reservas, comunicar ausencias y reservar recuperaciones elegibles.
- Hay exactamente dos roles: Administradora y Alumno. Solo la administradora puede crear cuentas de alumnos; no hay registro público.

El producto incluye:

- Alta, consulta, edición, búsqueda y baja de alumnos, además de la creación de sus cuentas.
- Gestión de grupos, niveles, modalidades, tipos de clase, horarios semanales, aforos y asignaciones.
- Clases puntuales y grupos recurrentes con fecha final opcional.
- Consulta de clases por fecha o semana, con capacidad total, plazas reservadas y disponibles.
- Autogestión del alumno para consultar sus clases y recuperaciones, comunicar ausencias y reservar recuperaciones elegibles.
- Registro administrativo rápido de ausencias, validación del preaviso y liberación de plazas.
- Política global de recuperaciones configurable, correcciones administrativas auditadas, búsqueda global, copias semanales y exportación JSON.
- Gestión de festivos informativos y clases visibles en esas fechas.
- Datos sintéticos para desarrollo, pruebas y configuración inicial de la base compartida.
- Interfaz en español, adaptable a móvil y escritorio, con identidad Regimental Blue.

La aplicación recopila nombre completo y teléfono para cada alumno, y correo electrónico para su cuenta. No recopila domicilios, fechas de nacimiento ni información médica. Nombre, teléfono y correo son datos personales; antes de operar con datos reales deben concretarse las medidas de protección y conservación aplicables.

Quedan fuera de este cambio: roles adicionales, registro público de alumnos, pagos o suscripciones, integración con WhatsApp o notificaciones automáticas, gestión de varios centros, migración de los datos SQLite existentes a Supabase, Google Sign-In, enlaces mágicos y recuperación automática de contraseñas. Tampoco forma parte del producto una instalación PWA ni el funcionamiento de la aplicación compartida sin conexión. La integración con OpenRouter sigue correspondiendo al capstone.

## 8. Criterios de aceptación

1. La administradora puede gestionar el centro y cada alumno solo puede consultar y modificar las operaciones de autoservicio autorizadas para su propia cuenta.

## 9. Decisiones pendientes

5. **Privacidad:** concretar las medidas de protección y conservación antes de operar con datos personales reales.
