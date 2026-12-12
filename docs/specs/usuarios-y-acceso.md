# Usuarios y acceso

## Roles

La aplicación tiene exactamente dos roles autenticados: **Administradora** y **Alumno**. No hay registro público. Solo una administradora puede crear cuentas de alumnos.

## Requisitos funcionales

| ID    | Requisito                                                                                                                                                                            |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| RF-14 | Los dos roles usan Supabase Auth. La administradora crea cuentas de alumnos; cada alumno puede iniciar sesión para consultar su propia información y usar sus funciones autorizadas. |

## Autenticación y cuentas

- La autenticación usa Supabase Auth con correo electrónico y contraseña.
- En desarrollo (`npm run dev` con SQLite), una autenticación sintética local permite usar las cuentas ficticias creadas por `npm run seed` sin Supabase. Solo el proceso de desarrollo activa este modo; el arranque falla si se intenta combinar con PostgreSQL o producción. La aplicación compartida y Render nunca habilitan autenticación sintética.
- Cada cuenta de alumno tiene un correo único. Se vincula con el registro del alumno mediante su identificador interno inmutable, independiente del nombre, teléfono y correo. El identificador interno de cuenta también es estable y no depende del UUID que genere Supabase Auth.
- Al crear una cuenta, la administradora proporciona un correo y establece una contraseña inicial. Comunica las credenciales iniciales al alumno por un medio privado; el alumno debe cambiar la contraseña en su primer inicio de sesión.
- La lista de alumnos indica si cada ficha tiene una cuenta activa y permite crear el acceso únicamente cuando falta. La contraseña inicial se borra del formulario al enviar y la interfaz recuerda comunicar las credenciales por un medio privado.
- Las contraseñas no se guardan en tablas de negocio ni se exponen en registros de aplicación o respuestas de la API. La recuperación automática de contraseña está fuera de este cambio.
- El backend aplica el cambio obligatorio de contraseña a todas las rutas de negocio. Mientras esté pendiente, solo permite completar el cambio inicial y cerrar sesión; ocultar páginas en el frontend no sustituye esta regla.
- Después del cambio inicial, el navegador renueva la sesión de Supabase y vuelve a validarla con el backend antes de abrir áreas de negocio. Si la sesión anterior ya no es renovable, inicia sesión con la nueva contraseña; si no puede establecer una sesión válida, cierra el acceso.
- El rol y el estado de la cuenta se asignan y modifican en el servidor, no desde campos de petición ni metadata editable del usuario. La primera cuenta Administradora se aprovisiona manualmente mediante un procedimiento operador seguro.
- Después de restaurar datos de negocio, las cuentas quedan desactivadas y sin UUID Auth. El estado incluido en el export sirve solo como referencia de revisión: no autoriza una cuenta por sí solo. El operador vincula la cuenta Auth verificada de la Administradora con la fila Administradora restaurada por su correo, conserva su identificador interno y exige un cambio inicial de contraseña; si no existe una fila restaurada, aprovisiona manualmente la primera cuenta. Después, la Administradora puede crear y vincular una cuenta Auth nueva con un registro de alumno existente, verificando el identificador estable y el correo. El backend controla rol/estado. La recreación de Auth no cambia los identificadores de alumno, cuenta ni auditoría.

## Autorización y privacidad

- El backend valida la autenticación y autoriza cada solicitud protegida. En producción, PostgreSQL usa políticas RLS para reforzar el aislamiento por rol y alumno.
- Las operaciones privilegiadas de Supabase Auth usan una credencial solo servidor, separada del acceso PostgreSQL ordinario.
- El navegador contiene únicamente la clave publicable de Supabase; las operaciones privilegiadas se realizan en el backend.
- La administradora puede acceder a las funciones de gestión del centro. Un alumno puede consultar sus propios datos, clases y reservas, comunicar ausencias, reservar recuperaciones elegibles y ver los totales de capacidad de las clases.
- Dar de baja a un alumno desactiva su acceso a la aplicación, incluso si conserva una sesión activa: sus solicitudes protegidas se rechazan. El registro del alumno y sus datos históricos de negocio se conservan.
- Ni la interfaz ni la API deben revelar a un alumno los nombres, teléfonos o reservas individuales de otros alumnos. El alumno puede ver la capacidad total, las plazas reservadas y las plazas disponibles de cada clase.
- Las páginas y rutas API protegidas no admiten acceso sin autenticación. La autorización se aplica aunque se omita el frontend.

## Criterios de aceptación

- Las cuentas autenticadas tienen uno de los dos roles permitidos; no existe registro público.
- Solo una administradora puede crear o volver a vincular cuentas de alumnos. La contraseña inicial se cambia al primer acceso y nunca aparece en tablas de negocio, registros o respuestas API; la API deniega llamadas directas a rutas ordinarias mientras el cambio siga pendiente. Tras el cambio, se renueva y valida la sesión antes de permitir el acceso de negocio.
- Las cuentas de alumno quedan vinculadas por un identificador interno inmutable, y cada correo autenticado es único.
- El identificador de cuenta, las relaciones y la auditoría se conservan al recrear un usuario Auth; su nuevo UUID se vincula en el servidor y no habilita acceso antes de verificarse.
- Dar de baja a un alumno bloquea sus nuevas solicitudes protegidas incluso si conserva una sesión activa, y conserva el registro y las referencias históricas.
- Un alumno no puede obtener datos personales ni reservas individuales de otra persona mediante la interfaz o la API.
