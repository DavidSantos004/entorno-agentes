#!/usr/bin/env bash
# Revisa que no entren claves al repositorio. Corre en CI sobre todo el repo y, con
# --staged, sobre lo que va en el commit. El hook .claude/hooks/bloqueos.py usa los
# mismos patrones antes de cada `git commit` del agente; este guion los aplica a lo
# que ya está en git (lo que entró antes del hook, o desde otra máquina).
#
# Por qué existe: una clave real de correo vivió meses en un .env de desarrollo que
# sí estaba en git, y tres guiones traían el correo y la contraseña en claro de una
# cuenta real. Las claves van en el gestor de secretos o en un .env local (ignorado
# por git), nunca en el repositorio.
#
# Uso:  ./scripts/revisar-secretos.sh            (todo lo que sigue git)
#       ./scripts/revisar-secretos.sh --staged   (solo lo que va en el commit)
# Sale con 1 y dice el archivo y la línea (sin mostrar la clave) si encuentra algo.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ "${1:-}" = "--staged" ]; then
  mapfile -t ARCHIVOS < <(git diff --cached --name-only --diff-filter=ACMR)
  leer() { git show ":$1" 2>/dev/null || true; }
else
  mapfile -t ARCHIVOS < <(git ls-files)
  leer() { cat "$1" 2>/dev/null || true; }
fi

# Adaptar: archivos de entorno que sí pueden estar en git (plantillas sin valores).
PERMITIDOS='(^|/)(\.env\.example|env\.example)$'
# Llave de acceso de AWS, clave escrita a mano, llave privada.
PATRON='AKIA[0-9A-Z]{16}|(AWS_SECRET_ACCESS_KEY|SMTP_PASS(WORD)?|JWT_SECRET|API_KEY|DATABASE_URL)[[:space:]]*[:=][[:space:]]*["'"'"']?[A-Za-z0-9+/_.:@-]{12,}|-----BEGIN [A-Z ]*PRIVATE KEY-----'
# Contraseña escrita entre comillas en un campo password o contraseña ...
CONTRASENA='(pass(word|wd)?|contrase(ñ|n)a)["'"'"']?[[:space:]]*[:=][[:space:]]*["'"'"'][^"'"'"'[:space:]]{4,}["'"'"']'
# ... en un archivo que nombra un correo que no es de un dominio de prueba.
CORREO='[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'
CORREO_DE_PRUEBA='@([A-Za-z0-9-]+\.)*(test|local|invalid|example|localhost)$|@(ejemplo|example|tudominio)\.[a-z.]+$'

FALLOS=0
for f in "${ARCHIVOS[@]}"; do
  [ -n "$f" ] || continue
  base=$(basename "$f")
  if [[ "$base" =~ ^\.env ]] && ! [[ "$f" =~ $PERMITIDOS ]]; then
    echo "ARCHIVO DE ENTORNO EN GIT: $f (debe quedar solo en tu equipo; agrégalo a .gitignore)"
    FALLOS=$((FALLOS+1)); continue
  fi
  case "$f" in
    # Este guion, el hook y sus pruebas nombran los patrones a propósito; la documentación también.
    scripts/revisar-secretos.sh|.claude/hooks/*|docs/*|*.example) continue ;;
  esac
  while IFS= read -r linea; do
    n=${linea%%:*}
    texto=${linea#*:}
    # Los valores que vienen del entorno (${X}, process.env.X, os.environ) no son claves escritas.
    if [[ "$texto" =~ \$\{|process\.env|os\.environ|getenv|configService|ConfigService ]]; then continue; fi
    echo "POSIBLE CLAVE: $f:$n (no se muestra el valor)"
    FALLOS=$((FALLOS+1))
  done < <(leer "$f" | grep -nE "$PATRON" || true)
  # Las pruebas usan contraseñas y correos inventados a propósito; los package-lock nombran paquetes.
  case "$f" in *.spec.*|*.test.*|*package-lock.json) continue ;; esac
  linea=$(leer "$f" | grep -naiE "$CONTRASENA" | head -1 | cut -d: -f1 || true)
  reales=""
  [ -n "$linea" ] && reales=$(leer "$f" | grep -aoE "$CORREO" | grep -viE "$CORREO_DE_PRUEBA" || true)
  if [ -n "$reales" ]; then
    echo "CONTRASEÑA CON CORREO REAL: $f:$linea (no se muestra el valor; usa una cuenta de prueba @local.test)"
    FALLOS=$((FALLOS+1))
  fi
done

if [ "$FALLOS" -gt 0 ]; then
  echo
  echo "$FALLOS hallazgo(s): las claves van en el gestor de secretos o en un .env local, nunca en el repositorio."
  exit 1
fi
echo "Sin claves en ${#ARCHIVOS[@]} archivo(s)."
