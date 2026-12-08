# Alta manual de la primera Administradora

Este procedimiento se ejecuta una sola vez en un proyecto Supabase de ensayo o en el proyecto aprobado por el centro. No existe registro público ni endpoint de bootstrap.

1. Crea una persona de acceso desde Supabase Auth con el correo de la Administradora. Confirma el correo y entrega una contraseña temporal por un canal seguro.
2. Un operador autorizado de Supabase verifica en Auth el UUID, el correo y la confirmación del usuario. La conexión de migración se usa únicamente para insertar el vínculo en `application_accounts`; no le concedas acceso a `auth.users` para este paso. No uses la clave `service_role` en el navegador ni guardes credenciales en Git.
3. En el SQL de ejemplo, sustituye el UUID y correo por los valores verificados del usuario Auth. Genera un ID interno nuevo y único. La cuenta empieza con cambio obligatorio de contraseña:

```sql
INSERT INTO public.application_accounts
    (id, auth_user_id, student_id, email, role, active,
     must_change_password, created_at)
VALUES (gen_random_uuid()::text, '<UUID Auth verificado>', NULL,
        lower('<correo verificado de la Administradora>'),
        'administrator', true, true, now());
```

4. Comprueba que se insertó exactamente una fila y que su rol es `administrator`, su vínculo de Alumno es `NULL` y `must_change_password` es verdadero. No copies el UUID ni una contraseña a tickets, logs o documentación.
5. La Administradora inicia sesión, cambia la contraseña temporal y comprueba su acceso a las rutas de administración. La aplicación valida cada token contra Supabase Auth y deriva sus permisos de `application_accounts`.

El LOGIN `pilates_migrator` no necesita `USAGE` en el esquema `auth` ni `EXECUTE` sobre `auth.uid()`: las funciones de autorización usan los claims verificados que FastAPI fija por transacción. No cambies la propiedad de esquemas administrados de Supabase para aprovisionar la cuenta.

Para recuperar el sistema tras una restauración de negocio, sigue [supabase-restore.md](supabase-restore.md). Ese proceso conserva los IDs internos, pero elimina los vínculos a UUID Auth y deja las cuentas inactivas.
