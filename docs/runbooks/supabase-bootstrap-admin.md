# Alta manual de la primera Administradora

Este procedimiento se ejecuta una sola vez en un proyecto Supabase de ensayo o en el proyecto aprobado por el centro. No existe registro público ni endpoint de bootstrap.

1. Crea una persona de acceso desde Supabase Auth con el correo de la Administradora. Confirma el correo y entrega una contraseña temporal por un canal seguro.
2. Usa la conexión de migración, con permisos de propietario, para vincular el usuario Auth a una cuenta interna. No uses la clave `service_role` en el navegador ni guardes credenciales en Git.
3. En el SQL de ejemplo, sustituye el UUID y correo por los valores comprobados del usuario Auth. Genera un ID interno nuevo y único. La cuenta empieza con cambio obligatorio de contraseña:

```sql
INSERT INTO public.application_accounts
    (id, auth_user_id, student_id, email, role, active,
     must_change_password, created_at)
SELECT gen_random_uuid()::text, u.id::text, NULL, lower(u.email),
       'administrator', true, true, now()
FROM auth.users AS u
WHERE u.id = '<UUID Auth verificado>'
  AND lower(u.email) = lower('<correo de la Administradora>')
  AND u.email_confirmed_at IS NOT NULL;
```

4. Comprueba que se insertó exactamente una fila y que su rol es `administrator`, su vínculo de Alumno es `NULL` y `must_change_password` es verdadero. No copies el UUID ni una contraseña a tickets, logs o documentación.
5. La Administradora inicia sesión, cambia la contraseña temporal y comprueba su acceso a las rutas de administración. La aplicación valida cada token contra Supabase Auth y deriva sus permisos de `application_accounts`.

Para recuperar el sistema tras una restauración de negocio, sigue [supabase-restore.md](supabase-restore.md). Ese proceso conserva los IDs internos, pero elimina los vínculos a UUID Auth y deja las cuentas inactivas.
