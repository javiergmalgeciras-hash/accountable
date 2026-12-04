# Plan de Build — comprobaciones del harness

## Archivos que cambian

- `package.json`, `package-lock.json` y `frontend/package.json`: dependencias y comandos npm.
- `eslint.config.mjs`, `.prettierignore` y `frontend/vite.config.ts`: lint, formato y cobertura del frontend.
- `pyproject.toml` y `uv.lock`: Ruff, ty y cobertura de pytest.
- `.gitleaks.toml` y `.gitleaks.dir.toml`: ambos conservan las reglas predeterminadas y la excepción exacta `.env`; solo el escaneo del árbol de trabajo excluye `.venv`, `node_modules` y `.cache`.
- `scripts/run-checks.mjs` y `scripts/run-tests.mjs`: ejecución completa, acumulación de fallos y opción rápida sin E2E.
- `lefthook.yml`: formato de archivos preparados, seguido de lint, tipos y escaneos de secretos; sin pruebas.
- `.codex/hooks.json` y `scripts/codex-hooks/`: revisión de `.env` y `check:quick` de fin de turno, con pruebas automatizadas del comportamiento.
- Código y pruebas frontend/backend: correcciones que indiquen las comprobaciones, sin desactivar reglas.
- `AGENTS.md` y `docs/STATUS.md`: comandos y resultado verificado.

## Orden de trabajo

1. Añadir dependencias y configuraciones de ESLint, Prettier, Ruff, ty y cobertura, con complejidad máxima 15.
2. Ejecutar formato, lint, tipos y cobertura por separado; corregir el código y añadir pruebas enfocadas donde la cobertura lo requiera.
3. Implementar los runners para que `check` recopile el resultado de cada comprobación y `check:quick` omita únicamente Playwright.
4. Configurar el escaneo del árbol con `.gitleaks.dir.toml` y el historial con `.gitleaks.toml`; limitar las exclusiones de directorios generados al escaneo del árbol.
5. Documentar los comandos en `AGENTS.md` y registrar el resultado en `docs/STATUS.md`.
6. Ejecutar `npm run check`, revisar el diff completo y dejar constancia de cualquier impedimento externo sin marcarlo como éxito.
7. Verificar el pre-commit con Lefthook y probar los hooks del agente para archivos permitidos/protegidos, resultado satisfactorio, fallo de `check:quick` y la salida tras una continuación.

## Riesgos

- El umbral del 80 % puede revelar funciones o ramas sin pruebas; se añaden pruebas que cubran comportamiento observable.
- Las reglas recomendadas de Hooks y accesibilidad pueden encontrar problemas reales en los componentes; se corrigen las causas sin suprimir reglas.
- La instalación de gitleaks es una herramienta del sistema indicada por el curso. El escaneo del árbol excluye solo los directorios generados aprobados; el historial conserva las reglas predeterminadas y solo la excepción exacta `.env`.
- El runner debe funcionar en Windows, macOS y Linux, y conservar el orden serial de las suites existente.

## Prueba

- `npm run format` y después `npm run check`.
- `npm run check:quick` para verificar el mismo conjunto sin Playwright.
- Revisar que los informes frontend y backend muestren al menos 80 % de cobertura de líneas.
- Comprobar que una falla individual haga terminar el runner con código distinto de cero, aunque las comprobaciones restantes se ejecuten.
