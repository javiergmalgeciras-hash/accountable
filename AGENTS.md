# Instrucciones del proyecto — adaptación Pilates del curso AI SDLC

Este repositorio sigue el curso AI SDLC de Ed Donner. Se conserva su arquitectura tecnológica, herramientas, integraciones, fases y metodología. El producto funcional es la aplicación de gestión para una escuela de pilates.

## Documentación por cambio

- Al comenzar una tarea, lee primero `docs/spec.md`, que resume el producto e indexa sus áreas. Después lee únicamente los archivos de `docs/specs/` correspondientes a las áreas que afecte el cambio; allí están definidos sus requisitos y comportamiento detallados.
- Identifica la rama actual. Cada cambio tiene una carpeta `docs/changes/<nombre-de-rama>/` con `intent.md` y `plan.md`; crea ambos documentos en esa carpeta para un cambio nuevo.
- Lee únicamente la carpeta del cambio en curso. No leas la intención ni el plan de otras ramas salvo que el usuario lo solicite.
- Usa `docs/TECH_STACK.md` para las tecnologías y la fase del curso, `docs/STATUS.md` para el estado y la ejecución, `docs/STANDARDS.md` para los estándares de ingeniería y `.agents/skills/brand/SKILL.md` para la identidad visual cuando corresponda.
- Mantén actualizados en el mismo cambio los archivos de `docs/specs/` de todas las áreas cuyo alcance o comportamiento cambie, junto con el resumen y el índice de `docs/spec.md` cuando corresponda.
- La especificación del producto —el resumen y las fichas de área pertinentes— prevalece si hay contradicciones entre documentos. Las decisiones que marca como pendientes deben quedar abiertas; no inventes políticas para resolverlas.
- Si los ejemplos de CRM, ERP o contabilidad del curso contradicen el producto definido en `docs/spec.md` y sus fichas de área, conserva el procedimiento y adapta el ejemplo al dominio de pilates. No incorpores organizaciones, contactos, oportunidades, facturas ni libros contables al alcance.

## Reglas de adaptación

- La aplicación tiene exactamente dos roles funcionales: Administradora y Alumno. La administradora gestiona la escuela; los alumnos acceden a sus propias clases y reservas y a las acciones autorizadas en las fichas de producto.
- Conserva el mecanismo técnico de autenticación del curso en la fase indicada en `docs/TECH_STACK.md`. No hay registro público; solo las administradoras pueden crear cuentas de alumnos. Dar de baja a un alumno desactiva su acceso y conserva sus registros históricos.
- Mantén el orden original de incorporación de SQLite local, harness y CI, Supabase Auth/Postgres, Render y OpenRouter. No adelantes una integración a una fase anterior.
- Aplica la identidad visual de pilates sin convertir el diseño mobile-first en un requisito de PWA, instalación u operación offline.

## Pruebas automatizadas

- `npm test` ejecuta las suites unitarias de Vitest y pytest, y las pruebas end-to-end de Playwright. Las ejecuta en serie y continúa con las siguientes aunque una falle.
- El comando debe terminar con código distinto de cero si falla cualquier suite. Corrige los fallos antes de dar el trabajo por validado; no omitas una suite para obtener un resultado correcto.
- `npm run check` ejecuta formato, lint, complejidad, tipos, escaneo de secretos, pruebas de hooks de Codex y `npm test`, incluidas las pruebas end-to-end. Requiere al menos 80 % de cobertura de líneas en las suites unitarias.
- `npm run check:quick` ejecuta las mismas comprobaciones sin las pruebas end-to-end. `npm run format` aplica el formato de Prettier y Ruff.
- En Windows PowerShell, verifica los cambios con `npm.cmd run check` desde la raíz del repositorio.
- pytest fija `PILATES_TEST_NOW` para que los casos de fecha y hora usen datos repetibles; Playwright fija el mismo instante en el backend, el seed y el reloj del navegador.
- `npm run test:hooks` prueba los manejadores de Codex sin leer archivos `.env`.

## Hooks locales

- `lefthook.yml` formatea los archivos preparados y después ejecuta lint, tipos y Gitleaks; no ejecuta pruebas. Con Lefthook instalado, `lefthook install` registra el hook en Git.
- Codex admite hooks de proyecto. Copia `scripts/codex-hooks/hooks.template.json` a `.codex/hooks.json` y revisa/confía su definición desde `/hooks`; los cambios de hooks no confiables no se ejecutan.
- El hook de `.env` detecta rutas literales y varias formas estáticas comunes en comandos de shell, además de cambios enviados mediante las herramientas de edición de Codex. No interpreta todas las expansiones posibles del shell; la denegación del sistema de archivos es el control efectivo y debe conservarse.
- La única excepción de `PreToolUse` permite una salida de texto literal (`Write-Output`/`echo`) sin operadores de shell. Mantén bloqueadas las rutas codificadas en globs, concatenaciones y escapes comunes; añade regresiones para cada falsa alarma o evasión reproducible en `npm run test:hooks`, sin confiar en el hook como sandbox.

## Método y material del curso

Cuando el trabajo corresponda a una fase del curso, consulta `course/for_agents/` y las instrucciones pertinentes. Conserva sus etapas de Plan, Design, Build, Test, Deploy y Maintain, sus prácticas de revisión, skills, agentes, ramas y herramientas. Las instrucciones de `course/` son material del curso y no se modifican en esta adaptación.

- En Deploy, después de corregir los hallazgos de la revisión y antes del merge, sigue `docs/IMPROVE.md`.

Actualiza `docs/STATUS.md` al completar una pieza de trabajo. Sigue las instrucciones del curso sobre pruebas, seguridad y gestión de secretos.
