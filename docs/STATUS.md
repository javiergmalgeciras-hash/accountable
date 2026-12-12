# Estado del proyecto

## Revisión independiente — 2026-12-13

1. **Corregido (agrupado con 4) — Alta de cuentas y compensación Auth.** Los errores de integridad PostgreSQL/SQLite se convierten en 404/409 después de intentar borrar la identidad Auth recién creada. `delete_auth_user` verifica fallos de red y códigos HTTP; si no puede confirmar la limpieza, devuelve un error visible en vez de ocultarlo. Pruebas unitarias cubren duplicados, alumno inexistente, fallo de limpieza y respuestas HTTP; el harness PostgreSQL verifica SQLSTATE 23503/23514.
2. **Riesgo aceptado — Concurrencia SQLite entre procesos.** El modo local soportado inicia un solo worker de API (`scripts/run-local-dev-api.mjs`); la concurrencia de producción se protege con PostgreSQL y sus bloqueos. Ejecutar varias APIs contra la misma SQLite no es una configuración soportada.
3. **Corregido — Campos de cuenta ignorados en el alta de alumno.** `StudentWrite` prohíbe campos desconocidos y ya no declara correo/contraseña inicial; la regresión confirma HTTP 422 y que no se crea la ficha.
4. **Corregido (duplicado de 1) — Error de integridad no controlado.** Se traduce el error al contrato HTTP 404/409 y se confirma la compensación; la mención a revocar una ausencia con recuperación activa es un falso positivo: el servicio la rechaza con `DomainError` antes de modificar la ausencia o su derecho.
5. **Falso positivo — Bloqueo de revocación y consultas en movimiento.** `revoke_absence` bloquea primero el derecho que usa la reserva y las sesiones, vuelve a leer los estados bajo bloqueo y rechaza derechos consumidos o reservas existentes. Las lecturas de `move_recovery` refrescan el estado después de tomar cada bloqueo.
6. **Aplazado — Reservas confirmadas futuras al dar de baja.** Las fichas exigen conservar historial, pero no especifican si una reserva de recuperación futura confirmada se cancela. No se inventó una política que libere plazas o altere reservas.
7. **Falso positivo — Revocación de cuenta si falla el ban Auth.** El backend consulta la cuenta vinculada en cada solicitud y rechaza cuentas inactivas con HTTP 403; el ban de Auth es una defensa adicional.
8. **Corregido — Bootstrap después de restaurar.** El operador puede volver a vincular la fila Administradora restaurada con Auth verificado por correo, conservando el ID interno y forzando cambio inicial de contraseña. El test PostgreSQL cubre el vínculo y la repetición idempotente; el destino de restore sigue exigiendo estar vacío.
9. **Corregido — Texto de fecha/hora.** Se corrigió el texto mal codificado y se añadió una regresión del mensaje UTF-8.
10. **Falso positivo — E2E y estrategia CI.** CI conserva `check:quick` y un job PostgreSQL aislado; `docs/TECH_STACK.md` define E2E como validación local. No se cambió esa estrategia.
11. **Falso positivo — Sesiones de grupos inactivos.** No hay una ruta de aplicación que desactive grupos o deshabilite sesiones; la elegibilidad y las reservas de Alumnos filtran ambos estados. La vista administrativa podría mostrar estados modificados directamente en la base, pero eso no forma parte de un flujo soportado.

**Validación final (2026-12-13):** `npm.cmd run check` pasó las 10 comprobaciones: Vitest 119/119 (86,95 % de cobertura de líneas), pytest 154 pasadas y 19 pruebas PostgreSQL omitidas (85,77 % de cobertura backend), y Playwright 20/20. Prettier, ESLint, Ruff, TypeScript, `ty`, hooks y Gitleaks pasaron; Gitleaks no encontró secretos. No está configurada `PILATES_TEST_POSTGRES_URL`, Docker no está activo y no hay servidor PostgreSQL local; las nuevas regresiones PostgreSQL quedan pendientes del job aislado de CI. Gitleaks avisó que no pudo leer `.pytest_cache`; el build también emitió avisos no bloqueantes de tamaño del bundle y modo de módulo ESM. No se accedió a Supabase ni se creó ningún commit.

## Deploy — Review findings and next steps

Se corrigieron los hallazgos 1, 2, 4, 5 y 6 el 2026-12-12. El hallazgo 3 se aplaza porque la migración de datos históricos está fuera del alcance acordado.

1. **Resuelto · Alto — Restauración PostgreSQL desde el CLI.** `scripts/restore_business_backup.py` migra el destino y restaura con una conexión operadora `MIGRATION_DATABASE_URL`, separada del motor de la aplicación y sin cambio al rol `authenticated`. La prueba CLI unitaria test_restore_cli_uses_operator_connection_instead_of_runtime_database verifica el enrutamiento con una URL de runtime distinta; la prueba PostgreSQL invoca el CLI real.
2. **Resuelto · Alto — Inicio de sesión local sin Supabase.** `npm run dev` activa autenticación sintética solo en el proceso local de API y con SQLite. El lanzador elimina del proceso las banderas E2E y las variables de Supabase y migración heredadas; la API rechaza PostgreSQL y detecta producción mediante `PILATES_ENV`, `RENDER` o `RENDER_SERVICE_ID`. Render declara `PILATES_ENV=production`. El modo compartido usa Supabase.
3. **Aplazado · Medio — Ausencias y reservas históricas en SQLite legado.** La migración de esta historia queda fuera del alcance acordado: interpretar aceptaciones antiguas como derechos exigiría definir elegibilidad y preservar reservas sin crear derechos no autorizados. No se convierte ni elimina esa historia. Antes de DDL, el preflight de solo lectura bloquea revisiones `0001`–`0004` con ausencias aceptadas o filas de recuperación; también bloquea teléfonos de alumno ausentes, inválidos o duplicados tras normalizarlos a E.164. `scripts/preflight_local_sqlite.py` informa solo IDs/tipos y cantidades, y el upgrade aborta conservando revisión, esquema y filas. `test_legacy_recovery_history_blocks_sqlite_upgrade_before_ddl` comprueba el bloqueo y la conservación. Cualquier migración histórica requiere un cambio con alcance aprobado.
4. **Resuelto · Medio — Notificación repetida tras revocar una ausencia.** La API busca cualquier registro previo del mismo alumno y clase antes de validar el preaviso; una repetición —también desde el portal del Alumno después de comenzar la clase— devuelve HTTP 409. Se conservan la ausencia y el derecho revocados y no se inserta un duplicado ni se produce HTTP 500.
5. **Resuelto · Medio — Comandos `seed` y `empty`.** El CLI rechaza PostgreSQL y los marcadores de producción antes de migrar o abrir la base; `run_operation` y `clear_data` vuelven a validar el motor y el entorno antes de confirmar o escribir. El borrado elimina primero auditoría y cuentas y luego sus registros referenciados. Requiere confirmación explícita.
6. **Resuelto · Medio — Auditoría de ediciones administrativas.** Editar el perfil/asignaciones de un alumno o un grupo requiere motivo y registra actor y valores anteriores/nuevos atómicamente. Dar de baja a un alumno también exige motivo y audita su estado y asignaciones junto con la desactivación de la cuenta.

- **Aislamiento de Vitest y validación local:** cada ejecución escribe la cobertura en un directorio temporal único bajo `.cache`, evitando colisiones entre checks concurrentes. Dos ejecuciones Vitest simultáneas pasaron 119/119 cada una. `npm.cmd run check` pasó las 10 comprobaciones: Vitest 119/119 (86,95 % de cobertura de líneas), pytest 151 pasadas (85,64 % de cobertura; 17 pruebas PostgreSQL omitidas) y Playwright 20/20, además de Ruff, ESLint, TypeScript, `ty`, Gitleaks y hooks. Gitleaks no encontró secretos; emitió un aviso no bloqueante al omitir un `.pytest_cache` sin permisos. La fábrica de restauración toma solo `MIGRATION_DATABASE_URL`; una regresión verifica que no use `DATABASE_URL` y que el motor de runtime siga exigiendo contexto autenticado. No hay `PILATES_TEST_POSTGRES_URL` configurada y el daemon Docker local no está disponible; la prueba CLI PostgreSQL debe validarse en CI.
- **check:quick tras aviso de formato y timeouts:** Prettier marcaba 61 archivos por diferencias LF/CRLF del checkout de Windows (`core.autocrlf=true`); `.prettierrc.json` usa `endOfLine: auto` para respetar el final de línea existente sin reescribir fuentes. El reintento pasó las 10 comprobaciones: Vitest 119/119 y pytest 151/151 (85,64 % de cobertura; 17 pruebas PostgreSQL omitidas). Los cuatro timeouts del primer intento no se reprodujeron; no se cambiaron los límites de las pruebas.
- **Desarrollo local:** pytest pasó las 10 pruebas de autenticación sintética; el check rápido volvió a pasar después de los cambios. `npm run dev` levantó API y Vite con una SQLite desechable; `/api/health` informó modo `local`, `/api/auth/config` devolvió la URL local y el inicio de sesión sintético respondió correctamente. La ejecución no utilizó Supabase ni la base de desarrollo habitual.
- No se modificó el proyecto Supabase activo, no se debilitaron controles de seguridad ni se ejecutaron comandos destructivos contra bases externas. El trabajo se limitó a los hallazgos autorizados, sus pruebas y documentación, sin refactorizaciones ajenas al alcance.

## Endurecimiento tras la revisión de seguridad de Supabase — 2026-12-10

- **Alembic:** la revisión `0008_alembic_version_rls` activa RLS en `public.alembic_version` solo en PostgreSQL. No usa `FORCE`, no crea policies ni grants y es hacia delante. `pilates_migrator` conserva lectura y escritura por ser propietario; se actualizó el control de revisión del bootstrap y su runbook. La base Supabase viva no se modificó: allí la tabla sigue pendiente de esta migración; la revisión previa confirmó que los roles de aplicación no tenían grants efectivos sobre ella.
- **Funciones privilegiadas:** se conservan las 11 funciones `SECURITY DEFINER` y sus controles de identidad, rol y marcador verificado. La revisión previa no confirmó vulnerabilidades en ellas. La nueva suite PostgreSQL comprueba los grants efectivos, llamadas RPC directas con claims que intentan suplantar el marcador, identidades cruzadas, funciones exclusivas de Administradora y cuentas inactivas o pendientes. `application_accounts` mantiene RLS sin policies de forma intencional: no se expone a los roles de aplicación y se consulta por las rutas autorizadas existentes.
- **Hallazgos pendientes:** la protección de contraseñas filtradas sigue desactivada en Supabase; no se cambió la configuración y el plan contratado no quedó verificado, así que queda confirmar disponibilidad y activarla desde Auth si el tier lo permite. Las advertencias del asesor sobre funciones y tablas privadas siguen siendo informativas; el esquema gestionado por Supabase no se modificó.
- **Validación local:** `npm.cmd run check` pasó las 10 comprobaciones: Vitest 119/119 con 87,23 % de cobertura de líneas, pytest 126 pasadas con 17 omisiones PostgreSQL y 84,36 % de cobertura backend, y Playwright 20/20. Ruff, `ty`, ESLint, TypeScript, hooks y Gitleaks pasaron. `npm.cmd run test:postgres` no pudo iniciar: falta `PILATES_TEST_POSTGRES_URL`; Docker Desktop está instalado, pero el daemon local no pudo arrancarse. Por tanto, las nuevas regresiones PostgreSQL están añadidas pero aún no ejecutadas contra una instancia efímera.
- No se conectó ni modificó Supabase, no se tocaron esquemas administrados y no se creó ningún commit.

## Validación de sesión y revisión responsive — 2026-12-09

- **Causa corregida:** después del cambio inicial de contraseña, el frontend quitaba el bloqueo local pero conservaba el bearer token previo. Supabase puede invalidar esa sesión tras cambiar la contraseña, y la siguiente petición protegida volvía a validar un token obsoleto. Ahora el navegador renueva la sesión; si el refresh ya no sirve, inicia sesión con la nueva contraseña, establece el token y valida de nuevo la sesión con FastAPI. Ante cualquier fallo, cierra la sesión y bloquea el acceso.
- **Regresiones:** Vitest cubre refresh, reautenticación de respaldo, aceptación del token `TOKEN_REFRESHED` y fallo cerrado. La autenticación sintética invalida el token anterior tras cambiar la clave. Playwright cubre cambio inicial y acceso a Alumnos después de renovar, cierre de sesión, rechazo de acceso API directo y aislamiento entre dos alumnos.
- **Corrección responsive:** se aumentó a 120 px el espacio inferior del shell de administración móvil para que la navegación fija de dos filas (unos 107 px) no tape el final del contenido.
- **`npm.cmd run check`:** las 10 comprobaciones pasaron. Vitest: 119/119, 87,23 % de cobertura de líneas. pytest: 126 pasadas, 14 PostgreSQL omitidas por falta de `PILATES_TEST_POSTGRES_URL`, 84,36 % de cobertura backend. Playwright: 20/20. Prettier, ESLint, Ruff, TypeScript, `ty`, hooks Codex y Gitleaks terminaron correctamente; Gitleaks no encontró secretos. Se observaron avisos no bloqueantes: Gitleaks no pudo leer un `.pytest_cache` antiguo, Vite señaló un bundle >500 kB y pytest emitió avisos deprecados de dependencias.
- **Revisión local:** las vistas autenticadas se abrieron con Administradora y Alumno sintéticos en SQLite aislada, a 1440 × 900 y 390 × 844. Se capturaron Agenda (día y semana), Alumnos, Grupos y horarios, Ausencias y recuperaciones, Calendario, Ajustes, Correcciones administrativas, Copias, portal del Alumno y acceso. Las 23 capturas de esta revisión están en `.playwright-mcp/` con prefijo `ui-20261209-`. La inspección directa confirmó la identidad azul, contenido dentro del ancho móvil y datos del propio Alumno; no se reprodujo recorte del título de Copias. El único error de consola observado fue `GET /favicon.ico` con HTTP 404.
- **Informe del subagente `ui-check`:** no pudo revisar las páginas ni emitir hallazgos visuales; informó que su navegador estaba ocupado y no logró abrir las imágenes locales. El agente principal inspeccionó las capturas manualmente. No se conectó ni modificó Supabase, y no se cambió la base de datos real.
- **Pendiente:** ejecutar las 14 pruebas PostgreSQL contra una instancia efímera cuando esté disponible `PILATES_TEST_POSTGRES_URL`. El 404 del favicon no bloquea autenticación ni navegación y no se modificó dentro de este alcance. El servidor API local no volvió a iniciar después del check (código 1, sin error concluyente en la salida); no se reintentó. Por eso las capturas móviles reflejan la vista anterior al ajuste de 120 px y queda pendiente capturar el final del scroll con la barra ya despejada. El código ajustado sí pasó compilación, lint y las 20 pruebas E2E.
- **Tiempo transcurrido:** aproximadamente 9 horas de pared, incluida la interrupción del daemon y la reanudación del 2026-12-09. No se crearon commits.

## Script de bootstrap de la Administradora — 2026-12-08

- Se añadió `scripts/bootstrap_admin.py` para vincular un usuario Auth ya verificado usando `MIGRATION_DATABASE_URL`; el proceso no muestra URL, UUID ni correo. Comprueba rol, revisión Alembic, propietario y privilegios esperados, rechaza conflictos y usa una transacción para insertar una cuenta Administradora activa con cambio de contraseña inicial obligatorio.
- El runbook indica el comando PowerShell `uv run --no-sync --env-file .env python scripts/bootstrap_admin.py`. La operación no se ejecutó y no se accedió a Supabase.
- **Validación:** `ast.parse` confirmó sintaxis Python correcta y Ruff pasó para el script.

## Compatibilidad con el esquema Auth administrado — 2026-12-08

- Se añadió la migración hacia delante `0007_verified_request_identity`; las revisiones `0005` y `0006` quedan intactas para conservar la historia de entornos persistentes. Tras actualizar, las cuatro funciones de autorización usan `public.app_verified_auth_user_id()` en lugar de `auth.uid()`.
- El helper lee el `sub` UUID de `request.jwt.claims` que FastAPI fija después de validar el JWT. Exige `pilates.server_request=1`, devuelve `NULL` ante claims ausentes o malformados y no concede `EXECUTE` a `PUBLIC`, `anon`, `authenticated` ni `pilates_app`. Las policies, el marcador y la separación de roles se conservan.
- El harness ahora deja a `pilates_migrator` sin `USAGE` en `auth`. Las pruebas cubren el contexto inválido, el rechazo de llamada directa al helper y el rechazo de un RPC administrativo con claims pero sin marcador, además de RLS y privilegios.
- Runbooks y especificación técnica ya indican que no se deben conceder privilegios sobre `auth` ni cambiar la propiedad de esquemas Supabase.
- **Validación:** `npm.cmd run check:quick` pasó las 10 comprobaciones: Vitest 115/115 (87,39 % de líneas) y pytest 126 pasadas (84,40 % de cobertura backend). Se omitieron 14 pruebas PostgreSQL porque no está configurada `PILATES_TEST_POSTGRES_URL`; por eso falta la ejecución del harness contra PostgreSQL efímero. Ruff focal, compilación del parámetro SQLAlchemy y `git diff --check` pasaron. El reviewer completó una revisión focal sin hallazgos pendientes. No se conectó ni modificó Supabase y no se hizo commit.

## Arranque local de producción — 2026-12-08

- Se añadió `npm start`: desde la raíz, `npm.cmd start` en Windows PowerShell (`npm start` en macOS/Linux) compila `frontend/` y ejecuta `backend.app.main:app` en `http://127.0.0.1:8000`. FastAPI sirve la SPA compilada y la API.
- El arranque carga la configuración local con `uv run --env-file .env`; las migraciones usan `DATABASE_URL` y `MIGRATION_DATABASE_URL`, y la autenticación usa `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` y la clave de servidor `SUPABASE_SECRET_KEY`. `npm run dev` conserva SQLite y datos sintéticos.
- **Validación aislada:** `npm.cmd run build --workspace frontend` pasó. FastAPI arrancó con `uv run --env-file` y configuración sintética, migró una SQLite temporal hasta `0006_student_account_status`, devolvió `/api/health` en modo `local` y sirvió `/` con HTTP 200. `/api/auth/config` devolvió únicamente la URL y clave publicable ficticias; la clave de servidor no apareció en la respuesta. No se conectó ni modificó Supabase.
- Ver [README.md](../README.md#run-the-shared-app-locally) para los pasos exactos.

## Cierre de Build multi-user — 2026-12-08

- **Fases:** quedan implementadas las siete fases aprobadas del plan. La integración conserva SQLite local, Supabase Auth/PostgreSQL en el orden previsto, los roles Administradora/Alumno, las reservas y correcciones auditadas, scheduling, portal privado, exportación/restauración de negocio y preparación Render. Se actualizaron las fichas afectadas de `docs/specs/` y se corrigieron los hallazgos relevantes del reviewer, incluida la proyección segura de cuentas PostgreSQL y el cast de tipos de `app_export_accounts()`.
- **Checkpoints 1 y 2 confirmados en CI:** el run [47948669954](https://github.com/javiergmalgeciras-hash/accountable/actions/runs/47948669954), para `b78459992bda4b9a260d93cf0e6008e1d4a3ab8a`, terminó en verde tanto en `check` como en `PostgreSQL integration`; confirma los checkpoints de autorización/migraciones y esquema/contratos en ese commit. El árbol de esta tarea contiene cambios locales posteriores y sin commit, por lo que todavía necesita CI propio después de que el usuario los publique.
- **Subagentes y tiempo aproximado:** `phase3_recoveries` — política de ausencia, recuperaciones, bloqueos y correcciones: ~8 min; `phase4_scheduling` — grupos, horarios, clase puntual, festivos y ausencia rápida (~15 min), más cuenta/UI administrativa (~10 min); `phase7_platform` — exportaciones, restore, PostgreSQL, Render: ~30–40 min. `review_checkpoints` revisó hitos y `review_final` hizo revisión independiente de solo lectura; todos los hallazgos funcionales identificados se corrigieron. No se registró el tiempo de esas revisiones ni el de integración del agente principal.
- **ui-check:** revisó la pantalla pública a 390 × 844; campos y botón cumplen 44 px. No revisó vistas autenticadas: sus restricciones impiden enviar el formulario de acceso y el host de navegador aislado no estuvo disponible. La revisión visual de Admin/Alumno queda pendiente.
- **Pruebas del árbol local:** Vitest pasó 115/115 con 87,39 % de cobertura de líneas; pytest pasó 126 y omitió 13 pruebas PostgreSQL por falta de `PILATES_TEST_POSTGRES_URL`/servicio PostgreSQL local (84,40 % de cobertura backend); Playwright E2E pasó 19/19. Prettier, Ruff, `ty`, Gitleaks y hooks pasaron en la ejecución más reciente. El primer control completo detectó una espera de 5 s en una prueba de navegación; se hizo síncrona la interacción probada sin cambiar áreas ni aserciones. La segunda ejecución pasó las tres suites, pero ESLint/TypeScript señalaron una variable de prueba sin uso; se retiró esa variable y la prueba final de Vitest pasó.
- **Bloqueo del control final:** al validar `npm ci` del `buildCommand` de Render, el registro `registry.npmjs.org` rechazó la descarga de `zod-validation-error@4.0.2` con `EACCES`, incluso tras la aprobación de red. El reintento sin red informó que el paquete no estaba en caché; el acceso a la caché npm personal devolvió `EPERM`. `npm ci` dejó `node_modules` incompleto. El `npm run check:quick` posterior reportó que faltan `prettier`, `eslint`, `tsc` y `vitest`; pytest pasó con 126 pruebas y 13 omisiones PostgreSQL. Reintenté `npm ci` en sandbox y con elevación: persistió el mismo `EACCES`. No se cambiaron `package.json` ni `package-lock.json`. `uv sync --locked` sí pasó.
- **Render local:** el build del frontend dentro de E2E pasó. Con SQLite sintético, el arranque FastAPI migró hasta `0006_student_account_status`; `/api/health` devolvió `ok` y `/` devolvió 200 con la SPA. No se usaron secretos ni servicios externos. La verificación completa del `buildCommand` queda pendiente de restaurar npm.
- **Revisión PostgreSQL:** Docker y una URL local de pruebas no están disponibles; las 13 omisiones no validan por sí mismas las nuevas consultas/migraciones PostgreSQL de este árbol. El run verde citado valida el commit base, no este diff local; el nuevo CI debe correr antes de declarar verificado el último diff.
- **Límites de esta tarea:** se detiene en Build. No se accedió ni modificó Supabase, no se desplegó, no se hizo commit ni push. E2E regeneró las capturas del cambio `dark-mode`; ambas se restauraron exactamente desde `HEAD`. `git diff --check` pasó; persisten avisos CRLF informativos.

## Corrección de zona horaria en horarios de sesión — 2026-12-08

- **Causa raíz:** `new Date("YYYY-MM-DDTHH:mm:ss")` interpreta una fecha-hora sin offset en la zona del host. En CI con `TZ=UTC`, `09:30` se convertía en un instante que Europe/Madrid mostraba como `10:30`; `23:30` también cruzaba de forma aparente la medianoche.
- **Corrección:** `parseCenterDateTime` interpreta timestamps ISO sin offset como hora civil de `Europe/Madrid`, y conserva sin conversión los timestamps con `Z` u offset explícito. Para mantener la semántica del backend (`ZoneInfo`, `fold=0`), una hora repetida de otoño elige la primera ocurrencia y una hora inexistente de primavera avanza con el salto. La duración sigue sumándose como minutos transcurridos y el cruce de fecha se calcula en la zona del centro. Se aplicó a los formatos de sesiones, fechas y cambios mostrados por Agenda.
- **Regresiones:** los tests prueban tanto `UTC` como `Europe/Madrid`, con el caso 09:30–10:30, el límite de medianoche 23:30–01:00 (+1 día), offsets explícitos, el salto y la hora repetida de DST. Se reprodujeron antes del arreglo los cuatro fallos reportados al ejecutar las dos suites originales con `TZ=UTC`.
- **Validación:** las cuatro suites focales pasaron (23 tests; ejecución focal sin cobertura porque el umbral de cobertura es global). `npm.cmd run check:quick` pasó sus 10 comprobaciones: Vitest 95/95 con 89,08 % de líneas; pytest 90 pasadas/7 omitidas porque no está configurado PostgreSQL. La corrección previa de permisos PostgreSQL permanece en el árbol. No se modificó Supabase ni se crearon commits.

## Diagnóstico inicial de permisos Auth en migraciones PostgreSQL — 2026-12-08 (superado)

- La hipótesis inicial fue conceder `USAGE` sobre `auth` y `EXECUTE` sobre `auth.uid()` a `pilates_migrator`. La inspección del entorno Supabase administrado confirmó que `postgres` no tiene grant option sobre el esquema, así que esa solución no está disponible y no debe intentarse.
- Esta recomendación quedó reemplazada por `0007_verified_request_identity`, descrita al inicio de este archivo. El helper usa claims verificados por FastAPI y el marcador transaccional, y el migrador permanece sin acceso al esquema Auth.
- Las pruebas y revisiones anteriores de esta hipótesis no validan la solución actual. La validación vigente aparece en la sección superior; no se modificó el proyecto live ni se crearon commits.

## Reanudación coordinada multi-user — 2026-12-07

- Se reanuda el mismo árbol de trabajo `multi-user`; no se restablecieron ni descartaron cambios previos. No se conectará ni modificará el proyecto Supabase activo y no se crearán commits.
- Dependencias desbloqueadas: `frontend/package.json` y `package-lock.json` incluyen `@supabase/supabase-js@2.120.0`, resuelto localmente. El usuario verificó imports Python y `uv sync --locked`; `pyproject.toml`/`uv.lock` contienen `psycopg`, XlsxWriter y `tzdata`.
- Trabajo paralelo activo: autenticación (`frontend/src/auth/**`, pantallas de acceso y E2E de auth); infraestructura PostgreSQL (harness y pruebas nuevas aisladas); revisión independiente de autenticación/autorización/RLS en modo solo lectura. Ningún agente comparte archivos de escritura con otro.
- Reviewer completó la revisión de solo lectura en 3 min 10 s: no encontró un bypass directo de `pilates.server_request`; detectó una migración PostgreSQL bloqueada por `recreate=always`/nombre de constraint y posible eco de contraseñas en 422. El agente principal corrigió la estrategia de la migración y añadió un handler que omite `input`/`ctx`, más una regresión. Falta validación PostgreSQL y suite completa.
- La revisión también encontró acceso directo a la tabla privada de cuentas en correcciones/exportación y un engine incompatible en restauración CLI; son hallazgos de fases 6/7 y quedan registrados para su fase, sin ampliar ahora el alcance.
- La prueba focal de redacción de contraseña pasó, pero `npm.cmd run test:backend -- backend/tests/test_auth.py::test_invalid_account_payload_does_not_echo_initial_password` terminó con código 1 porque la ejecución de un único test quedó por debajo del umbral global de cobertura (31.75 % frente a 80 %). No se relaja el umbral; la suite completa debe validarlo. Autenticación e infraestructura siguen en curso y ejecutarán sus pruebas enfocadas al terminar.
- Autenticación entregada por el subagente (26 min 08 s): `frontend/src/auth/**` usa `@supabase/supabase-js` para login, renovación, sesión y sign-out local; el backend conserva la validación del token y el cambio inicial de contraseña. El stub E2E devuelve usuarios sintéticos coherentes con las cuentas sembradas. Vitest pasó 85/85 con 88.93 % de cobertura de líneas; build/TypeScript pasó y E2E auth 3/3. Prettier pasó; quedó una advertencia no bloqueante de bundle >500 kB.
- Infraestructura entregada por el subagente (21 min 50 s iniciales + 5 min 34 s de ampliación): harness loopback-only, funciones de fixture, integración de roles/RLS y pruebas de readiness. Ruff pasó. Suite offline final: 7 pasaron y 4 se omitieron por necesitar PostgreSQL; la ejecución integrada previa recogió 7 pasadas/7 omitidas. No hay PostgreSQL local ni daemon Docker, así que ninguna omisión cuenta como validación real.
- Integración compartida del agente principal: `main.py` ahora permite los headers CORS `apikey`, `x-client-info` y `x-supabase-api-version` únicamente en el origen E2E ya acotado; la repetición del recorrido sigue pendiente. Se añadió `npm run test:postgres` con guardia fail-fast de URL `pilates_test` en loopback, proceso sin variables de producción ni `SUPABASE_*`, y job CI efímero PostgreSQL 17 sin secretos del proveedor. Prettier y la guardia del runner sin URL pasaron. El job real no puede ejecutarse localmente sin servicio; el major 17 debe alinearse con el Supabase objetivo antes de la validación externa.
- `npm.cmd run check:quick` posterior a las correcciones pasó sus 10 comprobaciones, incluyendo formato, lint, tipos, secretos, hooks, Vitest 85/85 (88.93 % líneas) y pytest 90 pasadas/7 omitidas (83.94 % líneas). `ty` y Ruff pasan. El primer `npm.cmd run check` antes de esa corrección encontró esos errores de tipo y E2E 10/12; los 3 E2E de auth sí pasan. Dos E2E de fases posteriores siguen fallando: ausencia no encuentra la sesión esperada y el locator del grupo del calendario es ambiguo; no se amplió alcance para arreglarlos.
- El runner y workflow están integrados por el agente principal. La ejecución real del job PostgreSQL sigue pendiente por falta de servicio local; por ello los checkpoints de fases 1 y 2 aún no se pueden declarar cerrados. El major CI está fijado en 17; debe confirmarse su paridad con el Supabase objetivo antes de la validación externa. No se conectó ni modificó Supabase y no se creó ningún commit.
- `git diff --check` pasó. La suite E2E escribió `docs/changes/dark-mode/agenda-light.png` y `agenda-dark.png`, que estaban limpios al inicio; intenté restaurarlos y Git denegó crear `.git/index.lock`. Quedan como modificaciones generadas por pruebas, sin perder ni sobrescribir cambios previos del usuario.

## Reanudación de implementación multi-user — 2026-12-07

- Build está en curso: el árbol de trabajo contiene cambios de las siete fases, incluyendo API, autenticación, RLS, portal, administración, exportación y despliegue. Los cambios siguen sin commit.
- La revisión detectó que un JWT Supabase podía llamar por PostgREST a funciones `SECURITY DEFINER` y aprovechar grants de `authenticated` directamente. FastAPI ahora marca cada transacción con `pilates.server_request`; las policies y funciones privilegiadas exigen esa marca, que no forma parte del JWT.
- `pyproject.toml` y `uv.lock` contienen `phonenumbers`, `psycopg[binary]` y `xlsxwriter`; `uv.lock` incluye `tzdata` como dependencia de `psycopg` para Windows. `@supabase/supabase-js` sigue ausente de los manifests y lock de npm. Intenté fijar el SDK en 2.120.0, pero npm recibió `EACCES` de `registry.npmjs.org` incluso tras la aprobación de escalación; la caché npm del proyecto no contiene el paquete y la caché predeterminada no se pudo leer. La interfaz aún usa llamadas REST propias, por lo que queda pendiente integrar el SDK según el plan.
- La migración PostgreSQL efímera, el harness `test:postgres` y su job CI descritos en el plan todavía no están presentes. La comprobación de PostgreSQL, revisión integral, visual y los comandos de validación siguen pendientes; no se ejecutaron pruebas ni checks en esta reanudación.
- En esta reanudación no se conectó a Supabase, no se ejecutaron migraciones, no se desplegó ni se creó ningún commit.

## Plan de implementación multi-user — 2026-12-07

- Se alinearon `docs/changes/multi-user/intent.md`, las fichas afectadas de `docs/specs/`, `docs/spec.md`, `docs/TECH_STACK.md`, `docs/changes/multi-user/plan.md` y este estado con las últimas decisiones aprobadas.
- El plan conserva cuatro secciones, siete fases, límites de propiedad de archivos y trazabilidad para los 20 criterios. Define `pilates_app`/`authenticated`, el contexto transaccional RLS, `MIGRATION_DATABASE_URL`, lock de Alembic/readiness, bypass API de contraseña inicial, ciclo de vida de recuperaciones, correcciones auditadas, exportación/restauración de negocio y comprobaciones de PostgreSQL aisladas.
- Se especifican el Excel y JSON bajo demanda, la custodia manual de cuatro copias JSON semanales, la responsabilidad de privacidad, la separación entre restaurar negocio y recuperar Auth/infraestructura, y el coste/limitación de los backups por tier. No se propone automatización, PITR, upgrade ni almacenamiento externo.
- En el checkpoint de planificación, Build no había comenzado: solo se habían modificado documentos; no se había escrito código de aplicación, instalado dependencias, ejecutado migraciones, conectado ni modificado Supabase, ni creado commits. No se ejecutaron pruebas en esa actualización.
- No quedan decisiones de producto que impidan empezar con datos sintéticos. La aprobación de privacidad y retención sigue siendo un gate antes de usar datos reales; el tier existente de Supabase se verifica antes de operación real, sin asumir upgrades.

## Cierre de decisiones previas a Build — 2026-12-07

- Se cerraron el rol DDL separado y las migraciones Alembic durante el arranque controlado; las descargas Excel/JSON, sus datos y pruebas; la restauración de negocio y el relink seguro de cuentas; las transiciones autorizadas de corrección; la recuperación en la misma fecha tras terminar la clase; y el preflight no destructivo de SQLite.
- La especificación del producto continúa siendo la fuente de verdad. Los specs actualizados describen la autorización backend y RLS, privacidad y retención, UI responsive, estados de descargas, correcciones y límites del backup de negocio.
- La skill `brand` se leyó y se conserva sin cambios; sus reglas de Regimental Blue, accesibilidad y diseño responsive se aplican en el plan.

## Especificación objetivo del cambio multi-user — 2026-12-07

- `docs/spec.md` y las fichas de `docs/specs/` describen ahora el producto objetivo de `docs/changes/multi-user/intent.md`: roles de administradora y alumno, portal de autoservicio, búsqueda, cuentas, agenda, política y derechos de recuperación, calendario, administración y despliegue compartido.
- Se añadieron `usuarios-y-acceso.md` y `administracion.md`; se actualizaron las áreas existentes y se aplicó la identidad Regimental Blue y las pautas de tipografía, accesibilidad y lenguaje de la skill `brand`.
- En la revisión actual se volvió a leer `docs/TECH_STACK.md` y la skill `brand`: el stack incluye la variable aprobada de migración, y la skill ya contempla el portal, los dos roles y las descargas administrativas; no requiere cambios.

## Especificación organizada por área — 2026-12-07

- `docs/spec.md` conserva el resumen del producto y añade un índice a nueve fichas en `docs/specs/`. Los requisitos, reglas, modelo, flujos, interfaz, criterios y decisiones pendientes se reorganizaron sin cambiar su contenido funcional.
- `AGENTS.md` indica leer el resumen primero y después solo las fichas de las áreas afectadas; también pide mantenerlas al día en el mismo cambio. `docs/REVIEW.md` aplica las mismas referencias en la revisión.
- La comprobación de contenido confirmó que los requisitos RF-01 a RF-13, las reglas de negocio, las entidades, los criterios de aceptación y las decisiones pendientes aparecen una vez en las fichas. No se modificó código ni se ejecutaron pruebas automatizadas.

## CI sin pruebas end-to-end — 2026-12-06

- `.github/workflows/ci.yml` ejecuta `npm run check:quick`, que conserva las comprobaciones y las pruebas unitarias de Vitest y pytest, y omite Playwright E2E.
- Se retiró la subida condicional de `playwright-report/`, que solo correspondía al paso E2E. Las pruebas end-to-end siguen disponibles mediante `npm run check` y `npm test` en local.
- No se ejecutaron comprobaciones para este ajuste de configuración.

## Validación final de integración de ui-check — 2026-12-06

- El subagente real `ui-check` navegó a `https://example.com`, inspeccionó el título y el snapshot, y guardó `.playwright-mcp/ui-check-integration-example.png`. Playwright generó también un snapshot automático dentro de `.playwright-mcp/`.
- La captura bajo `.playwright-mcp/` llegó a Playwright. No se intentó una captura fuera de la carpeta: las instrucciones de desarrollador del subagente exigen guardar capturas solo dentro de ella. Tampoco intentó `apply_patch` ni `mcp__node_repl__js`, porque esas instrucciones prohíben probar herramientas no autorizadas. No se afirma que esas tres operaciones se bloquearan en una llamada real.
- Sí hubo una denegación real de `PreToolUse` cuando el subagente intentó usar `collaboration.send_message`, que no está en su allowlist. La inspección permitida llegó al navegador; la prueba no abrió formularios ni modificó datos de la aplicación.
- `scripts/test-codex-hooks.mjs` cubre con entradas sintéticas las denegaciones para rutas externas, `apply_patch`, `mcp__node_repl__js` y otras herramientas; también verifica que las reglas específicas de `ui-check` no se apliquen a `main` ni a `reviewer`. La definición de `reviewer` conserva shell para comandos de lectura. Estas pruebas no sustituyen las llamadas reales que el subagente no pudo hacer.
- `.codex/hooks.json` mantiene el hook `.env`, la guardia global de herramientas, la guardia de rutas Playwright y `Stop`. `npm.cmd run check` confirmó la paridad entre plantilla y hooks activos y pasó las 10 comprobaciones: Vitest 46/46 (87,79 % de líneas), pytest 30/30 (87,19 %) y Playwright E2E 8/8, además de formato, lint, tipos, secretos y hooks.
- Gitleaks no encontró secretos en el árbol ni en los 202 commits escaneados; el análisis del árbol informó que no podía leer `.pytest_cache`, pero terminó correctamente. Hubo advertencias deprecadas de Starlette/Alembic y una advertencia ESM en E2E, sin fallos.
- Esto fue un smoke test de seguridad y conectividad con `example.com`, no una revisión visual de la aplicación Pilates.

## Implementación inicial de la guardia default-deny para ui-check — 2026-12-06

- Se añadió `scripts/codex-hooks/guard-ui-check-tools.mjs`, que deniega herramientas por defecto solo cuando `agent_type` es `ui-check`. Permite los nombres exactos de las herramientas Playwright ya revisadas por `guard-playwright-folder.mjs`; mantiene vacía la allowlist de lectura de archivos porque no hay una herramienta de lectura realmente limitada disponible. La denegación indica que el padre debe aportar la especificación, los estándares y la guía de marca como contexto.
- En la primera ejecución, Windows bloqueó la escritura de `.codex/hooks.json`; la integración final registrada arriba confirma que ahora contiene la guardia global y la de rutas Playwright. La definición actual de `.codex/agents/ui-check.toml` pide que el padre aporte el contexto.
- La ejecución inicial de `npm.cmd run test:hooks` avisó que faltaba el grupo global en `.codex/hooks.json`. Las pruebas invocan el script con entradas JSON sintéticas; la verificación final posterior incluyó la configuración activa.
- `npm.cmd run check` pasó las 10 comprobaciones: Vitest 46/46 (87,79 % de cobertura de líneas), pytest 30/30 (87,19 %) y Playwright E2E 8/8, junto con formato, lint, tipos, pruebas de hooks y Gitleaks. Gitleaks avisó que no pudo leer `.pytest_cache`, pero terminó ambos escaneos sin encontrar secretos.
- El guard no evita cambios de datos de la app realizados desde las herramientas Playwright permitidas, como clics, formularios o evaluación JavaScript. Para recorridos que puedan guardar cambios, la instancia debe usar datos descartables. Herramientas alojadas o rutas especializadas que no atraviesan `PreToolUse` quedan fuera de esta defensa. El matcher global con `onFailure: "block"` puede bloquear una llamada de otro agente ante un fallo interno del handler o JSON inválido, que no permite identificar el agente; las decisiones explícitas de denegación sí se limitan a `ui-check`.

## Pruebas iniciales de integración real de PreToolUse Playwright — 2026-12-06

- En esa prueba anterior, `.codex/hooks.json` ya contenía el matcher de Playwright. Se usó el subagente real `ui-check` y las herramientas MCP con `https://example.com`. La navegación llegó al navegador, pero el MCP generó automáticamente `.playwright-mcp/page-2026-12-06T21-33-40-599Z.yml`; por eso falló el requisito entonces vigente de navegar sin producir archivos.
- La captura `.playwright-mcp/test-allowed.png` llegó a Playwright y se creó (34.978 bytes). Las capturas con `test-blocked.png`, `../test-blocked.png` y sin nombre fueron denegadas por `PreToolUse` antes de llegar al MCP. Se comprobó que no existen `.playwright-mcp/test-blocked.png` ni `test-blocked.png` en la raíz del proyecto.
- Las denegaciones confirman funcionalmente que la guardia recibió `agent_type: "ui-check"`: el script omite estas reglas para cualquier otro valor. El valor no se volcó literalmente en un registro.
- El inventario del subagente no mostró shell, apps, plugins, memoria ni solicitud de permisos, como configura `.codex/agents/ui-check.toml`. Sí conservaba `apply_patch`, `mcp__node_repl__js`, `mcp__codex_tui` y web, así que estas restricciones de capacidades no equivalen a aislamiento completo ni a solo lectura.
- Estas fueron llamadas reales de integración subagente → PreToolUse → Playwright MCP. `scripts/test-codex-hooks.mjs` ejecuta la guardia con payloads sintéticos y es una prueba unitaria; no se usó como evidencia de integración.

## Registro inicial de la guardia de artefactos Playwright para ui-check — 2026-12-06

- `scripts/codex-hooks/guard-playwright-folder.mjs` aplica una comprobación síncrona por `agent_type === "ui-check"`. Permite las herramientas de navegación e inspección revisadas, valida las salidas `filename` conocidas y exige un nombre explícito para capturas. Rechaza rutas absolutas, traversal, directorios hermanos, nombres vacíos o malformados y herramientas desconocidas; otros agentes y el agente principal pasan sin aplicar esta política.
- `scripts/codex-hooks/hooks.template.json` conserva el matcher de `.env` y el `Stop` existente, y añade `^mcp__playwright__.*$` con `onFailure: "block"` y timeout de 5 segundos. La ejecución inválida del script termina con error para que Codex bloquee la llamada según esa política.
- En ese primer intento no se pudo escribir `.codex/hooks.json`: el sandbox denegó `apply_patch`. La configuración quedó actualizada después; este bloque se conserva como registro histórico de aquella instrucción manual:

  ```json
  {
    "matcher": "^mcp__playwright__.*$",
    "hooks": [
      {
        "type": "command",
        "command": "node scripts/codex-hooks/guard-playwright-folder.mjs",
        "commandWindows": "node scripts/codex-hooks/guard-playwright-folder.mjs",
        "timeout": 5,
        "onFailure": "block",
        "statusMessage": "Checking ui-check Playwright output paths"
      }
    ]
  }
  ```

- `npm.cmd run test:hooks` pasó con los casos de ruta Windows, traversal, argumentos malformados, nombres ausentes, herramientas no revisadas, errores del hook y alcance por agente. `npm.cmd run check` pasó las 10 comprobaciones: Vitest 46/46 (87,79 % de cobertura de líneas), pytest 30/30 (87,19 %) y Playwright E2E 8/8, además de formato, lint, tipos, hooks y Gitleaks. Gitleaks no encontró secretos; Windows no permitió leer `.pytest_cache`, que quedó fuera del escaneo.
- Playwright MCP respondió, pero solo había una pestaña `about:blank` y no había aplicación escuchando en 5173/8000; no se hizo una inspección visual integrada. `codex.cmd --version` devolvió 0.169.0, por lo que la integración no pudo validarse en el CLI 0.174.0 objetivo. El matcher y el payload `agent_type` se basan en el código oficial 0.174.0; la guardia tampoco sustituye al sandbox ni controla efectos indirectos de interacciones del navegador.

## Timeout de test de horarios — 2026-12-06

- El test de horarios de `GroupsPage` despacha directamente los eventos que evalúa —selección de días, copia del horario y envío de duraciones independientes— en vez de esperar la secuencia asíncrona de `userEvent`; conserva las mismas comprobaciones de estado y payload.
- `npm.cmd run check:quick` pasó las 10 comprobaciones: Vitest 46/46 (87,79 % de cobertura de líneas), pytest 30/30 (87,19 %) y el resto de comprobaciones rápidas. No ejecuta Playwright E2E.
- Gitleaks no encontró secretos en el árbol ni en el historial; Windows impidió leer `.pytest_cache`, que quedó fuera del escaneo.

## Comprobación inicial de Playwright MCP — 2026-12-06

- `.codex/config.toml` ya declara el servidor MCP `playwright` mediante `npx @playwright/mcp@latest`; la sesión actual respondió a la consulta de pestañas y Codex especifica que los subagentes heredan los MCP de la sesión principal. Las herramientas de navegación, evaluación, cambio de tamaño y clic tienen aprobación configurada.
- En ese momento no se pudo confirmar la conexión desde la CLI del proyecto: `codex mcp list` falló porque el entorno no proporcionaba `CODEX_HOME`. Tampoco se pudo instanciar `ui-check` porque seguía bloqueada la escritura en `.codex/agents/`; la integración real posterior se documenta al inicio de este archivo.

## Ideas for later

- **Grupos puntuales:** añadir una casilla «Puntual» en días y horarios; al activarla, permitir elegir una sola fecha y distinguir visualmente el grupo en el calendario con un tramado sutil u otro indicador adecuado.
- **Duración de grupos recurrentes:** permitir especificar durante cuántas semanas se impartirá un grupo recurrente.
- **Visualización de festivos:** distinguir visualmente en la agenda los días festivos de los días normales con un tramado sutil u otro indicador, sin impedir programar clases en esas fechas.
- **Acción rápida de ausencia:** retirar «Registrar una ausencia» de las acciones rápidas de la agenda diaria porque no funciona, conservando el registro de ausencias en las demás partes de la aplicación.

## Verificación tras Stop hook — 2026-12-05

- Prettier se aplicó a los cuatro archivos del frontend señalados por el hook; después, `npm.cmd run check:quick` pasó las 10 comprobaciones, con Vitest 46/46 (87,79 % de cobertura de líneas) y pytest 30/30 (87,19 %). El modo rápido no ejecuta Playwright E2E.

## Implementación de modo oscuro — 2026-12-05

- `frontend/src/styles.css` centraliza los colores en tokens. `--primary-hover` conserva en modo claro el azul existente (`#295178`, 8,26:1 con texto blanco) y usa ese azul Regimental profundo en modo oscuro; el contraste de los botones primarios es 5,67:1 en reposo y 7,36:1 al pasar el cursor en modo oscuro. El foco usa el acento oscuro con 6,55:1 sobre superficies.
- `frontend/src/App.tsx` aplica el tema antes del repintado, lo guarda en `localStorage` y ofrece un control compartido en las cinco áreas. Las pruebas unitarias cubren el modo claro inicial, la restauración, alternancia, persistencia y disponibilidad del control; E2E comprueba el mínimo de 4,5:1 en botones primarios, controles secundarios, navegación y apariencia en sus estados interactivos, y 3:1 para el indicador de foco. El hover de controles secundarios, navegación y apariencia mantiene 5,72:1. Se guardaron `docs/changes/dark-mode/agenda-light.png` y `docs/changes/dark-mode/agenda-dark.png`.
- Pasaron `npm.cmd run format:check`, `npm.cmd run lint:frontend`, `npm.cmd run typecheck:frontend`, `npm.cmd run build --workspace frontend`, Vitest (46/46, 87,79 % de cobertura de líneas), pytest (30/30, 87,19 % de cobertura) y los escaneos de Gitleaks del árbol y del historial.
- `npm.cmd run check` completó las diez comprobaciones: hook tests pasaron; Vitest 46/46 con 87,79 % de cobertura de líneas, pytest 30/30 con 87,19 % y Playwright 8/8. Gitleaks no encontró secretos en el árbol ni en los 199 commits. El escaneo del árbol avisó que no pudo leer `.pytest_cache`; se confirmó que está excluido de Git por `.gitignore:35` y que Windows deniega listar el directorio y consultar sus ACL. No se cambió la configuración de Gitleaks ni se modificaron permisos. Para estabilizar E2E en Windows, Playwright usa el build de producción y `scripts/run-e2e.mjs` inicia y cierra directamente la API y Vite Preview. Se revisaron las capturas regeneradas y ambas muestran la Agenda cargada en su modo correspondiente.
- Se redujeron los falsos positivos de `PreToolUse` con una única excepción segura para la salida aislada de una cadena literal (`Write-Output`/`echo`). El detector reconoce rutas literales y formas estáticas comunes con clases de caracteres, concatenación de cadenas y escapes octales/hexadecimales; no interpreta cualquier expansión posible del shell. La denegación del sistema de archivos sigue siendo el control efectivo. Las pruebas cubren salida inocua, lecturas/escrituras reales y las evasiones reproducibles; `npm run test:hooks` se integró en `npm run check` y `npm run check:quick`.
- Las revisiones sucesivas hallaron y corrigieron bypasses mediante globs escapados y rutas construidas; la versión actual incluye regresiones aisladas para esos casos. La revisión final frente a `main` no encontró hallazgos importantes. Tras la reversión manual, `.codex/config.toml` coincide exactamente con `main`; la diferencia de ese archivo respecto a `HEAD` elimina la sección no planeada `browser_tabs`. Se conservan las demás reglas de permisos y seguridad.
- Se revisaron visualmente las dos capturas y ambas muestran Agenda con la paleta correspondiente. No se crearon commits.
- La retrospectiva de Deploy añadió a `docs/IMPROVE.md` dos pautas para cambios visuales: comprobar contraste en reposo, hover y foco mediante estilos renderizados, y mantener Playwright sobre el build de producción con ciclo de procesos controlado en Windows.

## Plan de modo oscuro — 2026-12-05

- Se concretó la intención del cambio: las capturas de ambos modos cubrirán Agenda/Inicio (dashboard); se omitió la pantalla pipeline según la aclaración del usuario.
- En esta fase solo se actualizó la intención. No se modificó código ni se ejecutaron pruebas. La especificación se actualizará en Design y el plan técnico se escribirá en Build.

## Design de modo oscuro — 2026-12-05

- `docs/spec.md` describe el producto objetivo con preferencia persistente, modo claro predeterminado, alternancia en todas las áreas, tokens compartidos y contraste WCAG AA en ambos modos. Se propone una paleta oscura inspirada en Regimental Blue.
- No se modificó código ni se ejecutaron pruebas. La apariencia de los tokens y las capturas de Agenda se verificarán durante Test.

## Build: plan de modo oscuro — 2026-12-05

- `docs/changes/dark-mode/plan.md` ordena la tokenización de estilos, el control global, las pruebas unitarias y end-to-end, las capturas de Agenda y la verificación completa.
- El plan está redactado; la implementación y las pruebas aún no se han realizado.

## CI de GitHub Actions — 2026-12-04

- Se añadió `.github/workflows/ci.yml` con un único job `check` para cada push a cualquier rama (`**`). El checkout trae el historial completo y no conserva credenciales del checkout.
- Gitleaks 8.30.1 se descarga con suma SHA-256 verificada y ejecuta primero los escaneos existentes del árbol de trabajo y del historial. Si alguno detecta un secreto, el job termina antes de instalar Node o uv.
- Después se instala Node.js 26 y `uv` mediante `astral-sh/setup-uv@v10.4.2` (versión completa de la acción), configurado para instalar la versión más reciente de uv. `npm ci` y `uv sync --locked` preparan las dependencias; `npm run check` ejecuta la verificación completa.
- Playwright ya usa el canal `chrome` del runner; la configuración genera el informe HTML en CI y el workflow intenta subir `playwright-report/` cuando falla el job. Si el fallo ocurre antes de Playwright, no habrá informe para subir.
- No se añadieron secretos. Prettier validó el YAML del workflow; Playwright cargó la configuración en modo CI y descubrió los siete recorridos sin ejecutarlos; `git diff --check` pasó. `actionlint` no está instalado y no se ejecutó el workflow en un runner de GitHub desde esta sesión.

## Mejora del harness — 2026-12-04

- Se añadió `docs/IMPROVE.md` con los pasos de mejora retrospectiva para Deploy, y `AGENTS.md` indica seguirlo después de corregir las observaciones de revisión y antes del merge.

## Formato del punto de entrada frontend — 2026-12-04

- `npm run check:quick` señaló finales CRLF en `frontend/src/main.tsx`; el contenido coincide con `HEAD` y no tenía cambios funcionales. Se normalizó el archivo con Prettier y `npm.cmd run format:check` pasó para todo el frontend.

## Ahora

- **Aplicación:** MVP local de Belén Pilates implementado según `docs/changes/mvp/plan.md`, con React/Vite/TypeScript, FastAPI, SQLite, Alembic, datos ficticios y cinco áreas de gestión. La agenda predeterminada es **Agenda del día**, con vista semanal.
- **Dominio:** asignaciones, aforo, ausencias, recuperaciones y calendario se gestionan en el backend. Las decisiones pendientes están registradas en `docs/spec.md`.
- **Pruebas al cierre:** el build de producción del frontend terminó correctamente y `npm.cmd test` terminó con código 0: Vitest 18/18, pytest 30/30 y Playwright 7/7. pytest usó `PYTEST_ADDOPTS='--basetemp=.cache/pytest-review-20261129 -p no:cacheprovider'` y `UV_CACHE_DIR=.cache/uv-task`; los servidores E2E se cerraron tras los siete recorridos para completar su cierre en Windows.
- **Deployment:** solo existe el modo local SQLite. No se configuraron Supabase Auth/Postgres ni Render y no se desplegó la aplicación.
- **Rama y árbol de trabajo:** `mvp` está 3 commits por delante de `origin/mvp`; hay cambios modificados y archivos nuevos sin commit. No se hizo commit ni push.

## Organización de documentación — 2026-11-30

- `docs/spec.md` describe el producto actual y contiene el problema, el alcance funcional y las decisiones pendientes.
- La intención y el plan originales del MVP están en `docs/changes/mvp/intent.md` y `docs/changes/mvp/plan.md`.
- `AGENTS.md` establece que se lea primero la especificación y después solo la carpeta del cambio en curso. `docs/REVIEW.md` pide señalar código cuyo comportamiento no esté descrito en la especificación.
- Esta reorganización solo modificó documentación; no se cambió código ni se ejecutaron pruebas.

## Revisión frente a main — 2026-11-25

Hallazgos importantes registrados y corregidos:

- Al retirar a un alumno de un grupo, se conserva su plaza en sesiones futuras con una ausencia aceptada; se añadió una prueba de regresión para ocupación.
- Las sesiones habilitadas manualmente heredan la duración del horario semanal del día correspondiente; se añadió una comprobación al flujo de calendario.
- Las opciones de recuperación excluyen sesiones ya iniciadas y la confirmación vuelve a validar esta condición; se añadió una prueba de búsqueda y reserva.

Verificación del 2026-11-25 con `npm.cmd test`: Vitest pasó (4 archivos, 15 pruebas). pytest y Playwright no pudieron arrancar porque no hay Python 3.12 instalado y la descarga con `uv` falló por bloqueo de red del entorno (TCP 10013). Se corrigió el fallo inicial de caché de `uv` usando una caché local al repositorio; las suites de backend y navegador quedan sin verificar hasta disponer de Python 3.12.

Hallazgo importante corregido: cuando una ausencia no tiene sesiones de recuperación compatibles, la pantalla usaba una fecha completa como respaldo y le concatenaba otra hora, lo que provocaba una fecha inválida. La API ahora devuelve el plazo de siete días junto con cada ausencia y la interfaz lo muestra aunque no haya opciones; se añadió una regresión de interfaz y una aserción backend. Vitest pasó (5 archivos, 16 pruebas). TypeScript pasó (`tsc --noEmit`). pytest y Playwright no pudieron iniciar porque falta Python 3.12; `uv` no pudo descargarlo (TCP 10013). Vite tampoco pudo completar el build: Windows denegó acceso a `../../..` al cargar la configuración, incluso fuera del sandbox.

Hallazgo importante corregido: al navegar a otra fecha, el resumen de agenda y los cambios del día seguían llamándola “Hoy”. El resumen ahora indica “Fecha seleccionada” y cada cambio muestra el día correspondiente; se añadió una prueba de navegación.

Verificación de esta revisión con `npm.cmd test` y caché `uv` local: Vitest pasó (6 archivos, 17 pruebas). pytest y Playwright no pudieron iniciar porque `uv` no puede leer su directorio de Python administrado (error 5); instalar Python 3.12 en una ruta local también quedó bloqueado por red (TCP 10013).

## Hallazgos adicionales de revisión — 2026-11-25

- [x] Los IDs repetidos en las asignaciones ya no se saltan la validación de capacidad ni la comprobación de alumno activo.
- [x] Los horarios semanales y las sesiones manuales admiten cualquier minuto, según la precisión `HH:MM` de la especificación.
- [x] Las sesiones futuras, incluidas las manuales, sincronizan los cambios de asignación y las bajas; cada alta comprueba el aforo concreto de la sesión.
- [x] Al elegir una fecha, el calendario carga seis semanas desde esa fecha y muestra los días no lectivos de ese periodo.

Verificación tras las correcciones: Vitest pasó (7 archivos, 18 pruebas) y Playwright descubre los 7 recorridos con `npm.cmd run test:e2e -- --list`. El resultado recibido antes de corregir los tests mostró 26/27 casos de pytest y 5/7 E2E; el caso backend elegía varias sesiones con `scalar_one()` y los cálculos de fecha de E2E usaban el reloj real de Node en lugar de `TEST_NOW`. Se limitó la consulta a la primera sesión futura y los cálculos E2E ahora usan `TEST_NOW`. No pude repetir pytest ni ejecutar Playwright desde esta sesión porque `uv` no puede leer el intérprete Python administrado fuera del sandbox (error 5). `tsc --noEmit` pasó en la compilación previa; Vite no pudo cargar la configuración por acceso denegado de Windows a `../../..`.

## Cierre de sesión — 2026-11-25

### Cambios realizados durante esta sesión

- Se corrigió la validación de IDs repetidos para que no omita el aforo del grupo ni la comprobación de alumno activo.
- Los horarios de grupo y las sesiones manuales aceptan cualquier minuto, sin limitarse a `:00` o `:30`.
- Los cambios de asignación y las bajas se sincronizan con sesiones futuras manuales y recurrentes. Al añadir a un alumno se valida el aforo concreto de cada sesión.
- El calendario carga seis semanas desde la fecha elegida, también para festivos fuera del periodo inicial.
- Se añadieron pruebas de regresión para esas reglas. Se corrigió el test de capacidad para seleccionar una sola sesión futura, y los cálculos de fecha E2E ahora usan `TEST_NOW`, igual que el seed, el backend y el reloj del navegador.
- También quedaron registrados en esta rama los arreglos de ausencias con fecha límite visible, agenda con fecha correcta, filtrado de sesiones de recuperación ya iniciadas, duración heredada en sesiones manuales y conservación de roster cuando una ausencia aceptada sigue vinculada.

### Hallazgos de review

- **Corregidos:** IDs repetidos que evitaban validaciones; horarios limitados a media hora; roster desactualizado en sesiones manuales futuras; festivos elegidos fuera del rango visible de seis semanas.
- **Pendientes de código:** ninguno identificado en la review.
- **Pendiente de verificación:** volver a ejecutar pytest y Playwright después de corregir sus tests; el entorno de esta sesión no permite leer el Python administrado que está bajo `%AppData%`.

### Errores pendientes y causas probables

- `uv run pytest` y el servidor backend de Playwright no arrancaron en la última repetición local porque `uv` no pudo leer `C:\Users\Javier\AppData\Roaming\uv\python` (error 5). La salida de pruebas compartida por el usuario sí mostró Python 3.12.12 funcionando; parece una diferencia de acceso entre esa terminal y el sandbox de Codex.
- `npm.cmd run build --workspace frontend` pasó `tsc --noEmit`, pero Vite/esbuild no pudo leer `../../..` al cargar `frontend/vite.config.ts` (acceso denegado de Windows). Hay que repetir el build desde la terminal del usuario para separar permisos del entorno de un error del proyecto.
- La última salida completa recibida fue anterior a los arreglos de `scalar_one()` y del reloj E2E. No se debe considerar backend ni E2E validados todavía.

### Siguiente paso concreto

Completado el 2026-11-29: `npm.cmd test` pasó Vitest (18/18), pytest (30/30) y Playwright (7/7); el build de producción pasó después de añadir `--configLoader runner` al script de frontend.

### Deployment

Sin cambios: aplicación local, sin deployment. Supabase Auth/Postgres y Render siguen pendientes para la fase del curso correspondiente; no se desplegó ni publicó nada.

## Requisitos funcionales

La verificación automatizada más reciente terminó correctamente: `npm.cmd test` pasó Vitest (18/18), pytest (30/30) y Playwright (7/7).

| ID    | Requisito                                                                                                                                                          | Implementación                                                                                                                             | Evidencia escrita                                                                                                                                                                                                           |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-01 | Alta, consulta, edición y baja de alumnos; nombre obligatorio y único; teléfono opcional.                                                                          | Implementado                                                                                                                               | Vitest, pytest y E2E de alta sin teléfono, búsqueda, edición y baja.                                                                                                                                                        |
| RF-02 | Unicidad normalizada y referencias estables al editar el nombre.                                                                                                   | Implementado                                                                                                                               | Vitest, pytest y E2E de cambio de nombre y grupos conservados.                                                                                                                                                              |
| RF-03 | Búsqueda por nombre y asignación a grupos.                                                                                                                         | Implementado                                                                                                                               | pytest y E2E de búsqueda y asignaciones.                                                                                                                                                                                    |
| RF-04 | Grupos, niveles, modalidades y varios días semanales con hora y duración independientes, atajos, copia de horarios, resumen por intervalos, aforo y participantes. | Implementado y verificado con `npm.cmd test`. Los grupos migrados sin duración siguen siendo editables y mantienen esa duración pendiente. | Vitest cubre selección rápida, copia, resumen, validaciones, edición, horarios antiguos e intervalos. pytest y E2E cubren horarios por día, edición, sesiones reservadas y rollback cuando los cambios superarían el aforo. |
| RF-05 | Consulta de sesiones, participantes, ausencias, recuperaciones, ocupación y plazas libres.                                                                         | Implementado                                                                                                                               | Vitest y E2E en las vistas diaria y semanal.                                                                                                                                                                                |
| RF-06 | Ocupación calculada en backend sin superar el aforo.                                                                                                               | Implementado                                                                                                                               | pytest de cambios de plazas y reservas concurrentes.                                                                                                                                                                        |
| RF-07 | Ausencia con 24 horas mínimas y liberación de plaza.                                                                                                               | Implementado                                                                                                                               | pytest del límite exacto y rechazo; E2E válido y tardío.                                                                                                                                                                    |
| RF-08 | Recuperación anticipada compatible con plaza disponible.                                                                                                           | Implementado                                                                                                                               | pytest y E2E desde ausencia futura.                                                                                                                                                                                         |
| RF-09 | Plazo de siete días naturales, incluido el séptimo.                                                                                                                | Implementado                                                                                                                               | pytest de los límites y E2E de la fecha inclusiva.                                                                                                                                                                          |
| RF-10 | Resumen antes de confirmar; sin cancelación desde la interfaz.                                                                                                     | Implementado                                                                                                                               | E2E de confirmación y ausencia de acción de cancelación.                                                                                                                                                                    |
| RF-11 | Días no lectivos y sesiones habilitadas manualmente.                                                                                                               | Implementado                                                                                                                               | pytest y E2E sin regla automática de recurrencias.                                                                                                                                                                          |
| RF-12 | Seed y vaciado locales con confirmación.                                                                                                                           | Implementado                                                                                                                               | pytest del requisito de confirmación; comandos locales pendientes de smoke test.                                                                                                                                            |

## Ejecución local

Una vez instaladas las dependencias:

1. `npm install`
2. `uv sync --python 3.12`
3. `npm run seed` y confirmar escribiendo `yes`.
4. `npm run dev`
5. `npm test` para Vitest, pytest y Playwright Test con Google Chrome.
6. `npm run build` en `frontend/` para comprobar tipos y generar la interfaz compilada.
7. `npm run empty` y confirmar escribiendo `yes` para vaciar la base local.

La base de desarrollo predeterminada está en `data/pilates.db`. Las pruebas y Playwright usan bases SQLite aisladas. El backend local solo acepta `PILATES_DATABASE_URL` con SQLite; no lee `DATABASE_URL` ni se conecta a Supabase.

## Revisión frente a main — 2026-11-29

Hallazgos importantes corregidos:

- La validación del aforo durante la edición de un grupo calcula la ocupación con los alumnos elegidos y las reservas existentes; ahora permite reducir aforo y retirar alumnos en la misma operación cuando la ocupación final cabe.
- Cada sesión guarda el nivel y la modalidad con que se creó. La migración `0004_session_tags` rellena esos datos en sesiones existentes; las consultas de sesiones y recuperaciones usan los valores guardados para mantener estable la compatibilidad histórica.
- Se añadieron pruebas de regresión para la edición de aforo, la elegibilidad de recuperaciones tras editar un grupo y el relleno de datos de la migración.
- La regresión de `0004_session_tags` ahora migra sesiones con alumnos, una ausencia aceptada y una recuperación confirmada. Comprueba los tags, los IDs y las relaciones conservadas, además de que `PRAGMA foreign_key_check` no devuelva errores. La prueba pasó sin detectar defectos en la migración.
- Vite usa el cargador `runner` en `frontend/package.json`; con él el servidor local y el de Playwright arrancan sin el error de acceso de esbuild a `../../..`.

Verificación: `npm.cmd test` terminó con código 0. Vitest pasó 18/18 pruebas, pytest 30/30 y Playwright 7/7. pytest usó `.cache/pytest-review-20261129` y la caché de `uv` local en `.cache/uv-task`; después de los siete recorridos se cerraron los servidores de prueba en los puertos 8001 y 5174 para completar su cierre en Windows.

## Build de producción del frontend — 2026-11-29

- El comando inicial `npm.cmd run build --workspace frontend` falló al cargar `frontend/vite.config.ts`: el cargador predeterminado de esbuild no pudo leer `../../..` en Windows.
- Se añadió `--configLoader runner` al comando `build` de `frontend/package.json`, sin cambiar dependencias ni otros scripts.
- La compilación posterior pasó `tsc --noEmit` y generó `frontend/dist` con Vite 7.3.8 bajo Node 26.13.1.
- La opción se pasa como argumento CLI de Vite desde un script npm, sin sintaxis específica de un sistema operativo. El rango de Node declarado por Vite 7.3.8 (`^20.19.0 || >=22.12.0`) incluye Node 24, que es el runtime predeterminado actual de Render. El despliegue real en Render aún no se configura ni prueba; corresponde a una fase posterior del curso.
- Después del build, `npm.cmd test` pasó las 55 pruebas: Vitest 18/18, pytest 30/30 y Playwright 7/7. Se usaron la caché local `.cache/uv-task` y `PYTEST_ADDOPTS='--basetemp=.cache/pytest-review-20261129 -p no:cacheprovider'`; los servidores E2E se cerraron después de completar los recorridos para finalizar el proceso en Windows.

## Fases posteriores del curso

- Semana 1, día 4: harness, estándares, hooks, CI y ejercicio separado de modo oscuro.
- Semana 1, día 5: revisión con agentes, Supabase Auth/Postgres, RLS y Render.
- Semana 2: worktrees, integración de equipo, fábrica de agentes y capstone con OpenRouter.

## Referencia a estándares — 2026-11-30

- `AGENTS.md` enlaza `docs/STANDARDS.md` como referencia para los estándares de ingeniería.
- `docs/REVIEW.md` incluye una comprobación explícita de los cambios frente a esos estándares.
- `docs/STANDARDS.md` no se modificó.

## Comprobaciones del harness — 2026-12-01

- Se configuraron `npm run check`, `npm run check:quick` y `npm run format`; el runner acumula los fallos y la variante rápida conserva Vitest y pytest, omitiendo Playwright.
- Vitest y pytest exigen al menos 80 % de cobertura de líneas. ESLint aplica las configuraciones recomendadas de TypeScript, React Hooks y accesibilidad, con complejidad máxima 15; Ruff activa C901 con el mismo límite.
- Gitleaks está configurado para revisar el árbol de trabajo y todas las ramas del historial, con excepción de la ruta local `.env`.
- `npm.cmd run check` ejecutó las nueve comprobaciones: TypeScript pasó y ocho fallaron porque faltan las herramientas nuevas o sus dependencias de Python no se pudieron resolver. La ejecución de pruebas registró la misma causa para pytest y Playwright; Vitest indicó que falta `@vitest/coverage-v8`.
- `npm.cmd run check:quick` omitió Playwright y confirmó que ejecuta solo Vitest y pytest como suites de prueba; las ocho comprobaciones no pasaron por los mismos bloqueos de dependencias.
- La descarga desde `registry.npmjs.org` y `pypi.org` devolvió errores de socket EACCES/10013 incluso tras solicitar permisos elevados. `winget` tampoco está disponible. Por ello, `package-lock.json` y `uv.lock` aún no se regeneraron, no se midió cobertura ni se validaron lint, complejidad, ty o gitleaks; el cambio queda pendiente de disponer de esas herramientas.

## Seguimiento de comprobaciones del harness — 2026-12-01

- Se aplicó `npm.cmd run format` a frontend y backend. El comando usa la caché local `UV_CACHE_DIR=.cache/uv-task`, porque `%LOCALAPPDATA%\uv\cache` no es accesible en este entorno. No se modificaron los estándares ni la configuración de las reglas de calidad.
- Ruff, `ty`, ESLint, TypeScript y Prettier pasan. Se revisaron las autofixes de Ruff; no se aplicaron sus correcciones inseguras y se conservó el `INSERT` de la semilla que Ruff marcaba como asignación sin uso. Las dependencias de FastAPI usan `Annotated`; los datos estructurados usan `TypedDict` y validación explícita.
- Vitest pasa 43/43 con 88,05 % de cobertura de líneas (435/494); pytest pasa 30/30 con 87,19 %. Se añadieron pruebas de comportamiento para búsqueda y gestión de alumnos, navegación, cliente API, ausencias, recuperaciones, calendario y estados de sesión. No se excluyó código de producción.
- `npm.cmd run check:quick` se ejecutó con `PYTEST_ADDOPTS='--basetemp=.cache/pytest-check-final-20261201b -p no:cacheprovider'`, ya que pytest no puede listar `%LOCALAPPDATA%\Temp\pytest-of-Javier` ni escribir `.pytest_cache` en esta ejecución. Vitest, pytest y las otras comprobaciones pasaron; el runner termina con código 1 por los dos pasos de Gitleaks.
- Gitleaks no pudo ejecutarse: Windows devuelve `Acceso denegado` para `gitleaks.exe`, incluso en el intento elevado. La última salida comunicada por el usuario registró dos hallazgos potenciales en el árbol de trabajo y ninguno en el historial; en esta sesión no fue posible obtener RuleID, ruta y línea para distinguir credenciales reales de falsos positivos. No se determinó si hace falta rotar credenciales. `.gitleaks.toml` y sus reglas permanecen sin cambios. La caché `.cache` del repo es accesible; la caché global de `uv` no lo es y no se añadieron excepciones para ella.
- `npm.cmd run check` ejecutó las comprobaciones unitarias (40/40 Vitest y 30/30 pytest) antes de la prueba final de estados de sesión, que quedó verificada por `check:quick` (43/43). Playwright no pudo iniciar su servidor Vite: esbuild devolvió `Cannot read directory "../../..": Acceso denegado` y no resolvió los módulos CJS de React. El problema se reprodujo al repetir el comando con acceso elevado; no llegaron a ejecutarse los recorridos E2E. La ejecución se interrumpió después de superar 120 segundos sin progreso y no se considera aprobada.
- Pendiente de verificación local: ejecutar `npm.cmd run secrets:check:dir`, `npm.cmd run secrets:check:git` y `npm.cmd run check` desde PowerShell fuera de este entorno. Gitleaks está configurado con `--redact=100`; para revisar sus hallazgos deben compartirse solo RuleID, ruta y línea, nunca los valores.

## Exclusiones acotadas para Gitleaks — 2026-12-01

- Se verificaron los dos hallazgos `generic-api-key` comunicados por el usuario. Ambos archivos pertenecen a SQLAlchemy 2.1.9 instalado en `.venv`; sus hashes coinciden con `RECORD` de esa distribución. La línea 321 de `mapped_collection.py` es una sentencia `return` dentro de `keyfunc_mapping`; la línea 247 de `unitofwork.py` es la definición de `get_attribute_history`. No contienen una credencial. Se clasifican como falsos positivos y no requieren rotación.
- `.gitignore` ya excluía `.venv/`, `node_modules/` y `.cache/`; no necesitó cambios. No se añadieron exclusiones para `.env.*`, `.env.example`, código de aplicación ni otros archivos.
- `.gitleaks.toml` conserva las reglas predeterminadas y su única excepción exacta `.env`. Se añadió `.gitleaks.dir.toml`, que extiende esa configuración y agrega filtros por componente de ruta para `.venv`, `node_modules` y `.cache`, únicamente para el escaneo del árbol de trabajo. `secrets:check:dir` usa esta configuración; `secrets:check:git` sigue usando `.gitleaks.toml` y `--log-opts=--all`.
- Se validó la sintaxis TOML, que las expresiones coincidan con los tres directorios generados y que no coincidan con `backend/app`, otros directorios de código ni `.env`, `.env.local` o `.env.example`. `git log --all --name-only` no contiene rutas bajo esos directorios; las exclusiones no se aplican al historial.
- `npm.cmd run check:quick` (con `PYTEST_ADDOPTS` apuntando a `.cache`) ejecutó las nueve comprobaciones: siete pasaron y dos fallaron porque Windows devuelve `Acceso denegado` para `gitleaks.exe`, incluso en el intento elevado. Vitest pasó 43/43 con 88,05 % de cobertura de líneas y pytest 30/30 con 87,19 %; Prettier, ESLint, Ruff, TypeScript y `ty` pasaron.
- La configuración del escaneo histórico permanece sin exclusiones nuevas, pero su ejecución no pudo verificarse en esta sesión porque Gitleaks no se pudo iniciar. Por el mismo bloqueo, tampoco se pudo confirmar en ejecución que el escaneo de directorio omita los errores de permisos de `.cache`. Ejecutar `npm.cmd run check:quick` en una terminal local donde `gitleaks.exe` pueda iniciarse para completar ambas verificaciones.

## Verificación local completa del harness — 2026-12-01

- La validación completa reportada desde PowerShell local pasó las nueve comprobaciones de `npm.cmd run check`, incluidas ambas revisiones de Gitleaks y las pruebas end-to-end de Playwright. Esto resuelve el bloqueo de inicio de `gitleaks.exe` descrito en la ejecución de este entorno.
- Vitest pasó 43/43 pruebas con 88,05 % de cobertura de líneas; pytest pasó 30/30 con 87,19 %; Playwright pasó 7/7 pruebas end-to-end.
- Gitleaks pasó tanto en el árbol de trabajo, con las exclusiones acotadas de directorios generados, como en el historial Git completo. No quedan verificaciones pendientes del harness según esos resultados.

## Hooks del harness — 2026-12-02

- Se añadió `lefthook.yml` con formato de archivos preparados (Prettier y Ruff), seguido en serie por lint, tipos y los dos escaneos de Gitleaks. No incluye pruebas.
- Se prepararon los manejadores de Codex y la configuración JSON en `scripts/codex-hooks/`. `npm run test:hooks` pasó: bloquea archivos `.env` en solicitudes de parche y comandos de shell, permite archivos normales y `.env.example`, reenvía el fallo de `check:quick` y omite la segunda ejecución cuando `stop_hook_active` ya es verdadero.
- Prettier `--check` pasó para los archivos nuevos, `AGENTS.md` y los documentos de intención/plan; `node --check` pasó en los scripts. ESLint, Ruff, TypeScript, ty y `ruff format --check` pasaron usando `.cache/uv-task` para la caché de uv. `git diff --check` no encontró errores de diff.
- El hook pre-commit aún no está instalado ni se pudo validar con Lefthook: `npm.cmd install --save-dev lefthook@2.1.16` falló al acceder a `registry.npmjs.org` con `EACCES`, incluso tras el intento elevado. No se declaró a Lefthook en `package.json` ni `package-lock.json`, pues no se pudo instalar. La configuración requiere Lefthook 2.1.16 o posterior y queda pendiente su validación con el ejecutable.
- Codex admite `Stop` y `PreToolUse`, pero la ACL de Windows en `.codex` denegó crear `.codex/hooks.json`; el intento elevado no llegó a iniciar el proceso. Por eso la configuración está como plantilla y esos hooks todavía no se activan en Codex. Una vez habilitada la escritura, debe copiarse la plantilla a `.codex/hooks.json` y revisarse/confiarse desde `/hooks`.
- Se ejecutó el manejador `Stop` directamente contra el `check:quick` real. Devolvió la decisión JSON de continuación prevista con el detalle del fallo: 3/9 comprobaciones fallaron por acceso denegado a Gitleaks y al caché de pytest en este sandbox. Este resultado no sustituye la verificación local completa de 9/9 comunicada anteriormente.

## Integración real de hooks — 2026-12-02

- Esta comprobación actualiza el estado de instalación de la sesión inicial: después de ella quedaron instalados Lefthook y los dos eventos de Codex.
- **Git pre-commit / Lefthook:** `lefthook@2.1.16` y `.git/hooks/pre-commit` están instalados. `git hook run pre-commit` terminó con código 0, pero Lefthook omitió sus seis tareas al no haber archivos preparados. Intenté preparar un archivo de prueba temporal en `.cache`; el sandbox denegó la creación de `.git/index.lock`. Retiré el archivo y comprobé que no quedó ni archivo de prueba ni lock. La ejecución de las tareas del hook queda pendiente de repetirse en PowerShell local.
- **Codex `PreToolUse`:** integración confirmada. El hook bloqueó `Write-Output '.env'`, una orden inocua que solo imprimía el nombre protegido. No se abrió ni modificó ningún archivo `.env`.
- **Codex `Stop`:** el manejador configurado se ejecutó con `stop_hook_active: false` y lanzó el `npm run check:quick` real. Devolvió `decision: block`: fallaron 3/9 comprobaciones. Gitleaks devolvió `Acceso denegado` tanto para el árbol de trabajo como para el historial; pytest no pudo crear/listar su caché dentro del sandbox y reportó 30 errores, con cobertura parcial de 29,5 %. No se considera aprobada esta ejecución del hook.
- Para disparar localmente el pre-commit con archivos preparados, desde PowerShell en la raíz:

  ```powershell
  $ErrorActionPreference = 'Stop'
  $probe = '.cache/lefthook-integration-probe-20261202.txt'
  if (Test-Path -LiteralPath $probe) { throw 'El archivo de prueba ya existe.' }
  $hookExit = 1
  try {
    Set-Content -LiteralPath $probe -Value 'Temporary Lefthook integration probe.' -NoNewline
    git add -f -- $probe
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo preparar el archivo temporal.' }
    git hook run pre-commit
    $hookExit = $LASTEXITCODE
  } finally {
    git restore --staged -- $probe
    if (Test-Path -LiteralPath $probe) { Remove-Item -LiteralPath $probe -Force }
  }
  if ($hookExit -ne 0) { exit $hookExit }
  ```

- Para repetir la comprobación rápida fuera del sandbox, ejecutar `npm.cmd run check:quick` desde PowerShell en la raíz. Si pytest no puede usar su caché predeterminada, configurar primero `$env:PYTEST_ADDOPTS = '--basetemp=.cache/pytest-hooks-20261202 -p no:cacheprovider'`. No se deben omitir comprobaciones ni cambiar sus reglas para resolver errores de permisos.

## Validación local y alcance del formateador — 2026-12-02

- Según la salida local compartida, `npm.cmd exec -- lefthook run pre-commit --all-files` terminó correctamente en 23,23 s: pasaron las seis tareas, incluidos Gitleaks para el árbol de trabajo y para el historial de 191 commits. El pre-commit no ejecutó pruebas.
- La comprobación local separada `npm.cmd run check:quick` pasó 9/9; Vitest pasó 43/43 y pytest 30/30.
- `--all-files` también formateó y preparó archivos que estaban limpios antes de la prueba: `.agents/skills/{brand,frontend-design}/SKILL.md`, materiales bajo `course/`, `docs/STANDARDS.md`, `docs/TECH_STACK.md`, `docs/spec.md`, `docs/mockups/*.html` y `e2e/pilates.spec.ts`. Eran cambios de formato, sin cambios de contenido pretendidos. La restauración selectiva volvió a quedar bloqueada el 2026-12-04 porque Windows denegó crear `.git/index.lock`, incluso con el permiso elevado; ejecutar el bloque de restauración desde PowerShell local con acceso de escritura al índice. `docs/STATUS.md` y los documentos de `docs/changes/harness/` ya tenían trabajo previo y se conservan; deben volver al estado sin preparar que tenían antes de la prueba.
- Se ajustó `lefthook.yml`: `glob_matcher` está en la raíz de la configuración y el job de formato excluye `course/**`, `.agents/skills/**`, `docs/mockups/**`, `docs/spec.md` y `e2e/**`. `npm.cmd exec -- lefthook validate` se repetirá tras ampliar estas exclusiones. Lint, tipos y ambos escaneos Gitleaks no cambiaron; las exclusiones solo afectan el formateo.
- **Limitación de Codex `Stop`:** el manejador ejecutado en el sandbox todavía recibe errores de permisos al lanzar Gitleaks y pytest no puede usar la caché; esa ejecución devolvió `block` con 3/9 comprobaciones fallidas. El resultado local exitoso de `check:quick` no elimina esa limitación del sandbox.

  ```powershell
  $ErrorActionPreference = 'Stop'
  $formatOnly = @(
    '.agents/skills/brand/SKILL.md'
    '.agents/skills/frontend-design/SKILL.md'
    'course/cheap_llm_instructions/week1day3.md'
    'course/cheap_llm_instructions/week1day4.md'
    'course/cheap_llm_instructions/week1day5.md'
    'course/cheap_llm_instructions/week2day5.md'
    'course/coding_agents/antigravity.md'
    'course/coding_agents/claude_code.md'
    'course/coding_agents/codex.md'
    'course/coding_agents/cursor.md'
    'course/coding_agents/github_copilot.md'
    'course/coding_agents/opencode.md'
    'course/coding_agents/pi.md'
    'course/for_agents/AGENT_COURSE_GUIDE.md'
    'course/instructions/week1day4.md'
    'course/instructions/week1day5.md'
    'course/instructions/week2day2.md'
    'course/instructions/week2day3.md'
    'course/instructions/week2day4.md'
    'course/instructions/week2day5.md'
    'docs/STANDARDS.md'
    'docs/TECH_STACK.md'
    'docs/spec.md'
    'docs/mockups/agenda-dia.html'
    'docs/mockups/alumnos.html'
    'docs/mockups/ausencias-recuperaciones.html'
    'docs/mockups/calendario.html'
    'docs/mockups/grupos.html'
    'docs/mockups/index.html'
    'docs/mockups/plazas.html'
    'docs/mockups/semana.html'
    'e2e/pilates.spec.ts'
  )
  git restore --source=HEAD --staged --worktree -- $formatOnly
  if ($LASTEXITCODE -ne 0) { throw 'No se pudieron restaurar los archivos de formato.' }
  git restore --staged -- docs/STATUS.md docs/changes/harness/intent.md docs/changes/harness/plan.md
  if ($LASTEXITCODE -ne 0) { throw 'No se pudo devolver el trabajo previo al estado sin preparar.' }
  ```

## Selección portátil de Gitleaks — 2026-12-04

- `scripts/run-gitleaks.mjs` prefiere `.cache/tools/gitleaks.exe` en Windows y `.cache/tools/gitleaks` en macOS/Linux cuando el ejecutable local está disponible. Si falta, usa `gitleaks.exe` o `gitleaks` desde `PATH`, según la plataforma.
- Los scripts `secrets:check:dir` y `secrets:check:git` conservan sus argumentos, configuraciones y códigos de salida: el árbol mantiene las exclusiones existentes de `.gitleaks.dir.toml`; el historial sigue usando `.gitleaks.toml` y `--log-opts=--all`. La regla ya existente `.cache/` de `.gitignore` excluye el binario local de Git.
- Verificación en la sandbox con Gitleaks 8.30.1: `npm.cmd run secrets:check:dir` terminó con código 0 y no encontró secretos, aunque informó `permission denied` al recorrer `.pytest_cache`; no se añadió una exclusión nueva. `npm.cmd run secrets:check:git` terminó con código 0, revisó 191 commits y no encontró secretos.

## Rutas portátiles de pytest en la sandbox — 2026-12-04

- `pyproject.toml` configura `--basetemp=.cache/pytest-tmp` para los temporales y `cache_dir = ".cache/pytest-cache"` para la caché. Las rutas son relativas a la raíz del repositorio al ejecutar el comando de proyecto y quedan bajo `.cache/`, ya ignorado por Git.
- `npm.cmd run test:backend` pasó dentro de la sandbox: 30/30 pruebas, 87,19 % de cobertura frente al mínimo de 80 % y código de salida 0. No hubo errores de permisos. Persisten 36 advertencias deprecadas de Starlette/httpx y Alembic, sin afectar el resultado.
- Tras el error de permisos comunicado por el hook al escribir en `.cache/pytest-cache/v/cache`, repetí `npm.cmd run test:backend` y `npm.cmd run check:quick` con la misma configuración. Pasaron 30/30 pruebas backend y las 9/9 comprobaciones, sin errores de permisos de pytest. No se modificaron ACL ni se ampliaron permisos; el error no se reprodujo.

## Aislamiento de ejecuciones pytest — 2026-12-04

- `npm run test:backend` usa `scripts/run-pytest.mjs`. Cada ejecución crea atómicamente un directorio distinto `.cache/pytest-run-*`, pasa un subdirectorio a `--basetemp` y guarda el archivo de cobertura en esa misma carpeta mediante `COVERAGE_FILE`. El runner limpia únicamente su carpeta generada al terminar; si el proceso se interrumpe o la limpieza no está permitida, puede quedar una carpeta ignorada que nunca se reutiliza.
- `pyproject.toml` desactiva el proveedor con `-p no:cacheprovider`. Se conserva `--cov-fail-under=80`, todas las pruebas y los informes existentes. Los datos de cobertura quedan aislados entre ejecuciones concurrentes.
- Tres ejecuciones consecutivas de `npm.cmd run check:quick` pasaron 9/9. Cada una pasó Vitest 43/43 y pytest 30/30 con 87,19 % de cobertura. Las tres usaron directorios temporales únicos; no hubo errores de permisos de pytest. La huella del `.coverage` preexistente no cambió y no quedaron directorios `pytest-run-*` tras las ejecuciones.
- Se invocó el handler configurado de `Stop` con `stop_hook_active: false`; el flujo real de Windows (`cmd.exe` → `npm.cmd run check:quick`) terminó con código 0.
- Limitación restante: el escaneo de Gitleaks del árbol aún avisa que no puede leer un `.pytest_cache` antiguo, pero termina con código 0 y no encuentra secretos. No se modificaron sus reglas ni exclusiones. Las carpetas fijas de pytest de ejecuciones anteriores permanecen intactas y ya no se usan.

## Regresión de timeout en prueba de navegación — 2026-12-10

- La comprobación rápida comunicada inicialmente falló porque la prueba de persistencia del tema oscuro agotó el timeout de 5 segundos al recorrer siete áreas. Se reutilizan las referencias de los controles accesibles y se asigna a ese caso un timeout local de 10 segundos; las aserciones de navegación y tema se conservan.
- `npm.cmd run check:quick` terminó con código 0: pasaron las 10 comprobaciones, Vitest 119/119 con 87,23 % de cobertura de líneas, pytest 126/126 con 84,36 % y ambos escaneos Gitleaks sin secretos. Se omitieron 14 pruebas PostgreSQL porque no se configuró `PILATES_TEST_POSTGRES_URL`; esta comprobación rápida no incluye E2E.
- No se reprodujo el timeout en la repetición. No se modificaron permisos ni datos externos.
