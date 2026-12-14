# `.claude/rules/`: reglas por área, cargadas solo cuando hacen falta

Cada archivo es un área del código y empieza con un bloque `paths:`. Claude Code carga el archivo **solo cuando el agente lee, escribe o edita un archivo que coincide** con esos patrones. Así el contexto de cada sesión lleva únicamente las reglas del área que se está tocando, y `CLAUDE.md` se queda corto.

```markdown
---
paths:
  - "backend/src/auth/**"
  - "backend/src/**/*.controller.ts"
---
# Reglas de permisos y acceso

Historia: `docs/historia/F-001.md`.

- **Todo endpoint que devuelve datos de un recurso valida el acceso a ESE recurso**, aunque la pantalla ya lo esconda.
```

## Cómo se escribe una regla

- **Una frase por regla**, en negrita lo que no se negocia. Sin narrativa: el porqué, la medición y las alternativas descartadas van a la nota de historia que la regla cita.
- **Cita la nota** (`Historia: docs/historia/F-0xx.md`) para que quien dude pueda leer el caso completo bajo demanda.
- **Una regla vive en un solo archivo.** Si aplica a todo el proyecto, va como una línea en las convenciones de `CLAUDE.md`, no repetida en cada área.
- **Patrones de `paths:`** con la sintaxis de glob (`**` para cualquier subcarpeta). Un archivo puede estar en varias áreas; si una regla aplica a dos áreas, elige la más específica o parte el archivo.
- **Tope:** 200 líneas por archivo. `scripts/revisar-claude-md.sh` avisa al abrir sesión si alguna se pasa.

## Los dos ejemplos que trae la plantilla

| Archivo | Área (`paths:`) | Qué cubre |
|---|---|---|
| `permisos.md` | el módulo de autenticación y todos los controladores del backend | validación doble, acceso por recurso, caché de acceso. Ejemplo de regla de **dominio**: cámbiala por las de tu app |
| `varios-agentes.md` | `orca.yaml`, los scripts de worktree y secretos, los hooks y `settings.json` | cómo conviven varios agentes: un worktree por agente, un solo navegador, topes de espera, revisor obligatorio, bloqueos del harness, números de historia. Ejemplo de regla de **método**: esta sí te sirve tal cual |

## Cómo nace una regla nueva

Al cerrar un cambio (`/cerrar-cambio`), si dejó un "siempre" o un "nunca", se añade una frase aquí citando la nota de historia, **en el mismo commit**. Si el área no existe, se crea el archivo con su `paths:`. Si una decisión cambia, se corrige la frase: no se acumulan versiones contradictorias.
