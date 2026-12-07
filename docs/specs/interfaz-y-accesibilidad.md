# Interfaz y accesibilidad

## 6. Interfaz y accesibilidad

La navegación y las acciones disponibles dependen del rol:

- **Administradora:** agenda, alumnos y cuentas, grupos y horarios, ausencias y recuperaciones, calendario del centro y funciones de administración.
- **Alumno:** sus clases y reservas, comunicar ausencias y reservar recuperaciones elegibles.

La interfaz es adaptable a escritorio y móvil, con atención especial a teléfonos Android en orientación vertical. En pantallas estrechas prioriza una columna, objetivos táctiles cómodos de al menos 44 × 44 CSS px, acciones principales fáciles de alcanzar, formularios concisos y navegación consistente. No requiere instalar una PWA ni permite usar la aplicación compartida sin conexión.

La sección de Administradora «Copias de seguridad y exportación» presenta dos descargas bajo demanda: Excel (.xlsx) y JSON versionado. Los controles se adaptan a móvil y escritorio e informan claramente de carga, descarga correcta o error; la autorización real se aplica también en el backend.

La agenda administrativa prioriza fecha, hora y grupo; muestra ocupación y plazas con números y texto, y permite consultar participantes, ausencias y recuperaciones. La experiencia del alumno muestra sus propias clases y reservas y, para cada clase, los totales de capacidad, plazas reservadas y disponibles, sin datos personales de terceros.

Los estados de disponibilidad, clase completa, ausencia y recuperación usan etiquetas o iconos además del color. La interfaz ofrece foco visible, etiquetas asociadas a campos, mensajes específicos en español y contraste objetivo WCAG AA en ambos modos. Las operaciones que requieren confirmación la solicitan antes de completarse.

Los textos visibles usan español profesional, etiquetas breves y terminología consistente para alumnos, grupos, clases, ausencias, plazas y recuperaciones. Los mensajes de error son concretos y comprensibles; evitan jerga y frases promocionales.

Los prototipos de referencia están en [`docs/mockups/`](../mockups/index.html). La agenda diaria es la vista elegida para inicio y conserva el cambio a vista semanal.

## 8. Criterios de aceptación

11. La interfaz conserva la identidad Regimental Blue, funciona en escritorio y móvil con atención a Android, mantiene el foco visible y comunica los estados también mediante texto o iconos.
