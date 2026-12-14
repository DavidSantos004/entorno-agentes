# `.github/`: la plantilla de PR y lo que corre en GitHub

## `pull_request_template.md`

Cada PR nace con las casillas del método, para que el autor (persona o agente) deje por escrito lo que hizo y el revisor sepa qué comprobar:

- **Qué cambia**, para quien usa la app.
- **Cómo se probó**: typecheck sin caché y pruebas en primer plano; la prueba nueva que falla con el código anterior; el navegador como lo usaría una persona; la revisión crítica de otro agente con su veredicto.
- **Capturas**, solo de datos de prueba: nunca datos reales, nombres o correos de personas, ni claves.
- **Historia**: la nota (con el número de `scripts/numero-de-historia.py`), su fila en el índice, y la regla del área si dejó una.
- **Reglas críticas**: nada falla en silencio, nada se borra sin vuelta atrás, lo que funciona en producción no se rediseña, sin claves ni archivos `.env` (`./scripts/revisar-secretos.sh --staged`), commits sin coautor ni mención de asistentes.

Adaptar: la lista de reglas críticas con las de tu dominio (en un proyecto real son una docena: papelera, permisos, historial, rendimiento...).

## `workflows/pruebas.yml`

Corre en cada PR y en cada push a `main`. No usa secretos ni toca ninguna base, así que corre igual desde un fork. Cuatro trabajos:

| Trabajo | Qué corre | Qué comprueba |
|---|---|---|
| `hooks-y-topes` | `test_bloqueos.py`, `test_numero_historia.py`, `revisar-claude-md.sh` | los hooks bloquean lo que deben y dejan pasar lo cotidiano; `CLAUDE.md` y las reglas están dentro del tope |
| `secretos` | `revisar-secretos.sh` | no hay claves, archivos `.env` ni contraseñas con correo real en nada de lo que sigue git |
| `historia` (solo en PR) | `numero-de-historia.py --revisar origin/<base>` | ninguna nota de historia nueva repite un número de la rama base |

En tu repo, añade aquí los trabajos de typecheck y pruebas de la app (uno por paquete, con la misma versión de Node que los Dockerfiles). La idea es que el workflow pida **lo mismo** que la plantilla de PR y que `/verificar`: si en GitHub sale en rojo, se arregla antes de pedir revisión.
