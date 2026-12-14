#!/usr/bin/env python3
"""Número de la próxima nota de historia, mirando TODAS las ramas.

Dos personas (o dos agentes) que trabajan en ramas distintas ven solo su copia
de `docs/historia/` y toman el mismo número; al unir, las dos notas chocan (nos
pasó de verdad). Este guion mira la carpeta en la rama actual, en todas las ramas
locales y en todas las de origin (después de un fetch), y da el siguiente libre.

Uso:
  python3 scripts/numero-de-historia.py                 -> imprime el siguiente libre, p. ej. F-012
  python3 scripts/numero-de-historia.py --revisar BASE  -> para el PR: falla si una nota que el PR
                                                           agrega ya existe en BASE con otro texto
Lo usa también el hook `.claude/hooks/numero_historia.py`.
"""
import os
import re
import subprocess
import sys

CARPETA = 'docs/historia/'
NOTA = re.compile(r'^F-(\d+)([a-z]?)\.md$')


def git(*args, cwd='.', timeout=20):
    r = subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return r.stdout if r.returncode == 0 else ''


def raiz(cwd='.'):
    return git('rev-parse', '--show-toplevel', cwd=cwd).strip() or None


def traer(cwd='.'):
    """Fetch corto para ver lo que otros ya subieron. Sin red sigue con lo que hay."""
    try:
        subprocess.run(['git', 'fetch', 'origin', '--quiet', '--prune'], cwd=cwd,
                       capture_output=True, timeout=10)
        return True
    except Exception:
        return False


def rama_actual(cwd='.'):
    return git('rev-parse', '--abbrev-ref', 'HEAD', cwd=cwd).strip()


def otras_ramas(cwd='.'):
    """Ramas locales y de origin, menos la actual y su copia en origin."""
    actual = rama_actual(cwd)
    propias = {f'refs/heads/{actual}', f'refs/remotes/origin/{actual}', 'refs/remotes/origin/HEAD'}
    refs = git('for-each-ref', '--format=%(refname)', 'refs/heads', 'refs/remotes/origin', cwd=cwd).split()
    return [r for r in refs if r not in propias]


def notas_en(ref, cwd='.'):
    salida = git('ls-tree', '--name-only', ref, CARPETA, cwd=cwd)
    return {os.path.basename(l) for l in salida.splitlines() if NOTA.match(os.path.basename(l))}


def notas_locales(cwd='.'):
    d = os.path.join(raiz(cwd) or cwd, CARPETA)
    try:
        return {n for n in os.listdir(d) if NOTA.match(n)}
    except FileNotFoundError:
        return set()


def usadas(cwd='.'):
    """{nombre de nota: [ramas donde está]} fuera de la rama actual."""
    donde = {}
    for ref in otras_ramas(cwd):
        for n in notas_en(ref, cwd):
            donde.setdefault(n, []).append(ref.replace('refs/remotes/', '').replace('refs/heads/', ''))
    return donde


def siguiente(locales, de_otras):
    numeros = [int(NOTA.match(n).group(1)) for n in set(locales) | set(de_otras)]
    return f'F-{(max(numeros) if numeros else 0) + 1:03d}'


def choque(nombre, locales, de_otras):
    """Rama donde ya existe esta nota, o None si el número está libre.

    Una ampliación (F-0xxb) choca solo con otra F-0xxb igual; un número nuevo
    (F-0xx) choca con cualquier nota de ese número en otra rama."""
    m = NOTA.match(nombre)
    if not m or nombre in locales:
        return None
    if nombre in de_otras:
        return de_otras[nombre][0]
    if not m.group(2):
        for n, ramas in de_otras.items():
            if NOTA.match(n).group(1) == m.group(1):
                return ramas[0]
    return None


def revisar_pr(base, cwd='.'):
    """Notas que el PR agrega y ya existen en BASE con otro contenido."""
    agregadas = git('diff', '--name-only', '--diff-filter=A', f'{base}...HEAD', '--', CARPETA, cwd=cwd).split()
    malas = []
    for ruta in agregadas:
        if not NOTA.match(os.path.basename(ruta)):
            continue
        en_base = git('show', f'{base}:{ruta}', cwd=cwd)
        if en_base and en_base != git('show', f'HEAD:{ruta}', cwd=cwd):
            malas.append(os.path.basename(ruta))
    return malas


def main(argv):
    cwd = raiz() or '.'
    if len(argv) >= 2 and argv[0] == '--revisar':
        malas = revisar_pr(argv[1], cwd)
        if malas:
            libres = siguiente(notas_en('HEAD', cwd) | notas_en(argv[1], cwd), {})
            print(f'Estas notas ya existen en {argv[1]} con otro contenido: {", ".join(malas)}. '
                  f'Renombre la suya al siguiente número libre ({libres} en adelante) y cambie su fila '
                  'en docs/historia/README.md y las referencias.', file=sys.stderr)
            return 1
        print('Ninguna nota de historia repite un número de la rama base.')
        return 0
    traer(cwd)
    print(siguiente(notas_locales(cwd), usadas(cwd)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
