# Estado del proyecto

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

| ID | Requisito | Implementación | Evidencia escrita |
|---|---|---|---|
| RF-01 | Alta, consulta, edición y baja de alumnos; nombre obligatorio y único; teléfono opcional. | Implementado | Vitest, pytest y E2E de alta sin teléfono, búsqueda, edición y baja. |
| RF-02 | Unicidad normalizada y referencias estables al editar el nombre. | Implementado | Vitest, pytest y E2E de cambio de nombre y grupos conservados. |
| RF-03 | Búsqueda por nombre y asignación a grupos. | Implementado | pytest y E2E de búsqueda y asignaciones. |
| RF-04 | Grupos, niveles, modalidades y varios días semanales con hora y duración independientes, atajos, copia de horarios, resumen por intervalos, aforo y participantes. | Implementado y verificado con `npm.cmd test`. Los grupos migrados sin duración siguen siendo editables y mantienen esa duración pendiente. | Vitest cubre selección rápida, copia, resumen, validaciones, edición, horarios antiguos e intervalos. pytest y E2E cubren horarios por día, edición, sesiones reservadas y rollback cuando los cambios superarían el aforo. |
| RF-05 | Consulta de sesiones, participantes, ausencias, recuperaciones, ocupación y plazas libres. | Implementado | Vitest y E2E en las vistas diaria y semanal. |
| RF-06 | Ocupación calculada en backend sin superar el aforo. | Implementado | pytest de cambios de plazas y reservas concurrentes. |
| RF-07 | Ausencia con 24 horas mínimas y liberación de plaza. | Implementado | pytest del límite exacto y rechazo; E2E válido y tardío. |
| RF-08 | Recuperación anticipada compatible con plaza disponible. | Implementado | pytest y E2E desde ausencia futura. |
| RF-09 | Plazo de siete días naturales, incluido el séptimo. | Implementado | pytest de los límites y E2E de la fecha inclusiva. |
| RF-10 | Resumen antes de confirmar; sin cancelación desde la interfaz. | Implementado | E2E de confirmación y ausencia de acción de cancelación. |
| RF-11 | Días no lectivos y sesiones habilitadas manualmente. | Implementado | pytest y E2E sin regla automática de recurrencias. |
| RF-12 | Seed y vaciado locales con confirmación. | Implementado | pytest del requisito de confirmación; comandos locales pendientes de smoke test. |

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
