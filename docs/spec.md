# Especificación del producto — Belén Pilates

**Estado:** MVP local implementado. Esta rama especifica el producto objetivo tras incorporar modo oscuro. La verificación más reciente del proyecto está registrada en `docs/STATUS.md`.

## Problema

La escuela de pilates, con aproximadamente 50–150 alumnos (estimación pendiente de validar), gestiona las ausencias y las recuperaciones por teléfono o presencialmente. La administradora necesita consultar las plazas disponibles y registrar cambios con rapidez para evitar duplicidades y sobreocupación.

Los alumnos comunican sus solicitudes por los canales habituales. La administradora es la única usuaria funcional de la aplicación; los alumnos no acceden a ella.

## Producto actual

Belén Pilates es una aplicación de gestión para que la administradora mantenga alumnos, grupos, horarios, sesiones y días no lectivos; consulte la ocupación; registre ausencias; y reserve recuperaciones compatibles. El MVP funciona localmente y ofrece cinco áreas: Agenda, Alumnos, Grupos y horarios, Ausencias y recuperaciones, y Calendario del centro.

La aplicación de desarrollo utiliza React, TypeScript y Vite en el frontend, una API JSON con FastAPI, SQLite local con SQLAlchemy Core y migraciones Alembic. Incluye datos ficticios y pruebas con Vitest, pytest y Playwright. La agenda diaria es la vista inicial y también existe una vista semanal.

La interfaz ofrece modo claro y modo oscuro para la administradora. Si no hay una preferencia guardada, se inicia en modo claro. La selección se conserva al recargar la aplicación y no sigue automáticamente la preferencia del sistema operativo.

La aplicación está pensada para una administradora. El desarrollo local conserva el flujo simulado previsto por el curso. Supabase Auth/Postgres, RLS y Render corresponden a una fase posterior; cuando se incorpore autenticación, habrá una cuenta de administradora, sin registro público ni cuentas de alumnos. OpenRouter pertenece al capstone y no forma parte del MVP.

## 1. Usuarios y alcance

- **Administradora:** única usuaria funcional del centro. Mantiene los registros y resuelve las solicitudes que recibe de los alumnos.
- **Alumnos:** personas registradas para que la administradora gestione sus grupos, ausencias y recuperaciones. No tienen cuenta ni acceso de autoservicio.

El producto incluye:

- Alta, consulta, edición, búsqueda y baja de alumnos.
- Gestión de grupos, niveles, modalidades, horarios semanales, aforos y asignaciones.
- Consulta de sesiones por fecha o semana, con participantes, ausencias, recuperaciones, ocupación y plazas libres.
- Registro de ausencias, validación del preaviso y liberación de plazas.
- Búsqueda y reserva anticipada de recuperaciones compatibles.
- Gestión de días no lectivos y habilitación manual de sesiones en ellos.
- Datos ficticios para desarrollo y demostración.
- Interfaz en español, mobile-first y con identidad Regimental Blue.
- Alternancia entre modo claro y oscuro en todas las páginas y áreas de la aplicación, con la preferencia visual recordada al recargar.

No se recopilan correos electrónicos, domicilios, fechas de nacimiento ni información médica. Nombre y teléfono son datos personales; antes de utilizar datos reales deben revisarse las medidas de protección y conservación aplicables.

Quedan fuera del MVP: acceso de alumnos, registro público, varias cuentas funcionales del centro, exportación JSON semanal, correo, copias en Drive, PWA, instalación, operación sin conexión, sincronización automática con el modo del dispositivo y asistente de IA. La exportación JSON puede reevaluarse después del MVP. El diseño adaptable a móvil no requiere instalación ni funcionamiento sin conexión.

## 2. Requisitos funcionales

| ID | Requisito |
|---|---|
| RF-01 | La administradora puede crear, consultar, editar y dar de baja un alumno. Cada alumno tiene un identificador estable, un nombre obligatorio y único, y un teléfono de contacto opcional. |
| RF-02 | La unicidad del nombre se comprueba sin distinguir mayúsculas y minúsculas y normalizando espacios. Editar el nombre no cambia el identificador ni rompe referencias desde grupos, ausencias o recuperaciones. |
| RF-03 | La administradora puede buscar alumnos por nombre y asignarlos o retirarlos de grupos. El teléfono no es identificador del alumno. |
| RF-04 | La administradora puede crear y modificar grupos con nombre, nivel, modalidad, aforo y alumnos asignados. Cada grupo puede tener uno o más días de clase por semana, cada uno con hora de inicio y duración independientes. |
| RF-05 | La agenda permite consultar sesiones por fecha y grupo, con hora, nivel, modalidad, lista de alumnos, ausencias, recuperaciones, ocupación y plazas libres. |
| RF-06 | La ocupación se calcula a partir de las asignaciones, descontando las ausencias aceptadas y sumando las recuperaciones confirmadas. Nunca puede superar el aforo. |
| RF-07 | La administradora puede registrar una ausencia para un alumno asignado a una sesión. Se acepta solo si se registra al menos 24 horas antes del inicio. Al aceptarla, se libera la plaza. Si no cumple el plazo, se rechaza con un mensaje claro. |
| RF-08 | Una ausencia comunicada antes de la sesión original puede tener una recuperación reservada por adelantado. La sesión alternativa debe tener plaza y coincidir en nivel y modalidad con la sesión original. |
| RF-09 | La sesión de recuperación debe celebrarse dentro de los siete días naturales posteriores a la fecha de la sesión original; el séptimo día está incluido. |
| RF-10 | Antes de confirmar una recuperación, la aplicación muestra un resumen. Una recuperación confirmada no ofrece una acción de cancelación desde la interfaz. Las correcciones administrativas siguen pendientes de definición. |
| RF-11 | La administradora puede marcar fechas como festivas o no lectivas y habilitar sesiones en ellas. La conducta predeterminada de las recurrencias en festivos sigue pendiente de decisión. |
| RF-12 | El entorno local permite iniciar la aplicación con datos ficticios y reponerlos o vaciar la base mediante comandos que requieren confirmación. |
| RF-13 | La administradora puede alternar entre modo claro y oscuro desde todas las páginas y áreas. Si no existe una preferencia guardada, se usa el modo claro; la selección se conserva al recargar y no depende del modo del dispositivo. |

## 3. Reglas de negocio

1. El nombre del alumno es obligatorio y único tras normalizar espacios y diferencias entre mayúsculas y minúsculas. El teléfono no identifica al alumno.
2. Las relaciones entre registros utilizan identificadores estables, no nombres visibles. Dar de baja a un alumno conserva la integridad de sus asignaciones y registros existentes.
3. Una ausencia libera una plaza solo después de superar la validación del preaviso mínimo de 24 horas.
4. Una recuperación requiere plaza disponible, el mismo nivel y modalidad que la sesión original y una fecha dentro del plazo inclusivo de siete días naturales.
5. Se puede reservar una recuperación antes de que tenga lugar la sesión original si la ausencia se registró a tiempo.
6. La interfaz no permite cancelar una recuperación confirmada.
7. El aforo se valida al modificar asignaciones, registrar ausencias o confirmar recuperaciones. Los cambios de plazas se aplican de forma consistente para evitar sobreocupación.
8. Al cambiar un grupo, las sesiones futuras generadas sin reservas se regeneran. Las sesiones habilitadas manualmente y las vinculadas a ausencias o recuperaciones conservan su ID, fecha, hora, duración y relaciones.
9. Los horarios y sesiones existentes sin duración guardada conservan ese dato pendiente. No se asigna una duración predeterminada inventada; al editar el grupo se puede completar.
10. En días no lectivos la aplicación permite habilitar sesiones manualmente. No se presupone si las recurrencias se suspenden o continúan.

## 4. Modelo de información

- **Alumno:** ID estable, nombre, valor normalizado para comprobar unicidad, teléfono opcional y estado de alta o baja.
- **Grupo:** ID, nombre, nivel, modalidad, aforo y alumnos asignados.
- **Horario semanal:** día de la semana, hora de inicio y duración en minutos. Un grupo tiene como máximo un horario por día.
- **Asignación:** relación entre alumno y grupo, utilizada para mostrar participantes y calcular ocupación.
- **Sesión:** ID, grupo, fecha, hora de inicio, duración cuando está especificada, aforo aplicable y disponibilidad en el calendario. Conserva el nivel y la modalidad con los que se creó.
- **Ausencia:** ID, alumno, sesión habitual afectada, fecha y hora de registro y estado.
- **Recuperación:** ID, ausencia de origen, sesión alternativa y estado. Una reserva confirmada incrementa la ocupación de la sesión alternativa.
- **Día de calendario:** fecha y estado lectivo o no lectivo, con las sesiones habilitadas que correspondan.
- **Configuración del centro:** parámetros necesarios para horarios y calendario, sin opciones que impongan decisiones aún pendientes.

## 5. Flujos principales

### Alumnos

La administradora busca por nombre para detectar registros existentes, crea el alumno con nombre y teléfono opcional, y lo asigna a grupos. Puede editar sus datos o darlo de baja. Las referencias históricas conservan el mismo ID aunque cambie el nombre.

### Grupos y horarios

La administradora define nombre, nivel, modalidad, aforo y alumnos. Selecciona uno o varios días de lunes a domingo; puede seleccionar todos los días o de lunes a viernes, copiar la hora y duración de un día al resto y ajustar cada día individualmente. El resumen muestra intervalos, por ejemplo: lunes 09:00–10:00 y miércoles 11:00–12:00.

Al guardar, el sistema genera sesiones semanales para las próximas seis semanas. Al editar el horario, regenera las sesiones futuras sin reservas; conserva las sesiones manuales o vinculadas a ausencias y recuperaciones. Las sesiones antiguas sin duración siguen identificadas como pendientes hasta que la administradora la complete.

### Agenda

La administradora navega por fecha o semana. Cada sesión muestra hora, grupo, nivel, modalidad y ocupación numérica, como «7 de 10 · 3 plazas libres». Puede abrir el detalle para consultar participantes, ausencias y recuperaciones e iniciar las acciones disponibles.

### Ausencias

Desde una sesión habitual, la administradora selecciona un alumno asignado. El sistema compara el momento del registro con el inicio de la clase. Con al menos 24 horas de preaviso, confirma la ausencia y libera la plaza. Con menos tiempo, rechaza la operación sin modificar la sesión.

### Recuperaciones

Desde una ausencia elegible, la administradora busca sesiones con plaza, nivel y modalidad coincidentes y fecha dentro del plazo. Selecciona una opción, revisa el resumen y confirma. La ocupación se actualiza y la interfaz no ofrece cancelar la recuperación.

### Calendario del centro

La administradora marca fechas festivas o no lectivas y puede habilitar sesiones en ellas. La aplicación muestra etiquetas textuales para las fechas y sesiones; la conducta automática de las recurrencias en festivos sigue pendiente.

### Apariencia

En todas las páginas y áreas de la aplicación, la administradora puede alternar entre modo claro y modo oscuro. El modo claro es el predeterminado cuando aún no existe una selección guardada; después, la aplicación recuerda el último modo elegido al recargarse. La aplicación no sincroniza la apariencia con el ajuste del sistema operativo. El modo elegido solo cambia la presentación y no modifica los datos ni las reglas de gestión.

## 6. Interfaz y accesibilidad

La navegación principal contiene cinco áreas:

1. **Agenda / Inicio:** vista diaria predeterminada, acceso a la semana y navegación entre fechas.
2. **Alumnos:** búsqueda por nombre, alta, edición, baja y asignaciones.
3. **Grupos y horarios:** nivel, modalidad, días y horarios independientes, aforo y participantes.
4. **Ausencias y recuperaciones:** registro de ausencias y consulta/reserva de recuperaciones.
5. **Calendario del centro:** festivos, días no lectivos y sesiones habilitadas.

En móvil se prioriza una columna con controles táctiles cómodos; en pantallas anchas la agenda puede mostrar calendario y detalle sin ocultar acciones operativas. La fecha, hora y grupo aparecen primero. La ocupación y las plazas se indican con números y texto. Los estados de disponibilidad, clase completa, ausencia y recuperación no dependen solo del color.

El control de apariencia está disponible en todas las páginas y áreas. Comunica el modo actual con una etiqueta accesible y conserva el foco visible y la navegación por teclado.

La identidad de Belén Pilates conserva su símbolo en `assets/brand/logo.webp`, la tipografía del sistema, las tarjetas redondeadas y las sombras discretas. El modo claro mantiene los colores actuales: fondo cálido `#F5F1F0`, superficies blancas `#FFFFFF`, texto `#252525`, bordes `#D7D9DB` y tonos Regimental Blue (`#426282`, `#295178`, `#5C7998`); su aspecto no cambia salvo por la incorporación del control de apariencia.

El modo oscuro usa una paleta completa inspirada en Regimental Blue y en los tonos metálicos de la identidad visual. No invierte automáticamente los colores claros. Los roles de color se mantienen en tokens centrales compartidos por todas las vistas y componentes, sin sobrescrituras de color dispersas.

| Rol del token en modo oscuro | Color |
|---|---|
| Fondo de página | `#151B21` |
| Superficie | `#202A33` |
| Superficie elevada | `#263440` |
| Texto principal | `#F5F1F0` |
| Texto secundario | `#C5CDD5` |
| Borde y separadores | `#72808C` |
| Control primario Regimental Blue | `#426282` con texto claro |
| Acento, selección y foco | `#96B1C9` |
| Disponible | `#8FC5A6` |
| Completa | `#B4BBC2` |
| Ausencia | `#EFC37E` |
| Recuperación | `#94B2D0` |
| Error o acción destructiva | `#F39A9A` |

Los gráficos, diálogos, formularios, calendarios, confirmaciones, mensajes informativos y errores siguen los mismos tokens del modo activo. Los estados conservan etiquetas o iconos además del color.

La interfaz conserva su diseño mobile-first y adaptable actual; este cambio no introduce una nueva disposición para teléfonos. Incluye foco visible, etiquetas asociadas a campos, mensajes específicos en español y contraste objetivo WCAG AA en ambos modos. Se procuran objetivos táctiles de al menos 44 × 44 CSS px. Las acciones de confirmación y las operaciones que reponen o vacían datos solicitan confirmación cuando corresponde.

Los prototipos de referencia están en [`docs/mockups/`](mockups/index.html). La agenda diaria es la vista elegida para inicio y conserva el cambio a vista semanal.

## 7. Diseño técnico y ejecución

- **Frontend:** React, TypeScript y Vite en `frontend/`.
- **Preferencia visual:** la selección de modo se conserva al recargar. No se añaden dependencias para el cambio salvo que el plan del cambio justifique una.
- **Backend:** API JSON con FastAPI y Python 3.12 gestionado con `uv`.
- **Persistencia local:** SQLite con SQLAlchemy Core; no se usa SQL directo en la lógica de la aplicación.
- **Migraciones:** Alembic, ejecutadas al iniciar el backend.
- **Pruebas:** Vitest y pytest para unidades; Playwright Test con Google Chrome para recorridos de navegador. Las pruebas usan bases SQLite aisladas.
- **Desarrollo local:** `npm run dev`. `npm test` ejecuta las suites; `npm run seed` repone datos ficticios y `npm run empty` vacía la base, ambos con confirmación.
- **Datos iniciales:** alumnos, grupos, sesiones futuras completas y con plazas, ausencias a ambos lados del límite, recuperaciones y días no lectivos; todos son ficticios.
- **Autenticación actual:** flujo local simulado para la administradora, sin Supabase Auth ni acceso para alumnos.
- **Evolución prevista por el curso:** harness y CI; después Supabase Auth/Postgres con RLS y Render; OpenRouter en el capstone. Se mantiene ese orden y no se adelantan estas integraciones al MVP local.

La especificación de tecnologías, fases y comandos del curso se mantiene en [`docs/TECH_STACK.md`](TECH_STACK.md).

## 8. Criterios de aceptación

1. La aplicación local inicia con datos ficticios y permite recorrer Agenda, Alumnos, Grupos y horarios, Ausencias y recuperaciones, y Calendario del centro.
2. Se rechazan nombres vacíos o repetidos tras normalizar espacios y mayúsculas; editar el nombre conserva el ID y las relaciones.
3. La administradora puede gestionar grupos con días semanales múltiples, horas y duraciones independientes, selección rápida, copia de horarios, resumen por intervalos, nivel, modalidad, aforo y alumnos.
4. La agenda muestra sesiones con hora, grupo, nivel, modalidad, participantes, ocupación y plazas libres.
5. La ocupación nunca supera el aforo y las sesiones completas se identifican con texto y número.
6. Una ausencia registrada exactamente 24 horas antes se acepta y libera una plaza; con menos preaviso se rechaza sin modificar la sesión.
7. Las recuperaciones propuestas coinciden en nivel y modalidad, tienen plaza y caen dentro de los siete días naturales posteriores, incluido el séptimo.
8. Se puede reservar por adelantado una recuperación para una ausencia válida anterior a la sesión original; la confirmación ocupa plaza y no se puede cancelar desde la interfaz.
9. La administradora puede marcar días no lectivos y habilitar sesiones en ellos sin aplicar una política automática pendiente a las recurrencias.
10. Los recorridos principales se cubren con pruebas automatizadas y de navegador; las pruebas del MVP local no usan Supabase.
11. La interfaz conserva la identidad Regimental Blue, el diseño adaptable existente, el foco visible y la comunicación textual de estados en ambos modos.
12. Sin una preferencia guardada se inicia en modo claro; el control permite cambiar el modo en todas las páginas y áreas. Una prueba end-to-end confirma que la selección se conserva al recargar y no sigue el ajuste del dispositivo.
13. El modo claro conserva el aspecto actual salvo por el control de apariencia. Ambos modos usan tokens centrales; gráficos, diálogos, mensajes y estados aplican el tema activo y mantienen el contraste WCAG AA.
14. Las capturas de Agenda/Inicio en ambos modos se guardan en `docs/changes/dark-mode/`.

## 9. Decisiones pendientes

1. **Festivos:** decidir si las sesiones recurrentes se suspenden por defecto y cómo se reactivan.
2. **Correcciones:** definir cuándo puede revertirse un error administrativo que afecta una recuperación confirmada.
3. **Derecho de recuperación:** confirmar si cada ausencia genera como máximo una recuperación y qué ocurre si no se utiliza.
4. **Homónimos:** validar si el rechazo de nombres repetidos es aceptable para el centro.
5. **Privacidad:** revisar las medidas de protección y conservación de datos antes de usar información real.
6. **Exportación JSON:** reevaluar después del MVP; no forma parte de la versión actual.
