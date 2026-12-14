# `scripts/`: lo que corre el harness, Orca y CI

Cuatro guiones, sin rutas personales, pensados para correr igual en cualquier máquina y en cualquier worktree.

| Guion | Quién lo corre | Qué hace |
|---|---|---|
| `preparar-worktree.sh` | Orca al crear un worktree (`orca.yaml`), o tú a mano | copia los `.env` del repo principal e instala dependencias |
| `revisar-claude-md.sh` | el hook `SessionStart` y CI | avisa si `CLAUDE.md` o una regla pasa del tope |
| `revisar-secretos.sh` | CI en cada push y PR; tú con `--staged` antes de un commit | busca claves, archivos `.env` y contraseñas con correo real |
| `numero-de-historia.py` | tú al escribir una nota; el hook `numero_historia.py`; CI con `--revisar` | el siguiente número libre de nota de historia mirando todas las ramas |

## `preparar-worktree.sh`

**Por qué existe.** Los `.env` no están en git y `node_modules` no se comparte entre worktrees, así que un worktree recién creado no compila ni corre pruebas, y un agente que arranca ahí empieza a improvisar.

**Qué hace.** Encuentra el repo principal (el primero de `git worktree list`), copia cada archivo de `ARCHIVOS_ENV` que exista allí y no exista aquí, e instala dependencias (`npm ci` donde haya `package-lock.json`, `prisma generate` si hay esquema). Si se corre en el repo principal, no hace nada. **No toca contenedores ni servicios**: hay una sola copia de la app corriendo y la usa un agente a la vez.

**Adaptar.** La lista `ARCHIVOS_ENV` y los comandos de instalación del final.

## `revisar-claude-md.sh`

Mide `CLAUDE.md` y cada `.claude/rules/*.md`. Si alguno pasa de `MAX_CHARS` (20.000) o `MAX_LINEAS` (200), avisa con el archivo y los números y recuerda a dónde mover lo que sobra (narrativa a `docs/historia/`, reglas a `.claude/rules/`). Siempre sale con 0: es un aviso al abrir sesión, no un bloqueo. Los topes vienen de la recomendación oficial de menos de 200 líneas por archivo.

## `revisar-secretos.sh`

**Por qué existe.** Una clave real de correo vivió meses en un `.env` de desarrollo que sí estaba en git, y tres guiones traían el correo y la contraseña en claro de una cuenta real. El hook `bloqueos.py` corta eso antes de cada commit del agente; este guion aplica los mismos patrones a **todo lo que ya sigue git** (lo que entró antes del hook, o desde una máquina sin él) y corre en GitHub en cada push y PR.

**Qué busca.** Archivos `.env*` que no estén en `PERMITIDOS`; llaves de AWS, claves escritas (`JWT_SECRET=...`, `API_KEY: ...`), llaves privadas; y una contraseña entre comillas en un archivo que nombra un correo que no es de un dominio de prueba. Salta los valores que vienen del entorno (`${X}`, `process.env.X`), las pruebas (`.spec`, `.test`), los `package-lock.json`, la documentación y los propios hooks. Dice archivo y línea, **nunca el valor**. Sale con 1 si hay hallazgos.

```bash
./scripts/revisar-secretos.sh            # todo lo que sigue git
./scripts/revisar-secretos.sh --staged   # solo lo que va en el commit
```

**Adaptar.** `PERMITIDOS`, con los mismos archivos que `ENV_PERMITIDOS` en el hook.

## `numero-de-historia.py`

**Por qué existe.** Dos ramas tomaron el mismo número de nota y chocaron al unir (`docs/historia/F-003.md`).

**Qué hace.** Hace un `git fetch` corto (sin red sigue con lo que tiene), lista las notas `F-0xx[a-z]?.md` en la rama actual, en todas las ramas locales y en todas las de origin, y da el siguiente número libre.

```bash
python3 scripts/numero-de-historia.py                    # F-012
python3 scripts/numero-de-historia.py --revisar origin/desarrollo
```

Con `--revisar BASE` (lo que corre el PR) falla con código 1 si una nota que el PR **agrega** ya existe en la base con otro contenido, y dice cuál renombrar y desde qué número.

**Lo usa también** el hook `.claude/hooks/numero_historia.py`, que lo carga como módulo para decidir si bloquea.
