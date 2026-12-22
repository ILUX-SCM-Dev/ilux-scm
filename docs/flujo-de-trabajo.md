# Flujo de trabajo — ILUX SCM

Todo el trabajo vive en el Project **ILUX SCM** de la organización `ILUX-SCM-Dev`.
Si no hay issue, no se programa.

## 1. Las piezas y para qué sirve cada una

| Pieza | Responde a | Ejemplo |
|---|---|---|
| **Issue** | ¿Qué hay que hacer? | "Reto ILUX: devoluciones" |
| **Etiquetas** | ¿Qué tipo de trabajo es y qué parte del código toca? | `tipo: bug`, `area: frontend` |
| **Milestone** | ¿En qué entrega sale? | `v1.0 Demo a ILUX` |
| **Status** (Project) | ¿En qué va? | En progreso |
| **Prioridad** (Project) | ¿Qué va primero? | Alta |
| **Tamaño** (Project) | ¿Cuánto trabajo es? | M |
| **Iteración** (Project) | ¿En qué quincena se hace? | Iteración 2 |
| **Assignee** | ¿Quién lo hace? | Matías |

Regla: la planeación (estado, prioridad, tamaño, iteración) va en campos del Project, no en etiquetas.
Así no hay dos lugares diciendo cosas distintas.

## 2. Estados (Status)

- **Backlog**: existe, pero aún no está listo o no es para esta iteración.
- **Por hacer**: claro y priorizado; el siguiente que esté libre lo toma.
- **En progreso**: alguien lo tiene asignado y tiene rama abierta.
- **En revisión**: hay un Pull Request esperando que otro lo revise.
- **Hecho**: el PR se mezcló a `main` (el issue se cierra solo).

## 3. Ramas, commits y Pull Requests

1. Tomar un issue → asignármelo → moverlo a **En progreso**.
2. Crear rama desde `main` actualizado:
   ```bash
   git switch main && git pull
   git switch -c feat/12-devoluciones      # tipo/numero-descripcion
   ```
   Tipos de rama: `feat/`, `fix/`, `docs/`, `chore/`, `test/`.
3. Commits pequeños con prefijo: `feat: ...`, `fix: ...`, `docs: ...`, `test: ...`, `chore: ...`.
4. Subir y abrir PR:
   ```bash
   git push -u origin feat/12-devoluciones
   gh pr create --fill
   ```
   En la descripción escribir `Closes #12` para que el issue se cierre solo al mezclar.
   Tiene que ser en inglés (`Closes`, `Fixes` o `Resolves`): GitHub no reconoce "Cierra" y el issue queda abierto.
5. **La revisión es el CI más la revisión humana.** Con el CI en verde, quien abrió el PR lo puede mezclar (desde el 14 dic GitHub no exige la aprobación de otro integrante, D26), salvo si toca la sesión, el sin conexión o las migraciones: ahí otra persona lo lee y lo aprueba en el PR antes de mezclar. En la descripción del PR se señala qué partes necesitan esa lectura.
6. Mezclar con **Squash and merge** y borrar la rama.

Todo cambio entra por un PR con su CI: no se pasan cambios por fuera del repositorio (archivos comprimidos, copias sueltas) para revisarlos o mezclarlos a mano.

### Formato antes de cada commit

El CI revisa el formato y las reglas; si algo no cumple, el PR sale en rojo. Antes de `git commit`:

```bash
cd backend && ruff format . && ruff check . --fix && cd ..
cd frontend && npm run format && npm run lint && cd ..
```

La lista completa de lo que corre el CI (pruebas, migraciones, auditoría de dependencias) está en `CLAUDE.md` y en el README.

`ruff` se instala con `pip install -r requirements-dev.txt`. Los finales de línea son LF en todos los sistemas (`.gitattributes`); en VS Code conviene la extensión EditorConfig, que lee `.editorconfig`.

Nunca se hace push directo a `main` (el plan gratis no permite bloquearlo en repos privados, así que es un acuerdo del equipo).

## 4. Cuando ILUX pide algo nuevo

1. Crear issue con la plantilla **Reto o pedido de ILUX**.
2. Dejarlo en **Backlog** con `decisión pendiente` hasta tener claro el alcance.
3. Cuando esté claro: dividir en issues pequeños (tamaño S o M), ponerles milestone y prioridad.

## 5. Épicas y sub-issues (desde el roadmap V1)

| Nivel | Qué es | Ejemplo |
|---|---|---|
| **Épica** | Issue padre con etiqueta `épica`; una por fase del roadmap | "Épica 2 · Módulo 1: Solicitudes" |
| **Feature** | Sub-issue de la épica; tamaño S o M; un issue = una rama = un PR | "[§6.2] Buscador dinámico de materiales" |
| **Paso** | Checklist dentro del issue (criterios de aceptación) | "- [ ] Busca desde 2 letras" |

- El título lleva la sección del documento de requerimientos (`[§7.4]`) o la decisión (`[D11]`): así se encuentra en segundos cuando ILUX pregunta por un punto.
- Backend y frontend van en el mismo issue (corte vertical). Si pasa de tamaño M, se divide en dos sub-issues de la misma épica ("API" y "pantalla").
- **Terminado** = pruebas nuevas y CI en verde; permisos por perfil revisados en la capa de servicios, la API y la pantalla; cambios de datos en la bitácora; sin conexión si está dentro del alcance de D11 (si no, la pantalla avisa que requiere conexión); los cambios de estado publican su aviso en vivo (D22); nada propio de ILUX escrito en el código (D20); horas reales registradas.
- **Horas reales:** al cerrar un issue, anotar en el campo *Horas reales* del Project cuántas horas tomó. Sirve para afinar las próximas cotizaciones.
- Un bug encontrado en el camino = issue aparte con la plantilla Bug, colgado de la épica donde apareció.
- Punto de entrada y estado: `docs/PRD.md`. Requerimientos: `docs/requerimientos-v1.md`. Decisiones: `docs/decisiones.md` (D1–D31, P1–P12). Arquitectura: `docs/adr/`. Diseño: `docs/diseno/`. Cualquier cambio a una regla lo aprueba ILUX antes de programarlo.
- El repositorio es público: nada de precios, contratos ni datos personales (cédulas, firmas, listas de empleados) en issues, commits o documentos.
