#!/usr/bin/env bash
# O Render roda isto a cada deploy: instala as dependências e junta os arquivos estáticos.
# (O banco é atualizado no start.sh: o disco só existe com o site rodando, não durante o build.)
set -o errexit
pip install -r requirements.txt
cd medsystem
python manage.py collectstatic --no-input
