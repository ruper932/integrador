#!/bin/sh
# Restaura en una base los tres respaldos más recientes (sistema, usuarios y lecturas), o los indicados.
# Como las tablas de un respaldo referencian a las de otro (p. ej. las lecturas a las estaciones), se
# restaura por etapas: primero la estructura de los tres, luego los datos y al final índices y claves.
# ATENCIÓN: reemplaza todo el contenido de la base destino. Lo usan restore.sh y test-restore.sh.
#
# Conexión: variables de libpq (PGHOST, PGUSER, PGPASSWORD). Archivos en $BACKUP_DIR (por defecto /backups).
# Uso: restore-sets.sh <base destino> [sistema.dump[.gz] usuarios.dump[.gz] lecturas.dump[.gz]]
set -eu
TARGET="${1:?Indique la base de datos destino}"
shift
DIR="${BACKUP_DIR:-/backups}"
if [ $# -eq 0 ]; then
  for code in sistema usuarios lecturas; do
    f=$(ls -1 "$DIR/$code" 2>/dev/null | grep -E "^${code}_[0-9_]+\.dump(\.gz)?$" | sort | tail -n 1 || true)
    [ -n "$f" ] || { echo "No hay respaldos de «$code» en $DIR/$code" >&2; exit 1; }
    set -- "$@" "$DIR/$code/$f"
  done
fi
[ $# -eq 3 ] || { echo "Indique los tres archivos: sistema, usuarios y lecturas (en ese orden)." >&2; exit 1; }
echo "Restaurando en la base «$TARGET»:"
for f in "$@"; do
  [ -f "$f" ] || { echo "No existe $f" >&2; exit 1; }
  echo "  $f"
done
# Los comprimidos se descomprimen a una carpeta temporal (pg_restore necesita leerlos varias veces).
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
i=0
for f in "$@"; do
  i=$((i + 1))
  case "$f" in
    *.gz) gunzip -c "$f" >"$tmp/$i.dump" && f="$tmp/$i.dump" ;;
  esac
  set -- "$@" "$f"
done
shift 3
restore() { pg_restore --no-owner --no-privileges --exit-on-error -d "$TARGET" "$@"; }
PGOPTIONS='-c client_min_messages=warning' psql -X -q -v ON_ERROR_STOP=1 -d "$TARGET" \
  -c 'DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public;'
for f in "$@"; do restore --section=pre-data "$f"; done
for f in "$@"; do restore --section=data "$f"; done
# Claves primarias e índices de los tres antes que las claves foráneas (pueden apuntar a otro archivo).
for f in "$@"; do
  pg_restore -l --section=post-data "$f" | grep -v ' FK CONSTRAINT ' >"$tmp/pk.list" || true
  restore -L "$tmp/pk.list" "$f"
done
for f in "$@"; do
  pg_restore -l --section=post-data "$f" | grep ' FK CONSTRAINT ' >"$tmp/fk.list" || true
  restore -L "$tmp/fk.list" "$f"
done
psql -X -q -At -d "$TARGET" -c "SELECT 'Registros restaurados: ' || (SELECT count(*) FROM users) || ' usuarios, '
  || (SELECT count(*) FROM devices) || ' estaciones, ' || (SELECT count(*) FROM sensor_readings) || ' lecturas.'"
