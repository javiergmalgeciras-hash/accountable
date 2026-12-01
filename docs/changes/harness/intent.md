# Intención: comprobaciones del harness

## Contexto existente

La parte documental del harness ya enlaza `docs/STANDARDS.md` desde `AGENTS.md` y revisa esos estándares en `docs/REVIEW.md`. Este cambio continúa el trabajo de la misma rama y mantiene esa documentación.

## Problema

El repositorio necesita comprobaciones reproducibles que detecten problemas de formato, lint, complejidad, tipos, secretos y cobertura antes de integrar cambios.

## Resultado propuesto

Añadir `npm run check` con Prettier y ESLint para el frontend, Ruff para el backend, TypeScript y ty, gitleaks para el árbol de trabajo y el historial de Git, y `npm test` con al menos un 80 % de cobertura de líneas en las suites unitarias.

Añadir `npm run check:quick` con las mismas comprobaciones sin las pruebas end-to-end y `npm run format` para corregir el formato automáticamente.

## Restricciones

- Aplicar las reglas recomendadas de TypeScript, React Hooks y accesibilidad.
- Ninguna función puede superar una complejidad ciclomática de 15.
- No omitir reglas ni suites para hacer pasar las comprobaciones.
- Gitleaks conserva la excepción exacta para `.env`; el escaneo del árbol de trabajo omite además solo `.venv`, `node_modules` y `.cache` mediante una configuración específica. El escaneo del historial no usa esas exclusiones.
- Mantener los recorridos end-to-end en `npm test` y `npm run check`.

## Criterios de éxito

1. `npm run check` ejecuta todas las comprobaciones y termina con código distinto de cero si alguna falla.
2. `npm run check:quick` ejecuta las mismas comprobaciones, incluidas las suites unitarias con cobertura, y omite solo Playwright.
3. `npm run format` corrige el formato del frontend y backend.
4. Prettier, ESLint, Ruff, tsc, ty, gitleaks y las suites aplicables terminan correctamente sin relajar reglas.
5. `AGENTS.md` documenta los nuevos comandos y `docs/STATUS.md` registra el resultado.
