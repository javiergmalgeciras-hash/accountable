# Diseño técnico y ejecución

## 2. Requisitos funcionales

| ID    | Requisito                                                                                                                                      |
| ----- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-12 | El entorno local permite iniciar la aplicación con datos ficticios y reponerlos o vaciar la base mediante comandos que requieren confirmación. |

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

La especificación de tecnologías, fases y comandos del curso se mantiene en [`docs/TECH_STACK.md`](../TECH_STACK.md).

## 8. Criterios de aceptación

10. Los recorridos principales se cubren con pruebas automatizadas y de navegador; las pruebas del MVP local no usan Supabase.
