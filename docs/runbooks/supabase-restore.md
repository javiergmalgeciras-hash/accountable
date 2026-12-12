# Copias y restauración de datos de negocio

## Custodia de copias

- Descarga una copia JSON manual cada semana desde **Copias de seguridad y exportación** y conserva las cuatro versiones más recientes.
- Guarda las copias en una ubicación local o cloud con acceso restringido y cifrado en reposo cuando esté disponible. El archivo contiene datos personales; no lo adjuntes a incidencias ni lo compartas por correo abierto.
- Conserva la fecha y versión del archivo. Al retirar una copia antigua, elimínala también de la papelera y de cualquier réplica bajo tu control.
- Las copias JSON y Excel incluyen datos de negocio. No incluyen usuarios ni sesiones de Supabase Auth, contraseñas, tokens, claves, Storage ni configuración de infraestructura.

## Restaurar una copia de negocio

La operación requiere ventana de mantenimiento y un destino PostgreSQL migrado sin datos de negocio. No se ejecuta desde la API ni combina datos existentes.

### Permisos de la conexión de migración

Antes del primer arranque que aplique migraciones, aprovisiona el LOGIN DDL dedicado `pilates_migrator` como no superusuario y con propiedad/DDL únicamente sobre el esquema de la aplicación. No le concedas acceso al esquema administrado `auth` ni a `auth.uid()`; Supabase puede impedir que `postgres` delegue esos permisos porque no es propietario ni tiene grant option.

La revisión Alembic `0007_verified_request_identity` sustituye las cuatro funciones de autorización para que lean el `sub` UUID de `request.jwt.claims`, que FastAPI fija solo después de validar el JWT contra Supabase Auth. En bases nuevas, el runner difiere `check_function_bodies` solo al atravesar las definiciones históricas de `0005`; `0007` lo reactiva y valida las funciones finales dentro de la misma transacción antes de que el servicio quede listo. El helper schema-qualified `public.app_verified_auth_user_id()` falla cerrado si falta el marcador privado `pilates.server_request=1`, faltan los claims o su JSON/UUID no es válido. Su ejecución está revocada a `PUBLIC`, `anon`, `authenticated` y `pilates_app`; solo se usa desde las funciones `SECURITY DEFINER` propiedad del migrador. Las policies RLS y las comprobaciones del marcador no se relajan. La interfaz Data API no establece el marcador privado, así que las peticiones directas siguen sin acceder a datos protegidos ni ejecutar operaciones reservadas a FastAPI. `0007` es solo hacia delante; al revertir una versión de la aplicación, deja el esquema en esta revisión y no ejecutes `alembic downgrade` a `0006`.

Comprueba que el migrador no tiene acceso al esquema Auth y que el helper conserva sus permisos mínimos:

```sql
SELECT has_schema_privilege('pilates_migrator', 'auth', 'USAGE');
SELECT has_function_privilege(
    'authenticated', 'public.app_verified_auth_user_id()', 'EXECUTE'
);
```

Ambas consultas deben devolver `false`. No cambies la propiedad del esquema Auth ni uses el rol de migración para peticiones de la aplicación. Si la instalación usa otro nombre de LOGIN DDL, confirma las mismas fronteras para ese rol.

1. Detén el tráfico de la aplicación y elige una base de ensayo o un destino vacío aprobado. No pruebes el procedimiento contra producción.
2. Configura `MIGRATION_DATABASE_URL` en el entorno seguro del operador. Usa la conexión propietaria reservada a migraciones; no pongas credenciales en la línea de comandos, YAML, logs o este runbook.
3. Ejecuta `uv run python scripts/restore_business_backup.py <ruta-de-la-copia.json>` desde la raíz del repositorio. El script aplica las migraciones y después abre una conexión operadora independiente con `MIGRATION_DATABASE_URL` para comprobar versión/IDs/referencias y restaurar todo dentro de una transacción. No usa el motor PostgreSQL de consultas de la aplicación ni cambia al rol `authenticated`. Rechaza destinos con datos, copias desconocidas o referencias inválidas. No carga datos de ejemplo.
4. La restauración preserva los IDs internos de alumnos, cuentas y auditoría. Borra todos los UUID de Auth, desactiva las cuentas y exige un cambio inicial de contraseña. El estado exportado nunca concede acceso.
5. Crea o confirma manualmente la cuenta Auth de Administradora. Ejecuta [supabase-bootstrap-admin.md](supabase-bootstrap-admin.md) con su UUID y correo verificado: si la copia contiene una fila Administradora, el script conserva su ID interno y la vuelve a vincular; si no, aprovisiona la primera Administradora. El procedimiento nunca confía en un rol proporcionado por el archivo.
6. La Administradora vuelve a vincular cada Alumno por ID interno y correo verificado desde el flujo de creación de cuenta. Para cuentas restauradas, el servidor conserva el ID interno y activa el vínculo nuevo con cambio inicial obligatorio. Comprueba acceso con cuentas sintéticas antes de reabrir el servicio.
7. El proveedor puede requerir un procedimiento distinto para recuperar Auth, claves, RLS/grants, objetos de Storage o infraestructura. El JSON no restaura esos componentes ni promete una recuperación integral.
