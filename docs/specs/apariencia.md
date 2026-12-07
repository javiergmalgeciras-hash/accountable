# Apariencia

## 2. Requisitos funcionales

| ID    | Requisito                                                                                                                                                                               |
| ----- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-13 | El menú bajo las iniciales del usuario permite elegir los temas claro, oscuro o sistema y cerrar sesión. La elección se recuerda; el tema sistema sigue la preferencia del dispositivo. |

## 5. Flujos principales

### Apariencia

En el menú situado bajo las iniciales del usuario, tanto la administradora como el alumno pueden elegir modo claro, oscuro o sistema y cerrar sesión. La aplicación recuerda el tema elegido. En modo sistema, sigue la preferencia del dispositivo. El tema solo cambia la presentación y no modifica datos ni reglas de gestión.

## 6. Interfaz y accesibilidad

### Identidad visual y modos

El menú del usuario comunica el tema actual con una etiqueta accesible, conserva el foco visible y permite navegar con teclado. La opción de cerrar sesión está disponible para ambos roles.

La identidad de Belén Pilates usa Regimental Blue como color principal, fondo cálido `#F5F1F0`, superficies blancas `#FFFFFF`, texto `#252525`, bordes `#D7D9DB` y tonos de apoyo `#426282`, `#295178` y `#5C7998`. Conserva el símbolo propio de `assets/brand/logo.webp`, tipografía del sistema, tarjetas suavemente redondeadas y sombras discretas. No usa el logotipo Gratz ni sugiere una asociación comercial con Gratz.

La tipografía usa fuentes del sistema (`system-ui`, `Arial`, `sans-serif`); una serif local o Georgia puede usarse de forma discreta. No se cargan fuentes externas en tiempo de ejecución.

El modo oscuro usa una paleta accesible completa inspirada en Regimental Blue y los tonos metálicos de la identidad visual. No invierte automáticamente los colores claros. Los roles se mantienen en tokens centrales compartidos por todas las vistas y componentes, sin sobrescrituras dispersas.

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

La identidad comunica calma, precisión, profesionalidad, calidad y sencillez. Evita grandes superficies saturadas, gradientes excesivos, adornos innecesarios y elementos visuales que parezcan implicar una relación oficial con Gratz.

## 8. Criterios de aceptación

12. El menú bajo las iniciales ofrece modo claro, oscuro y sistema, recuerda la elección, sigue el dispositivo en modo sistema y permite cerrar sesión.
13. Ambos modos aplican los tokens de Regimental Blue y mantienen contraste objetivo WCAG AA; gráficos, diálogos, mensajes y estados usan el tema activo.
14. La interfaz mantiene el símbolo propio, no usa el logotipo Gratz como identidad y no carga fuentes externas en tiempo de ejecución.
