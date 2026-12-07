# Especificación del producto — Belén Pilates

**Estado:** producto objetivo tras integrar el cambio multi-user. La ejecución y la validación actuales se registran en `docs/STATUS.md`.

## Problema

La escuela de pilates, con aproximadamente 50–150 alumnos (estimación pendiente de validar), gestiona ausencias y recuperaciones por teléfono o presencialmente. La administradora necesita consultar plazas y gestionar el centro con rapidez; los alumnos necesitan acceder a sus propias clases y reservas sin consultar información de otras personas.

## Producto objetivo

Belén Pilates es una aplicación web para administrar una escuela de pilates con dos roles: Administradora y Alumno. La administradora gestiona alumnos, cuentas, grupos, horarios, clases, ausencias, recuperaciones, ajustes, búsquedas y correcciones auditadas. Desde una sección protegida obtiene exportaciones Excel y copias JSON versionadas; la administradora conserva manualmente las últimas cuatro copias JSON semanales. Cada alumno inicia sesión para consultar sus clases y recuperaciones, comunicar ausencias y reservar recuperaciones elegibles. Dar de baja a un alumno desactiva su acceso y conserva sus registros históricos.

Las recuperaciones respetan una política configurable por el centro, la capacidad disponible y el tipo de clase; pueden celebrarse en la misma fecha local de la clase original si empiezan después de que esta termina. El calendario distingue clases puntuales y festivos; las clases recurrentes continúan en días festivos. La aplicación es adaptable a móvil y escritorio y conserva la identidad Regimental Blue.

El frontend usa React, TypeScript y Vite; la API usa FastAPI y SQLAlchemy Core. Producción usa PostgreSQL y Supabase Auth con autorización por rol; Render sirve la API y el frontend compilado. El desarrollo local y las pruebas conservan SQLite, y las pruebas usan cuentas sintéticas sin conectarse a Supabase.

## Especificación por área

- [Alcance general](specs/alcance.md): producto, roles, privacidad y límites.
- [Usuarios y acceso](specs/usuarios-y-acceso.md): autenticación, cuentas, permisos y aislamiento de datos.
- [Alumnos](specs/alumnos.md): datos del alumno, identificadores, registros e historial.
- [Administración](specs/administracion.md): búsqueda global, políticas, correcciones, copias y exportación.
- [Grupos y horarios](specs/grupos-y-horarios.md): tipos de clase, programación puntual y recurrencias.
- [Agenda](specs/agenda.md): calendario de clases, capacidad y plazas.
- [Ausencias y recuperaciones](specs/ausencias-y-recuperaciones.md): elegibilidad, derechos, reservas y vencimientos.
- [Calendario del centro](specs/calendario-del-centro.md): festivos, visibilidad y clases en esas fechas.
- [Apariencia](specs/apariencia.md): temas, menú de usuario e identidad visual.
- [Interfaz y accesibilidad](specs/interfaz-y-accesibilidad.md): navegación, privacidad visual y adaptación a pantallas.
- [Diseño técnico y ejecución](specs/tecnico.md): persistencia, autenticación, despliegue y pruebas.
