#!/bin/sh
# Restaura en la base del despliegue Docker los tres respaldos más recientes (sistema, usuarios y
# lecturas) de ./backups, o los tres indicados (rutas dentro de ./backups).
# Uso: deployment/scripts/restore.sh
#      deployment/scripts/restore.sh sistema/sistema_X.dump.gz usuarios/usuarios_X.dump lecturas/lecturas_X.dump
# ATENCIÓN: reemplaza el contenido actual de la base de datos. Detiene la API durante la restauración.
set -eu
set -- $(for f in "$@"; do printf '/backups/%s ' "$f"; done)
printf "Se reemplazará la base de datos actual con los respaldos. Escriba RESTAURAR para continuar: "
read -r answer
[ "$answer" = "RESTAURAR" ] || { echo "Cancelado."; exit 1; }
docker compose stop api
docker compose exec -T backup sh -c 'sh /scripts/restore-sets.sh "$PGDATABASE" "$@"' sh "$@"
docker compose start api
echo "Restauración completada."
