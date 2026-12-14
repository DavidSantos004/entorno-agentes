#!/usr/bin/env python3
"""Bloqueos del harness para los comandos de shell del agente.

Corre antes de cada comando Bash (hook PreToolUse en .claude/settings.json). Si el
comando cae en un bloqueo, sale con 2 y el motivo en stderr: el harness no lo
ejecuta y le devuelve el motivo al agente. Existe para poder trabajar con varios
agentes, y sin pedir permiso por cada comando (Modo Yolo de Orca, --dangerously-skip-
permissions), sin depender de que cada agente recuerde las reglas:

- push a una rama protegida (o desde ella), y cualquier merge de PR;
- escrituras a la base de producción: todo comando que la nombre tiene que ir con
  default_transaction_read_only=on y no puede volver a abrir la escritura;
- commits con Co-Authored-By de un asistente o un bot, o cuyo mensaje nombre al
  asistente o a su empresa (la autoría es de la persona; ver MENCION_AL_ASISTENTE);
- commits que agregan archivos .env, una clave escrita o una contraseña escrita en
  un archivo que nombra un correo real: se revisa lo que cambió respecto a HEAD,
  porque el hook corre ANTES del comando y un `git add -A && git commit` todavía
  no ha agregado nada. Mismos patrones que scripts/revisar-secretos.sh, que corre
  también en CI sobre todo el repo.

No lleva rutas personales: vale para cualquier máquina. Necesita python3 en el PATH
(sin él el harness no bloquea nada). Pruebas: python3 .claude/hooks/test_bloqueos.py
"""
import json
import os
import re
import shlex
import subprocess
import sys

# Adaptar estas constantes al repo.
RAMAS_PROTEGIDAS = {'integracion', 'produccion'}
RAMA_DE_TRABAJO = 'desarrollo'
BASE_DE_PRODUCCION = re.compile(r'rds\.amazonaws\.com|produccion\.ejemplo\.internal', re.I)
ENV_PERMITIDOS = {'frontend/.env.example', '.env.example', 'env.example'}
# Si el mensaje de un commit nombra al asistente o a su empresa, se bloquea. Pon None
# para no bloquearlo. Las rutas del repo (.claude/, CLAUDE.md) no cuentan como mención.
MENCION_AL_ASISTENTE = re.compile(r'\b(claude|anthropic|copilot|codex|chatgpt|gemini)\b', re.I)

SOLO_LECTURA = re.compile(r'default_transaction_read_only\s*=\s*on', re.I)
REABRE_ESCRITURA = re.compile(
    r'read\s+write|default_transaction_read_only\s*(=|to)\s*(off|false|0)|transaction_read_only\s*(=|to)\s*(off|false|0)', re.I)
SEPARADORES = re.compile(r'&&|\|\||;|\||\n')
COAUTOR_BOT = re.compile(
    r'co-authored-by:[^\n]*(noreply@anthropic\.com|\[bot\]|github-actions|copilot|claude|anthropic|codex|gemini|cursor|openai|'
    r'chatgpt|devin|aider|windsurf|codeium|assistant|agent)', re.I)
CLAVE = re.compile(
    r'AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|'
    r'(AWS_SECRET_ACCESS_KEY|SMTP_PASS(WORD)?|JWT_SECRET|API_KEY|DATABASE_URL)\s*[:=]\s*["\']?[A-Za-z0-9+/_.:@-]{12,}')
LECTURA_DEL_ENTORNO = re.compile(r'\$\{|process\.env|os\.environ|getenv|configService|ConfigService')
SIN_REVISAR = ('.claude/hooks/', 'docs/', 'scripts/revisar-secretos.sh')
# Contraseña escrita entre comillas (password: "...", const PASSWORD = '...') en un archivo
# que además nombra un correo que no es de un dominio de prueba: casi siempre es una cuenta real.
CONTRASENA = re.compile(r'''(pass(word|wd)?|contrase(ñ|n)a)["']?\s*[:=]\s*["'][^"'\s]{4,}["']''', re.I)
CORREO = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
CORREO_DE_PRUEBA = re.compile(r'@([A-Za-z0-9-]+\.)*(test|local|invalid|example|localhost)$|@(ejemplo|example|tudominio)\.[a-z.]+$', re.I)
SIN_CONTRASENAS = re.compile(r'\.(spec|test)\.|package-lock\.json$')


def segmentos(comando):
    """Los comandos sueltos de una línea compuesta, ya partidos en palabras."""
    for crudo in SEPARADORES.split(comando):
        try:
            palabras = shlex.split(crudo, posix=True)
        except ValueError:
            palabras = crudo.split()
        # Asignaciones de entorno delante (PGOPTIONS=... psql) no cuentan como el programa.
        while palabras and re.match(r'^[A-Za-z_][A-Za-z0-9_]*=', palabras[0]):
            palabras = palabras[1:]
        if palabras:
            yield palabras


def subcomando_git(palabras):
    """('push', [argumentos], ruta de -C) si es un git, o None."""
    if not palabras or os.path.basename(palabras[0]) != 'git':
        return None
    i, ruta = 1, None
    while i < len(palabras) and palabras[i].startswith('-'):
        if palabras[i] in ('-C', '-c') and i + 1 < len(palabras):
            if palabras[i] == '-C':
                ruta = palabras[i + 1]
            i += 2
        else:
            i += 1
    if i >= len(palabras):
        return None
    return palabras[i], palabras[i + 1:], ruta


def git(ruta, *args):
    try:
        return subprocess.run(['git', '-C', ruta or '.', *args], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return ''


def rama_actual(ruta):
    return git(ruta, 'branch', '--show-current').strip()


def es_rama_protegida(ref):
    destino = ref.lstrip('+').split(':')[-1]
    destino = re.sub(r'^refs/heads/', '', destino)
    return destino in RAMAS_PROTEGIDAS


def motivo_push(args, ruta, cwd):
    protegidas = ' y '.join(sorted(RAMAS_PROTEGIDAS))
    if any(a in ('--all', '--mirror') for a in args):
        return f'git push --all/--mirror sube también {protegidas}.'
    refs = [a for a in args if not a.startswith('-')]
    refspecs = refs[1:]  # git push <remoto> <refspec...>
    for r in refspecs:
        if es_rama_protegida(r):
            return f'git push a {r}: {protegidas} solo las mueve el líder del proyecto; tu PR va a {RAMA_DE_TRABAJO}.'
    if not refspecs:
        rama = rama_actual(ruta or cwd)
        if rama in RAMAS_PROTEGIDAS:
            return f'git push desde la rama {rama}: {protegidas} solo las mueve el líder del proyecto; tu PR va a {RAMA_DE_TRABAJO}.'
    return None


def motivo_merge_pr(palabras):
    if palabras[0] == 'gh' and len(palabras) >= 3 and palabras[1] == 'pr' and palabras[2] == 'merge':
        return 'gh pr merge: los PR los une el líder del proyecto.'
    if palabras[0] == 'gh' and len(palabras) >= 2 and palabras[1] == 'api' and any(re.search(r'/pulls/\d+/merge\b', p) for p in palabras):
        return 'Unir un PR por la API de GitHub: los PR los une el líder del proyecto.'
    return None


def mensaje_de_commit(comando, args, ruta):
    """El texto del mensaje: -m, --message, -F/--file y heredocs que haya en la línea."""
    partes = []
    i = 0
    while i < len(args):
        a = args[i]
        if a in ('-m', '--message') and i + 1 < len(args):
            partes.append(args[i + 1]); i += 2; continue
        if a.startswith('-m') and len(a) > 2:
            partes.append(a[2:]); i += 1; continue
        if a in ('-F', '--file') and i + 1 < len(args):
            try:
                with open(os.path.join(ruta or '.', args[i + 1]) if not os.path.isabs(args[i + 1]) else args[i + 1]) as f:
                    partes.append(f.read())
            except OSError:
                pass
            i += 2; continue
        i += 1
    partes.append(comando)  # heredocs y mensajes que shlex no separó
    return '\n'.join(partes)


def claves_en_cambios(ruta):
    """Archivos .env o con una clave escrita entre lo que cambió respecto a HEAD (sin mostrar valores)."""
    raiz = git(ruta, 'rev-parse', '--show-toplevel').strip()
    if not raiz:
        return []
    cambiados = set(git(ruta, 'diff', 'HEAD', '--name-only').split())
    cambiados |= set(git(ruta, 'ls-files', '--others', '--exclude-standard').split())
    hallados = []
    for archivo in sorted(cambiados):
        nombre = os.path.basename(archivo)
        if (nombre == '.env' or nombre.startswith('.env.')) and archivo not in ENV_PERMITIDOS and not nombre.endswith('.example'):
            hallados.append(f'{archivo} (archivo .env)')
            continue
        if archivo.startswith(SIN_REVISAR) or nombre.endswith('.example'):
            continue
        completa = os.path.join(raiz, archivo)
        try:
            with open(completa, encoding='utf-8', errors='ignore') as f:
                texto = f.read(200_000)
        except OSError:
            continue
        lineas = texto.splitlines()
        for linea in lineas:
            if CLAVE.search(linea) and not LECTURA_DEL_ENTORNO.search(linea):
                hallados.append(f'{archivo} (parece una clave escrita)')
                break
        else:
            if SIN_CONTRASENAS.search(archivo):
                continue
            con_clave = next((n for n, l in enumerate(lineas, 1) if CONTRASENA.search(l)), None)
            if con_clave and any(not CORREO_DE_PRUEBA.search(c) for c in CORREO.findall(texto)):
                hallados.append(f'{archivo}:{con_clave} (contraseña escrita junto a un correo real)')
    return hallados


def menciona_al_asistente(texto):
    if not MENCION_AL_ASISTENTE:
        return False
    limpio = re.sub(r'\.claude/|claude\.md', ' ', texto, flags=re.I)
    return MENCION_AL_ASISTENTE.search(limpio) is not None


def motivo_commit(comando, args, ruta, cwd):
    texto = mensaje_de_commit(comando, args, ruta or cwd)
    if COAUTOR_BOT.search(texto):
        return 'git commit con Co-Authored-By de un asistente o un bot: la autoría del commit es de la persona.'
    if menciona_al_asistente(texto):
        return 'El mensaje del commit nombra al asistente o a su empresa: describe el cambio por lo que hace; la autoría es de la persona.'
    hallados = claves_en_cambios(ruta or cwd)
    if hallados:
        return 'git commit con claves o archivos .env entre los cambios: ' + ', '.join(hallados) + '. Van en un .env local o en el gestor de secretos.'
    return None


def motivo(comando, cwd='.'):
    if BASE_DE_PRODUCCION.search(comando):
        if not SOLO_LECTURA.search(comando):
            return 'Comando contra la base de producción sin PGOPTIONS default_transaction_read_only=on: producción es solo lectura.'
        if REABRE_ESCRITURA.search(comando):
            return 'El comando vuelve a abrir la escritura en la base de producción: producción es solo lectura.'
    for palabras in segmentos(comando):
        m = motivo_merge_pr(palabras)
        if m:
            return m
        g = subcomando_git(palabras)
        if g and g[0] == 'push':
            m = motivo_push(g[1], g[2], cwd)
            if m:
                return m
        if g and g[0] == 'commit':
            m = motivo_commit(comando, g[1], g[2], cwd)
            if m:
                return m
    return None


def main():
    try:
        entrada = json.load(sys.stdin)
    except Exception:
        return 0
    if entrada.get('tool_name') != 'Bash':
        return 0
    comando = (entrada.get('tool_input') or {}).get('command') or ''
    m = motivo(comando, entrada.get('cwd') or '.')
    if m:
        print(f'BLOQUEADO por .claude/hooks/bloqueos.py: {m}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
