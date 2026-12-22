#!/usr/bin/env bash
# O Render roda isto para subir o site: atualiza o banco, recarrega o catálogo da ficha e liga o servidor.
set -o errexit
cd medsystem
python manage.py migrate --no-input
python manage.py importar_sistema --se-vazio
exec gunicorn medsystem.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 2 --threads 4 --timeout 120
