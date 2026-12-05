# Plan: dark mode

## Files that change

- `frontend/src/App.tsx`: mantener el estado de apariencia en el componente común, leer y guardar la elección en `localStorage`, aplicar el tema a `document.documentElement` y añadir un control accesible en la barra superior compartida por todas las áreas.
- `frontend/src/styles.css`: centralizar todos los valores de color actuales en tokens semánticos; conservar exactamente los valores del modo claro; añadir los tokens oscuros definidos en `docs/spec.md` y usarlos en navegación, fondos, formularios, estados, mensajes, diálogos, focos, bordes y sombras.
- `frontend/src/App.test.tsx`: añadir pruebas unitarias del valor predeterminado, la restauración de una elección guardada, el cambio de tema y su aplicación al navegar entre áreas.
- `e2e/pilates.spec.ts`: añadir un recorrido end-to-end para el control global, la persistencia tras recargar y las capturas de Agenda.
- `docs/changes/dark-mode/agenda-light.png` y `docs/changes/dark-mode/agenda-dark.png`: capturas finales de Agenda/Inicio en ambos modos, generadas durante el recorrido end-to-end.
- `docs/STATUS.md`: registrar el resultado de las comprobaciones y la entrega de las capturas.

`docs/spec.md` ya recoge el diseño acordado y será la referencia del trabajo. No se prevén cambios de backend, cambios de distribución móvil ni nuevas dependencias.

## Order of work

1. **Preparar la referencia visual y los tokens.** Antes de modificar estilos, guardar temporalmente una captura de Agenda en modo claro para comparar. Auditar los colores literales de `styles.css`, incluidos los de sombras, estados, foco, errores y superficies. Moverlos a tokens centrales conservando sus valores claros actuales; después definir el conjunto oscuro según `docs/spec.md`. No rediseñar la navegación ni la disposición adaptable.
2. **Añadir la preferencia y el control compartido.** En `App.tsx`, inicializar el modo desde `localStorage` y usar claro si no hay una elección válida. Aplicar la selección a `document.documentElement` antes del primer repintado y guardarla cuando cambie. Añadir un botón con nombre accesible y estado anunciado en la barra superior común. El control será manual; no consultar la preferencia del sistema.
3. **Cubrir el comportamiento con Vitest.** Extender `App.test.tsx` para comprobar el modo claro inicial, la restauración del modo oscuro guardado, el cambio del atributo global y la disponibilidad del control al cambiar de área.
4. **Cubrir el recorrido real y guardar evidencias.** En `e2e/pilates.spec.ts`, comprobar el modo inicial, alternar el tema, recorrer las cinco áreas, recargar y confirmar que se conserva la selección. Volver a Agenda diaria y guardar las dos capturas finales con los nombres indicados en `docs/changes/dark-mode/`.
5. **Verificar y registrar.** Ejecutar `npm run check`; revisar visualmente la captura clara frente a la referencia temporal y comprobar el contraste de textos, estados, foco, formularios y diálogos en ambos modos. Confirmar que la navegación móvil existente sigue visible y que no hay desbordamiento. Actualizar `docs/STATUS.md` con los resultados.

## Risks

- `styles.css` contiene numerosos colores literales en reglas distintas. Centralizarlos puede cambiar accidentalmente el aspecto claro; se preservarán sus valores y se comparará Agenda con la referencia tomada antes del cambio.
- La paleta oscura debe mantener WCAG AA en textos, botones, estados, mensajes y diálogos. Las superficies y los colores semánticos deben combinarse por rol, sin depender únicamente del color para comunicar estados.
- La elección vive en el almacenamiento del navegador. Si se borra esa preferencia, la aplicación vuelve al modo claro; no se sincroniza entre dispositivos ni con el sistema operativo.
- No se encontró un componente de gráficos en el frontend actual. No se añadirá uno como parte de este cambio; cualquier gráfico existente o futuro deberá consumir los mismos tokens.
- El control debe caber en la barra superior existente, incluso en pantallas estrechas, sin convertir el cambio en un rediseño móvil.
- Las capturas dependen del Chrome configurado para Playwright y de los datos y reloj deterministas de E2E. El aspecto final requiere además una revisión visual; las aserciones de navegador no validan por sí solas la calidad estética.

## Proof

- **Unitarias — Vitest, `frontend/src/App.test.tsx`:** probar que una preferencia ausente inicia en claro; que una preferencia oscura guardada se restaura; que el botón alterna el tema global; y que el control sigue disponible al navegar por las áreas. Ejecutar con `npm run test:frontend`.
- **End-to-end — Playwright, `e2e/pilates.spec.ts`:** añadir un caso que confirme el modo inicial, el cambio manual, la disponibilidad en las cinco áreas y la persistencia tras recargar. El mismo caso guardará `agenda-light.png` y `agenda-dark.png` en `docs/changes/dark-mode/`. Ejecutar con `npm run test:e2e`.
- **Regresión móvil — Playwright:** mantener y ejecutar el caso existente `navegación móvil mantiene cinco accesos táctiles y el foco visible` para proteger la distribución actual.
- **Criterio completo:** `npm run check` debe pasar, y la revisión visual debe confirmar que el modo claro conserva su aspecto anterior salvo el control y que ambas paletas cumplen WCAG AA.
