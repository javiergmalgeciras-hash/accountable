# Apariencia

## 2. Requisitos funcionales

| ID    | Requisito                                                                                                                                                                                                                            |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| RF-13 | La administradora puede alternar entre modo claro y oscuro desde todas las páginas y áreas. Si no existe una preferencia guardada, se usa el modo claro; la selección se conserva al recargar y no depende del modo del dispositivo. |

## 5. Flujos principales

### Apariencia

En todas las páginas y áreas de la aplicación, la administradora puede alternar entre modo claro y modo oscuro. El modo claro es el predeterminado cuando aún no existe una selección guardada; después, la aplicación recuerda el último modo elegido al recargarse. La aplicación no sincroniza la apariencia con el ajuste del sistema operativo. El modo elegido solo cambia la presentación y no modifica los datos ni las reglas de gestión.

## 6. Interfaz y accesibilidad

### Identidad visual y modos

El control de apariencia está disponible en todas las páginas y áreas. Comunica el modo actual con una etiqueta accesible y conserva el foco visible y la navegación por teclado.

La identidad de Belén Pilates conserva su símbolo en `assets/brand/logo.webp`, la tipografía del sistema, las tarjetas redondeadas y las sombras discretas. El modo claro mantiene los colores actuales: fondo cálido `#F5F1F0`, superficies blancas `#FFFFFF`, texto `#252525`, bordes `#D7D9DB` y tonos Regimental Blue (`#426282`, `#295178`, `#5C7998`); su aspecto no cambia salvo por la incorporación del control de apariencia.

El modo oscuro usa una paleta completa inspirada en Regimental Blue y en los tonos metálicos de la identidad visual. No invierte automáticamente los colores claros. Los roles de color se mantienen en tokens centrales compartidos por todas las vistas y componentes, sin sobrescrituras de color dispersas.

| Rol del token en modo oscuro     | Color                     |
| -------------------------------- | ------------------------- |
| Fondo de página                  | `#151B21`                 |
| Superficie                       | `#202A33`                 |
| Superficie elevada               | `#263440`                 |
| Texto principal                  | `#F5F1F0`                 |
| Texto secundario                 | `#C5CDD5`                 |
| Borde y separadores              | `#72808C`                 |
| Control primario Regimental Blue | `#426282` con texto claro |
| Acento, selección y foco         | `#96B1C9`                 |
| Disponible                       | `#8FC5A6`                 |
| Completa                         | `#B4BBC2`                 |
| Ausencia                         | `#EFC37E`                 |
| Recuperación                     | `#94B2D0`                 |
| Error o acción destructiva       | `#F39A9A`                 |

Los gráficos, diálogos, formularios, calendarios, confirmaciones, mensajes informativos y errores siguen los mismos tokens del modo activo. Los estados conservan etiquetas o iconos además del color.

## 8. Criterios de aceptación

12. Sin una preferencia guardada se inicia en modo claro; el control permite cambiar el modo en todas las páginas y áreas. Una prueba end-to-end confirma que la selección se conserva al recargar y no sigue el ajuste del dispositivo.
13. El modo claro conserva el aspecto actual salvo por el control de apariencia. Ambos modos usan tokens centrales; gráficos, diálogos, mensajes y estados aplican el tema activo y mantienen el contraste WCAG AA.
14. Las capturas de Agenda/Inicio en ambos modos se guardan en `docs/changes/dark-mode/`.
