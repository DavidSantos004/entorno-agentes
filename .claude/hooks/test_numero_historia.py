"""Pruebas del número de las notas de historia: el caso real de dos notas con el mismo número en dos ramas.

Corren con: python3 .claude/hooks/test_numero_historia.py
Arman un repositorio de juguete con dos ramas: desarrollo con F-001 a F-003, y la rama de
otra persona que ya agregó F-004. Desde desarrollo, escribir F-004 se bloquea y dice F-005.
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(AQUI))
HOOK = os.path.join(AQUI, 'numero_historia.py')
GUION = os.path.join(REPO, 'scripts', 'numero-de-historia.py')

spec = importlib.util.spec_from_file_location('numero_historia', HOOK)
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)


def git(d, *a):
    subprocess.run(['git', *a], cwd=d, check=True, capture_output=True)


def escribir(d, ruta, texto):
    p = os.path.join(d, ruta)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w') as f:
        f.write(texto)


def repo_de_juguete():
    d = tempfile.mkdtemp()
    git(d, 'init', '-q', '-b', 'desarrollo')
    git(d, 'config', 'user.email', 'dev@local.test')
    git(d, 'config', 'user.name', 'Prueba')
    os.makedirs(os.path.join(d, 'scripts'))
    with open(GUION) as f:
        escribir(d, 'scripts/numero-de-historia.py', f.read())
    for n in (1, 2, 3):
        escribir(d, f'docs/historia/F-00{n}.md', f'# F-00{n}\n')
    git(d, 'add', '-A')
    git(d, 'commit', '-q', '-m', 'base')
    git(d, 'checkout', '-q', '-b', 'otra-persona')
    escribir(d, 'docs/historia/F-004.md', '# F-004 buscador\n')
    escribir(d, 'docs/historia/F-002b.md', '# F-002b\n')
    git(d, 'add', '-A')
    git(d, 'commit', '-q', '-m', 'nota de otra persona')
    git(d, 'checkout', '-q', 'desarrollo')
    return d


def correr(d, datos):
    datos = {'cwd': d, **datos}
    return subprocess.run([sys.executable, HOOK], input=json.dumps(datos), capture_output=True, text=True)


class NumeroDeHistoria(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = repo_de_juguete()

    def nota(self, nombre):
        return os.path.join(self.d, 'docs', 'historia', nombre)

    def test_un_numero_que_ya_usa_otra_rama_se_bloquea_y_dice_el_siguiente(self):
        m = hook.motivo(self.nota('F-004.md'), traer=False)
        self.assertIn('otra-persona', m)
        self.assertIn('F-005', m)

    def test_el_siguiente_libre_pasa(self):
        self.assertIsNone(hook.motivo(self.nota('F-005.md'), traer=False))

    def test_editar_una_nota_que_ya_existe_pasa(self):
        self.assertIsNone(hook.motivo(self.nota('F-002.md'), traer=False))

    def test_ampliacion_libre_pasa_y_repetida_se_bloquea(self):
        self.assertIsNone(hook.motivo(self.nota('F-003b.md'), traer=False))
        self.assertIn('otra-persona', hook.motivo(self.nota('F-002b.md'), traer=False))

    def test_la_misma_rama_en_origin_no_cuenta_como_otra(self):
        git(self.d, 'checkout', '-q', 'otra-persona')
        try:
            self.assertIsNone(hook.motivo(self.nota('F-006.md'), traer=False))
        finally:
            git(self.d, 'checkout', '-q', 'desarrollo')

    def test_por_el_harness_write_y_bash_salen_con_codigo_2(self):
        r = correr(self.d, {'tool_name': 'Write', 'tool_input': {'file_path': self.nota('F-004.md'), 'content': 'x'}})
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn('F-005', r.stderr)
        for c in ['cat > docs/historia/F-004.md <<EOF\nx\nEOF', 'git mv docs/historia/F-003.md docs/historia/F-004.md',
                  'echo x | tee docs/historia/F-004.md']:
            r = correr(self.d, {'tool_name': 'Bash', 'tool_input': {'command': c}})
            self.assertEqual(r.returncode, 2, c)

    def test_lo_de_todos_los_dias_pasa(self):
        for datos in [
            {'tool_name': 'Write', 'tool_input': {'file_path': self.nota('F-005.md'), 'content': 'x'}},
            {'tool_name': 'Write', 'tool_input': {'file_path': os.path.join(self.d, 'docs', 'otra.md'), 'content': 'x'}},
            {'tool_name': 'Bash', 'tool_input': {'command': 'grep -n F-004 docs/historia/F-004.md'}},
            {'tool_name': 'Bash', 'tool_input': {'command': 'cat docs/historia/F-002.md > /tmp/x'}},
            {'tool_name': 'Edit', 'tool_input': {'file_path': self.nota('F-004.md')}},
        ]:
            r = correr(self.d, datos)
            self.assertEqual(r.returncode, 0, (datos, r.stderr))

    def test_el_guion_da_el_siguiente_mirando_todas_las_ramas(self):
        r = subprocess.run([sys.executable, 'scripts/numero-de-historia.py'], cwd=self.d, capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), 'F-005')

    def test_en_el_pr_una_nota_repetida_con_otro_texto_falla(self):
        d = repo_de_juguete()
        git(d, 'checkout', '-q', '-b', 'mia')
        escribir(d, 'docs/historia/F-004.md', '# F-004 fechas\n')
        git(d, 'add', '-A')
        git(d, 'commit', '-q', '-m', 'mi nota')
        git(d, 'checkout', '-q', 'desarrollo')
        git(d, 'merge', '-q', 'mia')
        git(d, 'checkout', '-q', 'otra-persona')
        r = subprocess.run([sys.executable, 'scripts/numero-de-historia.py', '--revisar', 'desarrollo'], cwd=d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn('F-004.md', r.stderr)
        git(d, 'checkout', '-q', 'mia')
        r = subprocess.run([sys.executable, 'scripts/numero-de-historia.py', '--revisar', 'desarrollo'], cwd=d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
