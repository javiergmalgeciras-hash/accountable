# Especificación del producto — Belén Pilates

**Estado:** MVP local implementado. Esta rama especifica el producto objetivo tras incorporar modo oscuro. La verificación más reciente del proyecto está registrada en `docs/STATUS.md`.

## Problema

La escuela de pilates, con aproximadamente 50–150 alumnos (estimación pendiente de validar), gestiona las ausencias y las recuperaciones por teléfono o presencialmente. La administradora necesita consultar las plazas disponibles y registrar cambios con rapidez para evitar duplicidades y sobreocupación.

Los alumnos comunican sus solicitudes por los canales habituales. La administradora es la única usuaria funcional de la aplicación; los alumnos no acceden a ella.

## Producto actual

Belén Pilates es una aplicación de gestión para que la administradora mantenga alumnos, grupos, horarios, sesiones y días no lectivos; consulte la ocupación; registre ausencias; y reserve recuperaciones compatibles. El MVP funciona localmente y ofrece cinco áreas: Agenda, Alumnos, Grupos y horarios, Ausencias y recuperaciones, y Calendario del centro.

La aplicación de desarrollo utiliza React, TypeScript y Vite en el frontend, una API JSON con FastAPI, SQLite local con SQLAlchemy Core y migraciones Alembic. Incluye datos ficticios y pruebas con Vitest, pytest y Playwright. La agenda diaria es la vista inicial y también existe una vista semanal.

La interfaz ofrece modo claro y modo oscuro para la administradora. Si no hay una preferencia guardada, se inicia en modo claro. La selección se conserva al recargar la aplicación y no sigue automáticamente la preferencia del sistema operativo.

La aplicación está pensada para una administradora. El desarrollo local conserva el flujo simulado previsto por el curso. Supabase Auth/Postgres, RLS y Render corresponden a una fase posterior; cuando se incorpore autenticación, habrá una cuenta de administradora, sin registro público ni cuentas de alumnos. OpenRouter pertenece al capstone y no forma parte del MVP.

## Especificación por área

- [Alcance general](specs/alcance.md): usuarios, alcance, límites y criterios globales.
- [Alumnos](specs/alumnos.md): registros, búsqueda, datos e historial.
- [Grupos y horarios](specs/grupos-y-horarios.md): niveles, modalidades, capacidad, asignaciones y recurrencias.
- [Agenda](specs/agenda.md): sesiones, ocupación y plazas disponibles.
- [Ausencias y recuperaciones](specs/ausencias-y-recuperaciones.md): preaviso, elegibilidad, reservas y decisiones pendientes.
- [Calendario del centro](specs/calendario-del-centro.md): festivos, fechas no lectivas y sesiones habilitadas.
- [Apariencia](specs/apariencia.md): modos claro y oscuro e identidad visual.
- [Interfaz y accesibilidad](specs/interfaz-y-accesibilidad.md): navegación, adaptación y accesibilidad transversal.
- [Diseño técnico y ejecución](specs/tecnico.md): arquitectura local, pruebas y fases técnicas.
