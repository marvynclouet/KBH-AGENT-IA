#!/bin/zsh
# Script de lancement local — definit DYLD_LIBRARY_PATH pour WeasyPrint/Pango (macOS)
export DYLD_LIBRARY_PATH=/opt/homebrew/lib

cd "$(dirname "$0")"

echo "Demarrage FastAPI..."
venv/bin/uvicorn main:app --reload --host 0.0.0.0 --port 8000 &
FASTAPI_PID=$!

echo "Demarrage Bot Discord..."
venv/bin/python discord_bot/bot.py &
BOT_PID=$!

echo "Demarrage Celery..."
venv/bin/celery -A celery_app worker --beat --loglevel=info &
CELERY_PID=$!

echo "Tout est lance (FastAPI=$FASTAPI_PID, Bot=$BOT_PID, Celery=$CELERY_PID)"
echo "Ctrl+C pour tout arreter"

wait
