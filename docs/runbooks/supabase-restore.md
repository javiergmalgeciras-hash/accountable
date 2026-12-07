# Copias y restauración de datos de negocio

## Custodia de copias

- Descarga una copia JSON manual cada semana desde **Copias de seguridad y exportación** y conserva las cuatro versiones más recientes.
- Guarda las copias en una ubicación local o cloud con acceso restringido y cifrado en reposo cuando esté disponible. El archivo contiene datos personales; no lo adjuntes a incidencias ni lo compartas por correo abierto.
- Conserva la fecha y versión del archivo. Al retirar una copia antigua, elimínala también de la papelera y de cualquier réplica bajo tu control.
- Las copias JSON y Excel incluyen datos de negocio. No incluyen usuarios ni sesiones de Supabase Auth, contraseñas, tokens, claves, Storage ni configuración de infraestructura.

## Restaurar una copia de negocio

La operación requiere ventana de mantenimiento y un destino PostgreSQL migrado sin datos de negocio. No se ejecuta desde la API ni combina datos existentes.

### Permisos de la conexión de migración

Antes del primer arranque que aplique migraciones, aprovisiona el LOGIN DDL dedicado `pilates_migrator` como no superusuario y con propiedad/DDL únicamente sobre el esquema de la aplicación. La identidad administradora autorizada para aprovisionar la base debe concederle también estos permisos puntuales sobre la función de Supabase Auth:

```sql
GRANT USAGE ON SCHEMA auth TO pilates_migrator;
GRANT EXECUTE ON FUNCTION auth.uid() TO pilates_migrator;
```

Las funciones `SECURITY DEFINER` de la aplicación las crea ese LOGIN y llaman a `auth.uid()` tanto al validarse como al ejecutarse bajo su propietario. Estos permisos no dan acceso a `auth.users`, no permiten crear objetos en `auth` y no se conceden a `PUBLIC` ni a `pilates_app`. No cambies la propiedad del esquema Auth ni uses el rol de migración para peticiones de la aplicación. Verifica los grants con `has_schema_privilege('pilates_migrator', 'auth', 'USAGE')` y `has_function_privilege('pilates_migrator', 'auth.uid()', 'EXECUTE')` antes de migrar. Si la instalación usa otro nombre de LOGIN DDL, aplica y verifica los permisos para ese rol propietario.

1. Detén el tráfico de la aplicación y elige una base de ensayo o un destino vacío aprobado. No pruebes el procedimiento contra producción.
2. Configura `MIGRATION_DATABASE_URL` en el entorno seguro del operador. Usa la conexión propietaria reservada a migraciones; no pongas credenciales en la línea de comandos, YAML, logs o este runbook.
3. Ejecuta `uv run python scripts/restore_business_backup.py <ruta-de-la-copia.json>` desde la raíz del repositorio. El script aplica las migraciones, comprueba versión/IDs/referencias y restaura todo dentro de una transacción. Rechaza destinos con datos, copias desconocidas o referencias inválidas. No carga datos de ejemplo.
4. La restauración preserva los IDs internos de alumnos, cuentas y auditoría. Borra todos los UUID de Auth, desactiva las cuentas y exige un cambio inicial de contraseña. El estado exportado nunca concede acceso.
5. Crea o confirma manualmente la cuenta Auth de Administradora. Enlázala con su cuenta interna por ID y correo verificado usando la conexión de migración; conserva el rol definido por el procedimiento operativo, no el rol del archivo. Sigue [supabase-bootstrap-admin.md](supabase-bootstrap-admin.md) para el alta inicial.
6. La Administradora vuelve a vincular cada Alumno por ID interno y correo verificado desde el flujo de creación de cuenta. Para cuentas restauradas, el servidor conserva el ID interno y activa el vínculo nuevo con cambio inicial obligatorio. Comprueba acceso con cuentas sintéticas antes de reabrir el servicio.
7. El proveedor puede requerir un procedimiento distinto para recuperar Auth, claves, RLS/grants, objetos de Storage o infraestructura. El JSON no restaura esos componentes ni promete una recuperación integral.
