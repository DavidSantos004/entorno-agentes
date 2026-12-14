# `.claude/skills/`: procedimientos que se cargan al invocarlos

Una skill es una carpeta con un `SKILL.md`: un nombre, una descripción de una línea (que es lo que el agente ve para decidir si la usa) y los pasos. Se invoca con `/<nombre>` o la carga el agente cuando la descripción encaja con lo que está haciendo. A diferencia de `CLAUDE.md`, **no ocupa contexto hasta que hace falta**, por eso aquí van los procedimientos largos.

La plantilla trae tres, que juntas son el ciclo de un cambio:

| Skill | Quién la usa | Para qué |
|---|---|---|
| `/verificar` | el autor, antes de decir "verificado" | typecheck honesto, pruebas, navegador, base de datos |
| `/revisar` | otro agente, antes de unir | revisión crítica con una forma fija de reporte |
| `/cerrar-cambio` | el autor, en el último commit | nota de historia, regla del área, prueba que falla con el código anterior |

## `/verificar`

Define qué significa "verificado", porque "compila" no es "funciona" y "las pruebas pasan" tampoco si las escribió el mismo agente contra su propio código. Pasos:

1. **Typecheck honesto** (borrando la caché incremental) y pruebas, **en primer plano y con tiempo máximo** (`timeout 600 ...`). Nunca en segundo plano esperando un aviso: un agente se quedó parado así (`docs/historia/F-002.md`).
2. **Navegador**, con las herramientas de Chrome DevTools (MCP): clics como los daría una persona, no llamadas a la API. Consola sin errores. Mirar también la pantalla del otro lado (segundo usuario, segunda pestaña) cuando hay permisos o tiempo real.
3. **Tipos incómodos** del dominio: lo que en tu app suele romperse (archivos, firmas, fórmulas).
4. **Base de datos**: comprobar con SQL que lo que dice la pantalla es lo que quedó guardado.
5. **Sin datos de prueba absurdos** (emojis, nombres de 50 caracteres): rompen pantallas que en producción se ven bien.
6. Al medir en desarrollo, React duplica efectos: contar endpoints distintos, no peticiones.

Adaptar: los comandos del paso 1 son los de tu repo.

## `/revisar`

El revisor **no corrige: reporta**, y el autor corrige. Busca lo que impediría unir, no estilo.

1. Lee el **diff completo** (`git diff desarrollo...HEAD`), no el resumen del autor, y compara lo que dice con lo que hace.
2. Busca lo que suele fallar: endpoint sin validar acceso al recurso, `catch {}` vacío, borrado sin vuelta atrás, transacción fila por fila, rediseño de algo que ya funciona en producción, pruebas que pasan solo porque las escribió el mismo agente (**comprueba que la prueba nueva falla con el código anterior**: `git stash` del código, no de la prueba), datos de prueba absurdos.
3. Corre typecheck y pruebas **tú mismo**, en primer plano y con tope.
4. Navegador solo si tienes el turno; si no, dilo.
5. Reporta con esta forma y nada más: **Bloquea la unión** (lista numerada con archivo:línea), **Conviene arreglar**, **Verificado** (qué corriste y qué viste), **Veredicto** ("se une" o "no se une hasta resolver 1 a N").

En la primera ola de tres agentes, las tres revisiones encontraron algo que no se podía unir. Por eso no es opcional.

## `/cerrar-cambio`

Todo en el **mismo commit** que cierra el trabajo; después nadie vuelve a hacerlo.

1. **Nota de historia** `docs/historia/F-0xx.md` y su fila en el índice. El número lo da `python3 scripts/numero-de-historia.py` (mira todas las ramas); `F-0xxb` si amplía una existente. Aquí va la narrativa: qué pasó, medición, decisiones, por qué.
2. **Regla**, si el cambio dejó un "siempre" o un "nunca": una frase en `.claude/rules/<area>.md` citando la nota. Si aplica a todo, como máximo una línea en `CLAUDE.md`.
3. **Prueba que falla con el código anterior**: cuál es y cómo lo comprobaste.
4. **Pendientes** a `docs/PENDIENTES.md`.
5. Si cambia una decisión cerrada, se corrige la línea y la regla afectada; no se acumulan versiones.
6. `bash scripts/revisar-claude-md.sh`: si avisa, reorganizar antes de cerrar.

## Cómo añadir una skill

Carpeta `.claude/skills/<nombre>/SKILL.md` con el frontmatter `name` y `description`. La descripción decide cuándo la carga el agente: escribe en ella la situación ("úsala cuando te toque el papel de revisor"), no un resumen de los pasos. Pasos numerados, comandos reales de tu repo, y nada que ya esté en `CLAUDE.md`.
