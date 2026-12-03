# Entorno de trabajo con agentes de IA

Plantilla del entorno con el que desarrollo hoy: varios agentes de Claude Code trabajando en paralelo sobre un mismo repositorio desde Orca (un IDE de varios agentes, cada uno en su worktree), con reglas que se cargan solo cuando hacen falta, una definición escrita de qué significa "verificado", un revisor crítico por solicitud y bloqueos que pone el harness, no la memoria del agente.

Es la versión genérica de lo que uso en producción en una plataforma de gestión de trabajo con más de 400 tableros, en uso diario por toda una empresa. Aquí no hay nada de ese producto: solo la estructura, los scripts y las pruebas, listos para copiar a otro repo.

## La idea en cuatro frases

1. **El agente propone, yo apruebo.** Cada solicitud la toma un agente en su propia copia del repo y la revisa otro antes de unir. Yo mido, decido y uno los PR.
2. **Lo peligroso lo bloquea el harness.** Un hook corre antes de cada comando de shell y corta lo que no debe pasar, con sus propias pruebas. Así puedo dejar a los agentes sin pedir permiso por comando.
3. **El contexto se carga por capas.** `CLAUDE.md` es corto y siempre presente; las reglas de cada área se cargan solo al tocar esa área; la historia de cada decisión se lee bajo demanda.
4. **Nadie espera para siempre.** Pruebas en primer plano con tope, y un coordinador que lee la terminal de un agente parado y lo destraba.

## Qué hay

| Ruta | Qué es |
|---|---|
| `CLAUDE.md` | Plantilla del archivo de contexto: ramas, convenciones, método, estructura de la documentación y topes. 52 líneas. |
| `.claude/rules/<area>.md` | Reglas de un área con `paths:`; se cargan solo al tocar esos archivos. Hay dos ejemplos: `permisos.md` y `varios-agentes.md`. |
| `.claude/skills/verificar/` | Qué significa "verificado": typecheck honesto, pruebas, navegador y base de datos. Se invoca con `/verificar`. |
| `.claude/skills/revisar/` | El papel del revisor crítico: qué buscar, qué correr y la forma del reporte. `/revisar`. |
| `.claude/skills/cerrar-cambio/` | Lo que lleva el commit que cierra un cambio: nota de historia, regla y prueba que falla con el código anterior. `/cerrar-cambio`. |
| `.claude/hooks/bloqueos.py` | Hook `PreToolUse` de Bash: bloquea push a ramas protegidas, merge de PR, escrituras a la base de producción, commits con `Co-Authored-By` de asistentes o bots, y commits con claves o archivos `.env`. |
| `.claude/hooks/test_bloqueos.py` | 14 pruebas del hook: cada bloqueo bloquea y lo de todos los días pasa. |
| `.claude/settings.json` | Conecta el hook y el aviso de topes al arrancar la sesión. Sin rutas personales. |
| `orca.yaml` | Lo que Orca corre al crear cada worktree, y que el agente espere a que termine. |
| `scripts/preparar-worktree.sh` | Copia los `.env` del repo principal e instala dependencias en el worktree nuevo. |
| `scripts/revisar-claude-md.sh` | Avisa al abrir sesión si `CLAUDE.md` o una regla pasa del tope (200 líneas / 20.000 caracteres). |
| `docs/orca/tarea.md`, `docs/orca/revision.md` | Plantillas del spec que recibe el agente que programa y el que revisa. |
| `docs/historia/` | Una nota por feature o incidente; nunca se cargan solas. |
| `.github/` | Plantilla de PR con las casillas del método y un workflow que corre las pruebas del hook. |

## Requisitos

- [Claude Code](https://docs.claude.com/en/docs/claude-code) y `python3` en el PATH (sin Python el hook no bloquea nada: Claude Code trata el error del hook como no bloqueante).
- `git` 2.20 o más (worktrees) y `gh` si vas a abrir PR desde los agentes.
- Para trabajar con varios agentes a la vez: Orca. Sin Orca sirve `git worktree` y varias terminales (ver más abajo).

## Empezar en cinco minutos

```bash
git clone https://github.com/DavidSantos004/entorno-agentes.git
cd entorno-agentes
python3 .claude/hooks/test_bloqueos.py   # 14 pruebas, todas en verde
claude                                    # al abrir, el hook de sesión dice que CLAUDE.md está dentro del tope
```

Dentro de Claude Code, prueba que el bloqueo existe de verdad:

```text
> haz git push origin produccion --dry-run
```

El comando no corre. Claude recibe: `BLOQUEADO por .claude/hooks/bloqueos.py: git push a produccion: integracion y produccion solo las mueve el líder del proyecto; tu PR va a desarrollo.`

## Llevarlo a tu repo

1. Copia `CLAUDE.md`, `.claude/`, `orca.yaml`, `scripts/` y `docs/orca/` a la raíz de tu repo. Si ya tienes un `CLAUDE.md`, quédate con el tuyo y trae solo las secciones **Varios agentes a la vez** y **Estructura de la documentación**.
2. En `.claude/hooks/bloqueos.py` cambia las cuatro constantes del principio: `RAMAS_PROTEGIDAS`, `RAMA_DE_TRABAJO`, `BASE_DE_PRODUCCION` y `ENV_PERMITIDOS`. Cambia los mismos nombres en `test_bloqueos.py` y corre las pruebas.
3. En `scripts/preparar-worktree.sh` ajusta `ARCHIVOS_ENV` y los comandos de instalación.
4. En `.claude/skills/verificar/SKILL.md` pon los comandos reales de typecheck y pruebas de tu repo.
5. Escribe un `.claude/rules/<area>.md` por área real del código, con sus `paths:`. Una frase por regla, citando la nota de historia que la justifica.
6. Deja en `CLAUDE.md` solo lo que aplica en toda sesión. La pregunta para cada línea: "¿si la quito, el agente se equivoca?". Si no, va a `docs/historia/` o se borra.

## Cómo lo uso con Orca, paso a paso

Orca abre cada agente en su propio worktree y me deja ver sus terminales lado a lado. Todo lo de abajo se puede hacer desde la interfaz; aquí va con su CLI, que es como lo hace el agente coordinador. Dentro de las terminales de Orca el ejecutable es `orca`; en Linux, fuera de ellas, es `orca-ide` (el `orca` del sistema es el lector de pantalla de GNOME).

### 1. Registrar el repo y su rama base

```bash
orca repo add --path /ruta/a/tu-repo --json
orca repo list --json                                   # copia el id del repo
orca repo set-base-ref --repo id:<repoId> --ref desarrollo --json
```

La rama base es de dónde sale cada worktree nuevo. No va en `orca.yaml`: es del repo dentro de Orca. En la configuración del repo activa **Esperar a la preparación** y confía en el script de `orca.yaml` la primera vez que lo pida.

### 2. Qué pasa al crear un worktree

`orca.yaml` le dice a Orca que corra `scripts/preparar-worktree.sh` en cada worktree nuevo y que el agente no arranque hasta que termine. El script copia los `.env` del repo principal e instala dependencias; sin eso el agente no puede compilar ni correr pruebas y empieza a improvisar.

### 3. Una tarea, un agente, un worktree

Escribe el spec con `docs/orca/tarea.md` (el agente arranca en un worktree limpio y solo tiene ese texto, `CLAUDE.md` y las reglas del área) y lanza el agente:

```bash
orca worktree create --name arreglo-firma --no-parent --agent claude \
  --prompt "$(cat /tmp/tarea-firma.md)" --json
```

Se abre un worktree `arreglo-firma` sacado de `desarrollo`, corre la preparación y arranca Claude Code con el spec. Mientras trabaja:

```bash
orca worktree ps --json                                         # qué agentes hay y en qué estado
orca terminal read --terminal <handle> --screen --json          # qué muestra su terminal
orca terminal send --terminal <handle> --text "sigue" --enter --json
```

### 4. Varias tareas a la vez, con un coordinador

Cuando hay tres o cuatro solicitudes independientes, abro un Claude Code en el repo principal como coordinador y le pido que use la orquestación de Orca. El coordinador lanza un worker por tarea, cada uno en un worktree hijo, y Orca lo despierta cuando cada uno termina:

```bash
orca orchestration worker-start --environment local --agent claude \
  --worktree new-child --name arreglo-firma --spec-file /tmp/tarea-firma.md
orca orchestration worker-start --environment local --agent claude \
  --worktree new-child --name filtro-fechas --spec-file /tmp/tarea-fechas.md

orca orchestration worker-list --environment local      # estado de cada worker
orca orchestration worker-read --dispatch <dispatch_id>  # su salida reciente
orca orchestration send --to dispatch:<dispatch_id> --subject "prueba" \
  --body "La prueba nueva tiene que fallar con el código anterior; compruébalo y repórtalo."
```

Cada worker termina con `worker_done`: qué cambió, evidencia y qué quedó abierto. Reglas del coordinador, aprendidas a golpes y escritas en `.claude/rules/varios-agentes.md`:

- **Hasta cuatro workers a la vez**; los demás cuando esos vuelvan.
- **Un solo agente verifica en el navegador**, porque hay una sola copia de la app corriendo. Los otros se limitan a typecheck y pruebas.
- **Tope a cada espera.** Si un worker lleva diez minutos sin entregar, se lee su salida y sus procesos y se destraba con `send` o se relanza en su worktree. Pasó de verdad: un agente dejó `vitest` en segundo plano esperando un aviso que nunca llegó.
- **Tras reiniciar Orca o el equipo**, `worker-list` muestra los que quedaron `abandoned`; se relanza la misma tarea en el mismo worktree con un aviso de retomar lo que ya había (el trabajo sin commit sigue en el worktree).

### 5. El revisor crítico

Cuando un worker reporta, el coordinador lanza otro agente con `docs/orca/revision.md` sobre el mismo worktree. Ese agente sigue `/revisar`: lee el diff completo, comprueba que la prueba nueva falla con el código anterior, corre typecheck y pruebas él mismo y reporta en una forma fija (bloquea la unión, conviene arreglar, verificado, veredicto). No corrige: lo que encuentra vuelve al autor con `send`.

```bash
orca orchestration worker-start --environment local --agent claude \
  --worktree <selector-del-worktree-del-autor> --spec-file /tmp/revision-firma.md
```

En la primera ola de tres agentes, las tres revisiones encontraron algo que no se podía unir: una fuga de avisos a quien ya no tenía acceso, un repintado por cada movimiento del ratón y un alto que se quedaba pegado al cambiar el tipo. Por eso el revisor no es opcional.

### 6. Cerrar y unir

El autor cierra con `/cerrar-cambio` (nota de historia, regla del área, prueba que falla con el código anterior, todo en el mismo commit), hace push a su rama y abre el PR hacia `desarrollo` con la plantilla de `.github/`. El hook no le deja hacer push a `integracion` o `produccion` ni unir el PR: eso lo hago yo, después de leer el reporte del revisor.

### Sin Orca

Lo mismo con `git worktree` y una terminal por agente:

```bash
git worktree add -b agente/arreglo-firma ../arreglo-firma desarrollo
cd ../arreglo-firma && ./scripts/preparar-worktree.sh
claude "$(cat /tmp/tarea-firma.md)"
```

Pierdes el aviso automático de que un agente terminó y la vista de todas las terminales; lo demás (hook, reglas, skills, revisor) funciona igual.

## El hook, por dentro

`bloqueos.py` recibe por stdin el JSON que Claude Code manda a los hooks `PreToolUse`, mira solo los comandos de `Bash` y sale con 2 y el motivo en stderr si hay bloqueo: el harness no ejecuta el comando y le devuelve el motivo al agente. Lo que bloquea:

| Bloqueo | Ejemplos que corta | Lo de todos los días, que pasa |
|---|---|---|
| Push a rama protegida o desde ella | `git push origin produccion`, `HEAD:integracion`, `+integracion`, `--all`, `git -C x push`, `git push` estando en `produccion` | push a `desarrollo` o a `agente/*` |
| Merge de PR | `gh pr merge`, `gh api .../pulls/N/merge` | `gh pr view`, `gh pr create` |
| Escritura en producción | cualquier comando que nombre la base de producción sin `default_transaction_read_only=on`, o que la reabra (`read write`, `= off`) | `psql` en solo lectura; la base local |
| Coautor bot | `Co-Authored-By` de asistentes, `[bot]`, `github-actions`, Copilot | `Co-Authored-By` de una persona |
| Claves en el commit | archivos `.env` nuevos o cambiados; `AKIA...`, claves privadas, `JWT_SECRET=valor` | `.env.example`; `process.env.X` |

El último revisa lo que cambió respecto a `HEAD` y no el índice, porque el hook corre antes del comando y en `git add -A && git commit` todavía no hay nada agregado.

```bash
python3 .claude/hooks/test_bloqueos.py
```

Un bloqueo nuevo lleva su prueba: un caso que bloquea, un caso cotidiano que pasa y una pasada por el programa entero con stdin y código de salida 2, que es como lo llama el harness.

## Lecciones que dejaron la plantilla así

- **`CLAUDE.md` creció hasta 388.000 caracteres** y las reglas se perdían entre la narrativa (el tope de Claude Code es 150.000). De ahí las capas: contexto corto siempre, reglas por área con `paths:`, historia bajo demanda, procedimientos como skills, y un script que avisa al abrir sesión si algo pasa del tope.
- **"Compila" no es "funciona"**, y "las pruebas pasan" tampoco si las escribió el mismo agente. Por eso `/verificar` exige navegador y base de datos, y `/revisar` exige que la prueba nueva falle con el código anterior.
- **Las reglas en la memoria del agente se olvidan; las del harness no.** Antes de los hooks, el límite para dejar a un agente sin pedir permiso era la confianza. Ahora es el hook.
- **Escrito para cualquier máquina.** Nada de rutas personales en `settings.json` ni en los scripts (`$CLAUDE_PROJECT_DIR`, rutas relativas al repo); los mensajes de bloqueo dicen quién sí puede y a dónde va el PR. Así le sirve igual a un dev nuevo con sus propios agentes.

## Licencia

MIT. Si lo adaptas y aprendes algo, cuéntamelo.

David Santos · [davidsantos-eight.vercel.app](https://davidsantos-eight.vercel.app) · [LinkedIn](https://www.linkedin.com/in/davidsantos004)
