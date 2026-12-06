# Plan

## Ampliación: CI sin pruebas end-to-end — 2026-12-06

### Archivos

- `.github/workflows/ci.yml`: ejecutar `npm run check:quick` y quitar el paso de subida del informe Playwright, exclusivo de E2E.
- `docs/STATUS.md`: registrar el comportamiento actualizado de CI.
- `docs/changes/subagents/intent.md` y este plan: documentar el alcance de este ajuste dentro de la rama actual.

### Verificación

- Revisar el diff y confirmar que CI conserva la instalación de Node y Python y las comprobaciones rápidas, sin pasos dedicados a Playwright.
- No ejecutar suites de pruebas para este ajuste de configuración.

## Objetivo

Definir los subagentes `reviewer` y `ui-check` para este repositorio, y limitar las herramientas de `ui-check` mediante hooks de Codex sin alterar las capacidades del agente principal ni del revisor.

## Archivos del cambio

- `.codex/agents/reviewer.toml` y `.codex/agents/ui-check.toml`: roles, instrucciones y capacidades.
- `scripts/codex-hooks/guard-playwright-folder.mjs`: validación de destinos de salida Playwright.
- `scripts/codex-hooks/guard-ui-check-tools.mjs`: allowlist de herramientas para `ui-check`.
- `scripts/codex-hooks/hooks.template.json` y `.codex/hooks.json`: plantilla y configuración activa; conservar los hooks `.env` y `Stop`.
- `scripts/test-codex-hooks.mjs`: casos de guardia sintéticos y alcance por agente.
- `docs/changes/subagents/intent.md`, este plan y `docs/STATUS.md`.

El árbol de trabajo también tiene cambios ajenos a este objetivo en `.codex/config.toml` y `frontend/src/pages/GroupsPage.test.tsx`; deben excluirse del commit de subagentes.

## Secuencia

1. Consultar la especificación del producto, estándares, guía de marca, documentación del curso y herramientas MCP disponibles.
2. Definir los agentes TOML según sus funciones: revisión de solo lectura y comprobación visual vía Playwright.
3. Implementar una guardia default-deny de herramientas para `ui-check` y una guardia separada de rutas para artefactos Playwright.
4. Registrar ambas guardias en la plantilla y `.codex/hooks.json`, conservando las reglas existentes.
5. Añadir pruebas sintéticas para rutas permitidas y denegadas, errores, herramientas desconocidas y aislamiento entre agentes.
6. Ejecutar integración real permitida con el subagente, correr el check completo y documentar con precisión las limitaciones.

## Riesgos y límites

- Los subagentes heredan el sandbox, las aprobaciones y los servidores MCP de la sesión; la configuración TOML no crea aislamiento de archivos por agente.
- La allowlist Playwright no evita efectos de clics, formularios o evaluación de JavaScript en una aplicación. La prueba de integración usa una página pública inocua y no modifica datos del producto.
- Las salidas de herramientas nuevas deben revisarse antes de ampliar las allowlists.
- Un error en el hook global con `onFailure: "block"` puede bloquear llamadas de otros agentes antes de identificar el agente.
- Las instrucciones de `ui-check` prohíben usar herramientas no autorizadas y guardar capturas fuera de `.playwright-mcp/`; esas denegaciones concretas no se pueden probar mediante una llamada real de ese agente sin contradecir sus instrucciones.

## Verificación final — 2026-12-06

- `npm.cmd run check` pasó las 10 comprobaciones: formato, lint, tipos, secretos, hooks, Vitest 46/46 (87,79 % de cobertura de líneas), pytest 30/30 (87,19 %) y Playwright E2E 8/8.
- La integración real del subagente navegó a `https://example.com`, inspeccionó el título y el snapshot, y creó `.playwright-mcp/ui-check-integration-example.png` junto a un snapshot automático en el mismo directorio.
- La guardia activa de `.codex/hooks.json` permitió las herramientas Playwright revisadas. Una llamada real del subagente a `collaboration.send_message` fue denegada por `PreToolUse` como herramienta no autorizada.
- No se ejecutaron intentos reales de captura fuera de `.playwright-mcp/`, `apply_patch` ni `mcp__node_repl__js`: el subagente los rechazó por sus instrucciones de desarrollador. Las denegaciones para estos casos y la preservación de permisos de `main`/`reviewer` constan solo en las pruebas sintéticas de hooks. El agente principal ejecutó el check completo; la definición de `reviewer` conserva shell para comandos de lectura.
- Gitleaks terminó correctamente y no encontró secretos; el escaneo del árbol informó que no podía leer `.pytest_cache`. Hubo advertencias deprecadas de Starlette/Alembic y una advertencia ESM en E2E, sin fallos.
- Esta comprobación fue un smoke test de seguridad y conectividad, no una revisión visual de la aplicación Pilates.
