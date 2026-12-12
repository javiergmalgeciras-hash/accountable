# Alta manual de la primera Administradora

Este procedimiento se ejecuta en un proyecto Supabase de ensayo o en el proyecto aprobado por el centro para aprovisionar la primera Administradora o volver a vincular la fila Administradora de una copia restaurada. No existe registro público ni endpoint de bootstrap.

1. En Supabase Auth, crea o selecciona la cuenta existente de la Administradora y confirma que el correo está verificado. Si acabas de crearla, entrega la contraseña temporal por un canal seguro.
2. Un operador autorizado verifica en Auth el UUID, el correo y la confirmación del usuario. No concedas acceso a `auth.users` a la conexión de migración. No uses la clave `service_role` en el navegador ni guardes credenciales en Git.
3. Desde PowerShell, en la raíz del repositorio, ejecuta el script operador:

```powershell
uv run --no-sync --env-file .env python scripts/bootstrap_admin.py
```

`uv` carga `MIGRATION_DATABASE_URL` del archivo local sin mostrarlo ni pasarlo como argumento. El script pide el UUID y el correo con entrada oculta, comprueba que la conexión sea `pilates_migrator`, que la base esté en `0008_alembic_version_rls`, que ese rol sea dueño de `application_accounts`, que no tenga `USAGE` en `auth` y que pueda insertar. Si encuentra una fila Administradora restaurada e inactiva con ese correo y sin UUID Auth, vincula el Auth verificado conservando el identificador interno y exige cambiar la contraseña inicial. Si no encuentra esa fila, inserta la primera cuenta Administradora. Si ya existe el vínculo correcto no cambia datos; ante cualquier conflicto, no confirma la transacción.

4. El script verifica el registro antes de confirmar la transacción. No copies el UUID ni el correo a tickets, logs o documentación.
5. La Administradora inicia sesión, cambia la contraseña inicial y comprueba su acceso a las rutas de administración. La aplicación valida cada token contra Supabase Auth y deriva sus permisos de `application_accounts`.

El LOGIN `pilates_migrator` no necesita `USAGE` en el esquema `auth` ni `EXECUTE` sobre `auth.uid()`: las funciones de autorización usan los claims verificados que FastAPI fija por transacción. No cambies la propiedad de esquemas administrados de Supabase para aprovisionar la cuenta.

Para recuperar el sistema tras una restauración de negocio, sigue [supabase-restore.md](supabase-restore.md). Ese proceso conserva los IDs internos, pero elimina los vínculos a UUID Auth y deja las cuentas inactivas.
