#!/bin/sh
# Prueba de restauración: restaura los tres respaldos más recientes en una base temporal y muestra
# cuántos registros quedaron. No toca la base en uso.
set -eu
docker compose exec -T backup sh -c '
  set -eu
  dropdb --if-exists restore_test && createdb restore_test
  sh /scripts/restore-sets.sh restore_test
  dropdb restore_test'
echo "Prueba de restauración correcta."
