#!/command/with-contenv bashio
# shellcheck shell=bash
# Startet die Flüsterpost-Bridge. Die Optionen liest die Bridge selbst aus /data/options.json.

bashio::log.info "Starting Flüsterpost Bridge (Node $(node --version))"
cd /app || exit 1
exec node src/index.js
