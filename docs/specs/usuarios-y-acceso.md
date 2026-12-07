# Usuarios y acceso

## Roles

La aplicación tiene exactamente dos roles autenticados: **Administradora** y **Alumno**. No hay registro público. Solo una administradora puede crear cuentas de alumnos.

## Requisitos funcionales

| ID    | Requisito                                                                                                                                                                            |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| RF-14 | Los dos roles usan Supabase Auth. La administradora crea cuentas de alumnos; cada alumno puede iniciar sesión para consultar su propia información y usar sus funciones autorizadas. |

## Autenticación y cuentas

- La autenticación usa Supabase Auth con correo electrónico y contraseña.
- Cada cuenta de alumno tiene un correo único. Se vincula con el registro del alumno mediante su identificador interno inmutable, independiente del nombre, teléfono y correo.
- Al crear una cuenta, la administradora proporciona un correo y establece una contraseña inicial. Comunica las credenciales iniciales al alumno por un medio privado; el alumno debe cambiar la contraseña en su primer inicio de sesión.
- Las contraseñas no se guardan en tablas de negocio ni se exponen en registros de aplicación o respuestas de la API. La recuperación automática de contraseña está fuera de este cambio.

## Autorización y privacidad

- El backend valida la autenticación y autoriza cada solicitud protegida. En producción, PostgreSQL usa políticas RLS para reforzar el aislamiento por rol y alumno.
- El navegador contiene únicamente la clave publicable de Supabase; las operaciones privilegiadas se realizan en el backend.
- La administradora puede acceder a las funciones de gestión del centro. Un alumno puede consultar sus propios datos, clases y reservas, comunicar ausencias, reservar recuperaciones elegibles y ver los totales de capacidad de las clases.
- Dar de baja a un alumno desactiva su acceso a la aplicación, incluso si conserva una sesión activa: sus solicitudes protegidas se rechazan. El registro del alumno y sus datos históricos de negocio se conservan.
- Ni la interfaz ni la API deben revelar a un alumno los nombres, teléfonos o reservas individuales de otros alumnos. El alumno puede ver la capacidad total, las plazas reservadas y las plazas disponibles de cada clase.
- Las páginas y rutas API protegidas no admiten acceso sin autenticación. La autorización se aplica aunque se omita el frontend.

## Criterios de aceptación

- Las cuentas autenticadas tienen uno de los dos roles permitidos; no existe registro público.
- Solo una administradora puede crear cuentas de alumnos. La contraseña inicial se cambia al primer acceso y nunca aparece en tablas de negocio, registros o respuestas API.
- Las cuentas de alumno quedan vinculadas por un identificador interno inmutable, y cada correo autenticado es único.
- Dar de baja a un alumno bloquea sus nuevas solicitudes protegidas incluso si conserva una sesión activa, y conserva el registro y las referencias históricas.
- Un alumno no puede obtener datos personales ni reservas individuales de otra persona mediante la interfaz o la API.
