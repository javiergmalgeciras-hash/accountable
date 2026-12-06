# Intención: subagentes de revisión y comprobación visual

## Ampliación: CI sin pruebas end-to-end — 2026-12-06

El workflow de GitHub Actions debe ejecutar `npm run check:quick` y dejar las pruebas end-to-end de Playwright para la ejecución local. Se elimina la subida del informe de Playwright, ya que el job de CI deja de ejecutar esas pruebas. Las comprobaciones y las pruebas unitarias que forman parte de `check:quick` se mantienen.

## Problema

Las revisiones de cambios y la comprobación visual de la aplicación requieren atención especializada y distraen del trabajo principal. El proyecto necesita dos roles reutilizables de Codex, compartidos desde el repositorio y adaptados a sus reglas y a la gestión de Pilates.

## Resultado propuesto

Añadir dos agentes de proyecto con la configuración TOML nativa de Codex en `.codex/agents/`:

- `reviewer`: especialista en revisión de código y calidad del software; revisa los cambios de la rama actual según `docs/REVIEW.md`, `AGENTS.md` y `docs/STANDARDS.md`. Busca errores, regresiones, vulnerabilidades de seguridad, incoherencias arquitectónicas, problemas de mantenibilidad y pruebas faltantes. Clasifica los hallazgos como Critical, High, Medium o Low; los bloqueos definidos como Important en `docs/REVIEW.md` deben quedar al menos en High. Cada hallazgo incluye archivo y línea, evidencia, impacto potencial y corrección recomendada. Evita hallazgos especulativos y recomendaciones de estilo innecesarias. Nunca modifica archivos, código, el estado de Git ni la configuración.
- `ui-check`: especialista en control de calidad visual, usabilidad y cumplimiento de marca; lee `docs/spec.md` y `.agents/skills/brand/SKILL.md`, e inspecciona desde el navegador, mediante el servidor MCP `playwright`, cada página accesible de la aplicación en ejecución. Prioriza el diseño adaptable y la usabilidad móvil, y también comprueba la compatibilidad de escritorio, la accesibilidad, la navegación, la consistencia visual y los elementos de interfaz rotos según esos dos documentos. Comprueba los temas claro y oscuro donde estén disponibles y guarda las capturas exclusivamente en `.playwright-mcp/`, directorio ignorado por Git. Nunca modifica código, configuración ni datos persistentes de la aplicación; usa únicamente interacciones visuales inocuas. El informe clasifica cada hallazgo por gravedad e incluye la página afectada, evidencia, referencia a la captura y mejora recomendada.

## Selección del modelo

- El ejercicio original de Claude Code utiliza Claude Sonnet para ambos subagentes por su equilibrio entre capacidad, velocidad y coste.
- La disponibilidad se comprueba en el catálogo incluido con Codex CLI `0.169.0`: `gpt-6.1-sol` y `gpt-6.1-terra` aparecen seleccionables y compatibles. `reviewer` usa `gpt-6.1-sol` con razonamiento alto para aportar capacidades sólidas de codificación y análisis. `ui-check` usa `gpt-6.1-terra` con razonamiento medio por su ajuste para comprensión visual y uso de herramientas, manteniendo un equilibrio entre cobertura, tiempo y coste. Si un identificador no aparece en el catálogo de una instalación, se omite `model` en ese agente para que herede el modelo principal, y se explica esa limitación.

## Restricciones

- Seguir la documentación oficial de Codex para subagentes personalizados: usar archivos TOML independientes en `.codex/agents/`, declarar `name`, `description` y `developer_instructions`, y limitar el resto de campos a opciones documentadas y compatibles con la versión instalada.
- Respetar `AGENTS.md`, `docs/STANDARDS.md`, las skills pertinentes y los controles de seguridad existentes; no debilitar controles, ampliar permisos ni restricciones del sandbox, ni añadir excepciones.
- Ninguno de los dos agentes modifica código de la aplicación.
- Conservar intacto `.codex/config.toml`; crear los agentes únicamente como archivos nuevos dentro de `.codex/agents/`.
- Mantener los límites del producto descritos en `docs/spec.md`; no introducir supuestos funcionales.
- Si falta un prerrequisito —documentación, skill, permisos, servidor MCP o aplicación en ejecución—, informar la limitación en vez de inventar una especificación o sustituirla por supuestos.
- El revisor usa un sandbox de solo lectura siempre que esté disponible. La TOML del subagente no puede cambiar el sandbox heredado: si no se puede asignar uno propio, la sesión principal debe usar modo de solo lectura y el revisor limitarse a comandos como `git diff`, `git log`, `git show`, `grep` y `rg`.
- `ui-check` necesita la app ya iniciada y el MCP `playwright` disponible; solo debe navegar y usar interacciones visuales inocuas.
- Aplicar las restricciones de capacidades admitidas por Codex: `reviewer` conserva shell para los comandos Git de lectura y desactiva `apps`, `plugins`, `memories` y `request_permissions_tool`; `ui-check` desactiva `shell_tool`, `apps`, `plugins`, `memories` y `request_permissions_tool`, y usa Playwright MCP para la inspección y las capturas.
- Los dos agentes heredan el sandbox, la política de aprobación y los servidores MCP de la sesión principal. La TOML no permite aislar un MCP concreto ni definir permisos de archivos propios por agente; no invocar herramientas heredadas que sean ajenas al rol y reportar esa limitación si impide trabajar con el mínimo alcance solicitado.
- Dejar todos los commits y pushes a cargo del usuario; los subagentes no los crean ni ejecutan.

## Criterios de aceptación

1. `.codex/agents/reviewer.toml` define `name`, `description` e instrucciones para revisar cambios frente a `main` según `docs/REVIEW.md`, reportar con evidencia y no escribir.
2. `.codex/agents/ui-check.toml` define `name`, `description` e instrucciones para usar el MCP de Playwright, revisar cada página accesible y ambos temas, y guardar una captura de cada página y tema en `.playwright-mcp/` sin alterar la aplicación.
3. Las definiciones usan únicamente campos nativos documentados por Codex y se guardan en TOML.
4. `docs/STATUS.md` registra la creación de los agentes.
5. Cada agente desactiva las capacidades que no necesita y conserva solo las necesarias para su función, dentro de los límites de herencia de Codex.
