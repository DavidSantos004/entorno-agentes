# `.claude/hooks/`: lo que el harness no deja pasar

Un hook es un programa que Claude Code corre antes (o después) de una acción. Recibe por stdin un JSON con la herramienta y sus argumentos, y si sale con código **2** la acción no se ejecuta y lo que escribió en stderr se le devuelve al agente como motivo. Es la única forma de que una regla se cumpla **sin depender de que el agente la recuerde**: las instrucciones de `CLAUDE.md` se siguen casi siempre; un hook, siempre.

Hay dos hooks, cada uno con sus pruebas:

| Hook | Evento | Qué bloquea | Pruebas |
|---|---|---|---|
| `bloqueos.py` | `PreToolUse` de `Bash` | push a ramas protegidas, merge de PR, escritura en producción, commits con coautor o mención de asistente, commits con claves | `test_bloqueos.py` (16) |
| `numero_historia.py` | `PreToolUse` de `Write` y `Bash` | crear una nota de historia con un número que ya usa otra rama | `test_numero_historia.py` (9) |

```bash
python3 .claude/hooks/test_bloqueos.py
python3 .claude/hooks/test_numero_historia.py
```

Las pruebas corren también en GitHub (`.github/workflows/pruebas.yml`).

## `bloqueos.py`

### Cómo lee el comando

Una línea de shell puede traer varios comandos (`cd x && git push origin main; echo ok`). El hook la parte por `&&`, `||`, `;`, `|` y saltos de línea, separa cada trozo en palabras con `shlex`, quita las asignaciones de entorno del principio (`PGOPTIONS=... psql`) y mira cada comando por separado. Para `git` entiende `-C <ruta>` (el repo donde corre) y salta las demás opciones hasta llegar al subcomando.

### Los cinco bloqueos

**1. Push a una rama protegida, o desde ella.** Constantes `RAMAS_PROTEGIDAS` y `RAMA_DE_TRABAJO`. Corta `git push origin produccion`, `HEAD:integracion`, `+integracion` (forzado), `refs/heads/produccion`, `--all` y `--mirror` (suben todo), y un `git push` sin argumentos cuando la rama actual es protegida (lo mira con `git branch --show-current` en la ruta de `-C` o en el `cwd` que manda el harness). Pasa el push a la rama de trabajo y a ramas `agente/*`. El mensaje dice quién sí puede y a dónde va el PR.

**2. Merge de PR.** `gh pr merge` con cualquier opción, y `gh api` contra `/pulls/N/merge`. Pasa `gh pr view`, `gh pr create`, `gh pr list`. Unir es decisión de la persona que lidera el proyecto, después de leer al revisor.

**3. Escritura en la base de producción.** Constante `BASE_DE_PRODUCCION`: una expresión regular con el host de producción. Cualquier comando que lo nombre tiene que llevar `default_transaction_read_only=on` (normalmente en `PGOPTIONS`) y no puede volver a abrir la escritura (`read write`, `= off`, `set session characteristics ... read write`). La base local pasa sin condiciones. Es la regla que permite dejar a un agente mirar producción para medir sin que pueda tocarla.

**4. Autoría del commit.** Dos comprobaciones sobre el mensaje (lo que va en `-m`, en `-F archivo` y en el heredoc de la misma línea):
- `Co-Authored-By` de un asistente o un bot (`COAUTOR_BOT`): Claude, Anthropic, Copilot, Codex, Gemini, Cursor, `[bot]`, `github-actions`, etc. Pasa el coautor que es una persona.
- Mención del asistente en el mensaje (`MENCION_AL_ASISTENTE`): "lo arregló Claude", "generado con Copilot". Las rutas del repo (`.claude/rules/x.md`, `CLAUDE.md`) se limpian antes de buscar, así que nombrarlas no bloquea. Si tu equipo no quiere esta regla, `MENCION_AL_ASISTENTE = None`.

**5. Claves en el commit.** Antes de cada `git commit` revisa **lo que cambió respecto a `HEAD` más los archivos sin seguimiento**, no el índice: el hook corre antes del comando y en `git add -A && git commit` todavía no hay nada agregado. Bloquea:
- archivos `.env` o `.env.*` que no estén en `ENV_PERMITIDOS` ni terminen en `.example`;
- una línea que parezca clave escrita (`CLAVE`: llaves de AWS `AKIA...`, llaves privadas, `JWT_SECRET=valor`, `API_KEY: valor`, `DATABASE_URL=...`), salvo que la línea lea del entorno (`${X}`, `process.env.X`, `os.environ`, `getenv`, `configService`);
- una contraseña escrita entre comillas (`password: "..."`, `const PASSWORD = '...'`) en un archivo que además nombra un correo que **no** es de un dominio de prueba (`@local.test`, `@example.com`, `@ejemplo.*`...). Casi siempre es una cuenta real. Los archivos `.spec`, `.test` y `package-lock.json` no se revisan en esta parte.

Nunca muestra el valor encontrado: dice archivo y línea. Los mismos patrones están en `scripts/revisar-secretos.sh`, que los aplica a todo lo que ya sigue git (lo que entró antes del hook o desde otra máquina) y corre en CI.

### Qué pasa con lo que no es un comando de shell

Si la herramienta no es `Bash`, o la entrada no es JSON, sale con 0: no bloquea nada. La prueba `Entrada` lo comprueba.

### Cómo añadir un bloqueo

1. Escribe primero la prueba en `test_bloqueos.py`: un caso que debe bloquear, un caso cotidiano parecido que debe pasar, y una pasada por el programa entero (`correr(...)`, que manda el JSON por stdin y mira el código de salida 2), que es como lo llama el harness.
2. Añade la comprobación en `motivo()` o en el `motivo_*` que toque, con un mensaje que diga **qué** se bloqueó y **qué hacer en su lugar**.
3. Corre las pruebas y anota el bloqueo en la tabla del README principal y en `.claude/rules/varios-agentes.md`.

## `numero_historia.py`

**El problema.** Dos personas (o dos agentes) en ramas distintas ven solo su copia de `docs/historia/`, toman el mismo número para su nota, y al unir las dos notas chocan (`docs/historia/F-003.md`).

**Qué hace.** Se dispara cuando se va a crear `docs/historia/F-0xx.md`: con la herramienta `Write`, o con un comando de shell que lo cree (`>`, `tee`, `cp`, `mv`, `git mv`). Si el archivo ya existe en la copia de trabajo no hace nada (es editar una nota). Si es nuevo, carga `scripts/numero-de-historia.py`, hace un fetch corto, mira la carpeta en todas las ramas locales y de origin, y si el número ya lo usa otra rama **bloquea y dice cuál es el siguiente libre**. Una ampliación (`F-0xxb`) choca solo con otra `F-0xxb`; un número nuevo choca con cualquier nota de ese número.

**Qué deja pasar.** Editar una nota que ya existe, leerla (`cat`, `grep`), escribir cualquier otro archivo, y todo cuando no hay git o no está el guion (sin red sigue con lo que tiene).

**Las pruebas** arman un repositorio de juguete con dos ramas (una con `F-001` a `F-003`, otra que ya agregó `F-004` y `F-002b`) y comprueban desde la primera: `F-004` se bloquea y propone `F-005`; `F-005` pasa; `F-003b` pasa y `F-002b` se bloquea; la misma rama vista desde origin no cuenta como otra; por el harness, `Write` y los tres comandos de shell salen con 2; y `--revisar` falla en el PR cuando una nota nueva ya existe en la base con otro contenido.
