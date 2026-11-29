#!/bin/sh
# Servicio de respaldo automático.
#
# Cada minuto revisa las políticas de `backup_policies` (Administración → Respaldos) y, para cada una
# que corresponda (por su frecuencia o porque se pidió «Respaldar ahora»):
#   1. genera su archivo en $BACKUP_DIR/<política>/<política>_<fecha UTC>.dump,
#   2. comprime con gzip los respaldos con más días que «comprimir después de»,
#   3. elimina los que superan «eliminar después de» (si está definido),
# y registra cada ejecución en `backup_runs` (la pantalla de respaldos lo muestra).
#
# Políticas: usuarios y administración, lecturas de las estaciones y sistema (todo lo demás).
# Los recientes se guardan sin comprimir (restauración rápida); los antiguos se comprimen para ahorrar
# espacio. Restaurar los tres: deployment/scripts/restore.sh
#
# Conexión: variables de libpq (PGHOST, PGUSER, PGPASSWORD, PGDATABASE).
# Uso: backup-loop.sh            servicio continuo (contenedor `backup` de compose.yaml)
#      backup-loop.sh --once     una sola revisión (pruebas o ejecución manual)
set -u
DIR="${BACKUP_DIR:-/backups}"
RETRY_AFTER_ERROR_MINUTES=10

log() { echo "$(date -Iseconds) $*"; }
q() { psql -X -q -At -v ON_ERROR_STOP=1 "$@"; }
sql_text() { printf '%s' "$1" | head -c 500 | sed "s/'/''/g"; }

backup_policy() {
  code=$1
  tables=$2
  mkdir -p "$DIR/$code"
  started=$(q -c "SELECT now()")
  file="$DIR/$code/${code}_$(date -u +%Y%m%d_%H%M%S).dump"
  # Filtros de tablas: la política «*» respalda todo lo que no pertenece a otra política.
  set --
  if [ "$tables" = "*" ]; then
    for t in $(q -c "SELECT tables FROM backup_policies WHERE tables <> '*'" | tr ',' ' '); do
      # También sus secuencias de identificadores (las respalda la política dueña de la tabla).
      set -- "$@" "--exclude-table=public.$t" "--exclude-table=public.${t}_*_seq"
    done
  else
    for t in $(printf '%s' "$tables" | tr ',' ' '); do
      set -- "$@" "--table=public.$t"
    done
  fi
  if err=$(pg_dump --format=custom --compress=0 --file="$file.tmp" "$@" 2>&1); then
    mv "$file.tmp" "$file"
    size=$(wc -c <"$file")
    q -c "INSERT INTO backup_runs (policy_code, started_at, finished_at, status, file_name, size_bytes)
          VALUES ('$code', '$started', now(), 'ok', '$code/$(basename "$file")', $size)"
    log "respaldo «$code» creado: $file ($size bytes)"
  else
    rm -f "$file.tmp"
    q -c "INSERT INTO backup_runs (policy_code, started_at, finished_at, status, detail)
          VALUES ('$code', '$started', now(), 'error', '$(sql_text "$err")')"
    log "ERROR en el respaldo «$code»: $err" >&2
  fi
}

compress_old() {
  q -F '|' -c "SELECT r.id, r.file_name FROM backup_runs r JOIN backup_policies p ON p.code = r.policy_code
               WHERE r.status = 'ok' AND NOT r.compressed AND r.removed_at IS NULL
                 AND r.started_at < now() - make_interval(days => p.compress_after_days)" |
    while IFS='|' read -r id name; do
      if [ ! -f "$DIR/$name" ]; then
        q -c "UPDATE backup_runs SET removed_at = now(), detail = 'El archivo ya no estaba en el servidor.' WHERE id = $id"
        continue
      fi
      gzip -9 "$DIR/$name" &&
        q -c "UPDATE backup_runs SET compressed = true, file_name = '$name.gz', size_bytes = $(wc -c <"$DIR/$name.gz")
              WHERE id = $id" &&
        log "comprimido: $name.gz"
    done
}

remove_expired() {
  q -F '|' -c "SELECT r.id, r.file_name FROM backup_runs r JOIN backup_policies p ON p.code = r.policy_code
               WHERE r.status = 'ok' AND r.removed_at IS NULL AND p.retention_days IS NOT NULL
                 AND r.started_at < now() - make_interval(days => p.retention_days)" |
    while IFS='|' read -r id name; do
      rm -f "$DIR/$name"
      q -c "UPDATE backup_runs SET removed_at = now() WHERE id = $id" && log "eliminado por antigüedad: $name"
    done
}

check() {
  # Vence si: se pidió «Respaldar ahora» después del último intento, o pasó su frecuencia desde el último
  # respaldo correcto (tras un error se espera unos minutos antes de reintentar).
  if ! due=$(q -F '|' -c "
      WITH last AS (
        SELECT policy_code, max(started_at) FILTER (WHERE status = 'ok') AS ok, max(started_at) AS attempt
        FROM backup_runs GROUP BY policy_code)
      SELECT p.code, p.tables FROM backup_policies p LEFT JOIN last l ON l.policy_code = p.code
      WHERE p.enabled AND (
        (p.requested_at IS NOT NULL AND p.requested_at > coalesce(l.attempt, '-infinity'))
        OR ((l.ok IS NULL OR l.ok <= now() - make_interval(hours => p.interval_hours))
            AND (l.attempt IS NULL OR l.attempt <= now() - make_interval(mins => $RETRY_AFTER_ERROR_MINUTES))))
      ORDER BY p.interval_hours" 2>"$DIR/.ultimo_error"); then
    # Los avisos de PostgreSQL van a un archivo aparte: mezclados con el resultado lo corromperían.
    log "sin acceso a las políticas de respaldo (¿migraciones pendientes?): $(cat "$DIR/.ultimo_error")" >&2
    return
  fi
  printf '%s\n' "$due" | while IFS='|' read -r code tables; do
    [ -n "$code" ] && backup_policy "$code" "$tables"
  done
  remove_expired  # antes de comprimir: no se comprime lo que se va a borrar
  compress_old
}

mkdir -p "$DIR"
if [ "${1:-}" = "--once" ]; then
  check
  exit 0
fi
log "servicio de respaldo iniciado (carpeta $DIR)"
while true; do
  check
  sleep 60
done
