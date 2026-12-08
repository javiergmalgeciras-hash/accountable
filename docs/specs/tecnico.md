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
- **Persistencia compartida:** PostgreSQL en Supabase mediante SQLAlchemy Core. DATABASE_URL inicia sesión como pilates_app, un LOGIN no propietario con NOSUPERUSER, NOBYPASSRLS y NOINHERIT; no recibe DDL ni grants directos sobre tablas de negocio. Su única membresía permite SET ROLE authenticated; ese rol recibe los grants mínimos y ejecuta RLS. El backend valida el JWT con Supabase Auth y, por transacción, fija en `request.jwt.claims` solo el sujeto UUID verificado, fija el indicador privado `pilates.server_request=1` y ejecuta `SET LOCAL ROLE authenticated`. Las cuatro funciones de autorización usan el helper schema-qualified `public.app_verified_auth_user_id()`: requiere ese indicador, analiza el `sub` de los claims transaccionales y devuelve `NULL` ante contexto ausente o inválido. El helper no concede `EXECUTE` a `PUBLIC`, `anon`, `authenticated` ni `pilates_app`; lo invocan las funciones `SECURITY DEFINER` propiedad de `pilates_migrator`. El rol de migración no necesita `USAGE` en `auth` ni permiso sobre `auth.uid()`. Para conservar la migración histórica `0005`, el runner difiere la validación de cuerpos de funciones solo durante esa etapa de una instalación nueva; `0007` la reactiva antes de redefinir las cuatro funciones y el arranque no acepta tráfico hasta que termina la transacción. Las policies y funciones privilegiadas mantienen sus comprobaciones del indicador, por lo que una sesión Auth directa por PostgREST sin el contexto privado no puede invocar escrituras o cambios de estado reservados a FastAPI. Rol, estado y relación de alumno vienen de la tabla privada de cuentas, no del cliente ni de metadata editable. La tabla no se expone directamente; el rol funcional solo ve los datos permitidos por policies y el pool no conserva identidad ni indicador entre transacciones.
- **Migraciones:** Alembic se ejecuta durante el arranque controlado con un rol separado y `MIGRATION_DATABASE_URL`; no se usa el rol de ejecución ni la credencial Auth Admin para DDL. Un advisory lock de PostgreSQL serializa arranques concurrentes. Si la migración falla o no obtiene el lock dentro del tiempo límite, el proceso no queda listo ni acepta tráfico.
- **Credenciales:** `DATABASE_URL` es para consultas ordinarias; `MIGRATION_DATABASE_URL` es solo para migraciones y restauración operatoria controlada; la clave privilegiada de Supabase Auth se limita a operaciones Auth Admin en el servidor. No se comparten entre navegador, CI y servicios.
- **Zona y teléfonos:** la zona horaria del centro es `Europe/Madrid`; los teléfonos se normalizan y almacenan en E.164, con España por defecto.
- **Pruebas:** Vitest y pytest para unidades; Playwright Test con Google Chrome para recorridos de navegador. Las pruebas usan bases SQLite aisladas.
- **Desarrollo local:** `npm run dev`. `npm test` ejecuta las suites; `npm run seed` repone datos ficticios y `npm run empty` vacía la base, ambos con confirmación.
- **Datos iniciales locales:** alumnos, grupos, clases futuras completas y con plazas, ausencias a ambos lados del límite, recuperaciones y festivos; todos son ficticios.
- **Autenticación:** Supabase Auth con correo y contraseña para los dos roles. El backend valida autenticación y permisos; el navegador solo contiene la clave publicable.
- **Baja de alumnos:** la autorización rechaza las solicitudes protegidas de una cuenta dada de baja, incluso con una sesión previa; los registros históricos no se eliminan.
- **Despliegue:** Render ejecuta un servicio web. FastAPI sirve la API y el frontend compilado; `render.yaml` describe el servicio sin valores secretos.
- **Configuración:** `DATABASE_URL`, `MIGRATION_DATABASE_URL`, `SUPABASE_URL` y `SUPABASE_PUBLISHABLE_KEY` se guardan en `.env` local y en variables privadas de Render. La credencial Auth Admin también es solo servidor. No se guardan secretos en Git ni en `render.yaml`.
- **Datos iniciales compartidos:** la base Supabase comienza con datos sintéticos. No se migran los datos SQLite existentes a Supabase.
- **Bases SQLite persistentes previas:** el camino de upgrade ejecuta un preflight antes de aplicar restricciones que no admitan filas existentes incompatibles, incluidos teléfonos ausentes o duplicados tras normalización. Si los hay, informa los IDs/tipos de problema y aborta antes de DDL. No expone valores personales, inventa datos, borra filas/historia ni los importa a Supabase.
- **Copias de negocio:** la Administradora descarga bajo demanda Excel y JSON desde rutas con autorización de backend. Ambos contienen datos de negocio, configuración, relaciones, identificadores estables y auditoría; excluyen credenciales, tokens y secretos. El JSON semanal se guarda manualmente: la Administradora conserva las últimas cuatro versiones en ubicación protegida, sin scheduler o integración de almacenamiento. El Excel se genera con XlsxWriter desde una instantánea consistente y escribe texto no confiable como literal.
- **Alcance del proveedor:** el backup JSON recupera datos de negocio, no Supabase Auth ni infraestructura. Las funciones nativas de backup solo se consideran si el plan ya contratado las incluye; el plan no añade costes, PITR, Enterprise ni un flujo de export automático. El tier actual debe verificarse antes de usar datos reales.
- **Restauración de negocio:** un procedimiento documentado y probado restaura el JSON versionado en PostgreSQL, valida esquema, IDs, relaciones y consistencia, y conserva la historia. Las cuentas Supabase Auth se recrean y vinculan por identificadores internos/correo mediante un flujo de Administradora; el vínculo se valida en el servidor antes de habilitar acceso. El JSON no restaura Auth, claves, configuración del proyecto ni infraestructura Supabase. La recuperación de esos servicios es una operación separada del proveedor, fuera de esta copia de negocio.
- **Sin infraestructura de backup añadida:** no se agrega programación automática, almacenamiento externo integrado, PITR, actualización a Enterprise ni interfaz de restauración.
- **Conectividad y pruebas:** la aplicación compartida requiere conexión a internet. Las pruebas automatizadas funcionan sin conexión a Supabase y usan cuentas sintéticas, datos aislados y ninguna contraseña real; CI no necesita secretos.
- **Pruebas PostgreSQL:** CI usa PostgreSQL efímero con la misma versión mayor prevista para Supabase; las pruebas RLS/roles/locks no se conectan al proyecto activo. Las pruebas SQLite inyectan bases temporales y nunca hacen fallback a `DATABASE_URL`.
- **Ejecución local compartida:** el producto puede ejecutarse localmente con la configuración de tipo Render; la autenticación real con Supabase se valida manualmente de forma explícita.
- **OpenRouter:** continúa reservado para el capstone y no forma parte de este cambio.

La especificación de tecnologías, fases y comandos del curso se mantiene en [`docs/TECH_STACK.md`](../TECH_STACK.md).

## 8. Criterios de aceptación

10. `npm run check` pasa sin conectarse a Supabase, tenga o no configuración Supabase en `.env`.

- Las pruebas end-to-end y la inspección ui-check usan cuentas sintéticas y datos aislados, nunca contraseñas reales ni el proyecto Supabase activo.
- La aplicación compartida se ejecuta en Render como un servicio, sin secretos en `render.yaml`; el backend valida la identidad y los permisos de cada solicitud protegida.
- El backend usa PostgreSQL en Supabase para producción y las pruebas conservan bases SQLite aisladas. La base compartida empieza con datos sintéticos y no importa datos SQLite previos.
- El arranque adquiere un advisory lock antes de Alembic y solo queda listo después de una migración exitosa; un fallo no permite servir tráfico.
- La exportación JSON de negocio puede restaurarse en PostgreSQL con IDs, relaciones y auditoría preservados; la recuperación de Auth e infraestructura Supabase se valida por separado y nunca se atribuye al JSON.
