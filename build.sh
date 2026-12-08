#!/usr/bin/env bash
# Roda no Render a cada deploy
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate
python manage.py popular
