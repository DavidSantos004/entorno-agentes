"""Hook PreToolUse: una nota de historia nueva no puede repetir un número de otra rama.

Se dispara al escribir `docs/historia/F-0xx.md` con Write, o al crearla desde Bash
(redirección, tee, cp, mv, git mv). Si el archivo ya existe en la copia de trabajo
no hace nada (es editar una nota). Si es nuevo, mira todas las ramas locales y de
origin con `scripts/numero-de-historia.py`; si el número ya lo usa otra rama, lo
bloquea y dice cuál es el siguiente libre. Sin git o sin el guion, deja pasar.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys

CREA = re.compile(r'>|\btee\b|\bcp\b|\bmv\b|\bgit\s+mv\b')
RUTA = re.compile(r'[^\s;&|<>\'"]*docs/historia/F-\d+[a-z]?\.md')


def guion(raiz):
    ruta = os.path.join(raiz, 'scripts', 'numero-de-historia.py')
    if not os.path.exists(ruta):
        return None
    spec = importlib.util.spec_from_file_location('numero_de_historia', ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def rutas_nuevas(datos):
    herramienta = datos.get('tool_name')
    entrada = datos.get('tool_input') or {}
    cwd = datos.get('cwd') or '.'
    if herramienta == 'Write':
        r = entrada.get('file_path') or ''
        return [r] if re.search(r'docs/historia/F-\d+[a-z]?\.md$', r) else []
    if herramienta == 'Bash':
        comando = entrada.get('command') or ''
        if not CREA.search(comando):
            return []
        # Las que ya existen (el origen de un mv, una nota que se edita) pasan solas en `motivo`.
        return [m if os.path.isabs(m) else os.path.join(cwd, m) for m in RUTA.findall(comando)]
    return []


def motivo(ruta, traer=True):
    carpeta = os.path.dirname(os.path.abspath(ruta))
    if os.path.exists(ruta) or not os.path.isdir(carpeta):
        return None
    nombre = os.path.basename(ruta)
    try:
        raiz = subprocess.run(['git', 'rev-parse', '--show-toplevel'], cwd=carpeta, capture_output=True, text=True).stdout.strip()
        mod = guion(raiz) if raiz else None
    except Exception:
        return None
    if not mod:
        return None
    if traer:
        mod.traer(raiz)
    locales = mod.notas_locales(raiz)
    de_otras = mod.usadas(raiz)
    rama = mod.choque(nombre, locales, de_otras)
    if not rama:
        return None
    libre = mod.siguiente(locales, de_otras)
    return (f'{nombre[:-3]} ya lo usa la rama {rama}: dos notas con el mismo número chocan al unir. '
            f'El siguiente número libre es {libre}: escriba docs/historia/{libre}.md y use ese número '
            'en la fila de docs/historia/README.md, las reglas y los comentarios.')


def main():
    try:
        datos = json.load(sys.stdin)
    except Exception:
        return 0
    for ruta in rutas_nuevas(datos):
        try:
            m = motivo(ruta)
        except Exception:
            m = None
        if m:
            print(f'Bloqueado por .claude/hooks/numero_historia.py: {m}', file=sys.stderr)
            return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
