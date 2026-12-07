# Diseño técnico y ejecución

## 2. Requisitos funcionales

| ID    | Requisito                                                                                                                                                                                    |
| ----- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-12 | El entorno de desarrollo local inicia con datos sintéticos y permite reponerlos o vaciar la base SQLite mediante comandos que requieren confirmación. La aplicación compartida usa Supabase. |

## 7. Diseño técnico y ejecución

- **Frontend:** React, TypeScript y Vite en `frontend/`.
- **Preferencia visual:** el menú de usuario ofrece modos claro, oscuro y sistema; la selección se recuerda y el modo sistema sigue el dispositivo.
- **Backend:** API JSON con FastAPI y Python 3.12 gestionado con `uv`.
- **Persistencia local y pruebas:** SQLite con SQLAlchemy Core; las pruebas usan bases aisladas. No se usa SQL directo en la lógica de la aplicación.
- **Persistencia compartida:** PostgreSQL en Supabase mediante SQLAlchemy Core; las migraciones Alembic se ejecutan al iniciar el backend y las migraciones de Postgres habilitan políticas RLS.
- **Pruebas:** Vitest y pytest para unidades; Playwright Test con Google Chrome para recorridos de navegador. Las pruebas usan bases SQLite aisladas.
- **Desarrollo local:** `npm run dev`. `npm test` ejecuta las suites; `npm run seed` repone datos ficticios y `npm run empty` vacía la base, ambos con confirmación.
- **Datos iniciales locales:** alumnos, grupos, clases futuras completas y con plazas, ausencias a ambos lados del límite, recuperaciones y festivos; todos son ficticios.
- **Autenticación:** Supabase Auth con correo y contraseña para los dos roles. El backend valida autenticación y permisos; el navegador solo contiene la clave publicable.
- **Baja de alumnos:** la autorización rechaza las solicitudes protegidas de una cuenta dada de baja, incluso con una sesión previa; los registros históricos no se eliminan.
- **Despliegue:** Render ejecuta un servicio web. FastAPI sirve la API y el frontend compilado; `render.yaml` describe el servicio sin valores secretos.
- **Configuración:** `DATABASE_URL`, `SUPABASE_URL` y `SUPABASE_PUBLISHABLE_KEY` se guardan en `.env` local y en variables de entorno de Render. No se guardan secretos en Git ni en `render.yaml`.
- **Datos iniciales compartidos:** la base Supabase comienza con datos sintéticos. No se migran los datos SQLite existentes a Supabase.
- **Conectividad y pruebas:** la aplicación compartida requiere conexión a internet. Las pruebas automatizadas funcionan sin conexión a Supabase y usan cuentas sintéticas, datos aislados y ninguna contraseña real; CI no necesita secretos.
- **Ejecución local compartida:** el producto puede ejecutarse localmente con la configuración de tipo Render; la autenticación real con Supabase se valida manualmente de forma explícita.
- **OpenRouter:** continúa reservado para el capstone y no forma parte de este cambio.

La especificación de tecnologías, fases y comandos del curso se mantiene en [`docs/TECH_STACK.md`](../TECH_STACK.md).

## 8. Criterios de aceptación

10. `npm run check` pasa sin conectarse a Supabase, tenga o no configuración Supabase en `.env`.

- Las pruebas end-to-end y la inspección ui-check usan cuentas sintéticas y datos aislados, nunca contraseñas reales ni el proyecto Supabase activo.
- La aplicación compartida se ejecuta en Render como un servicio, sin secretos en `render.yaml`; el backend valida la identidad y los permisos de cada solicitud protegida.
- El backend usa PostgreSQL en Supabase para producción y las pruebas conservan bases SQLite aisladas. La base compartida empieza con datos sintéticos y no importa datos SQLite previos.
