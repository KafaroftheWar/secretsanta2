#!/bin/bash
# Запуск бота на macOS: двойной клик по файлу (или ./start_mac.command в терминале)
cd "$(dirname "$0")"

PY=$(command -v python3.12 || command -v python3.11 || command -v python3.10 || command -v python3)
if [ -z "$PY" ]; then
  echo "Python 3 не найден. Установи: brew install python@3.12"
  read -p "Нажми Enter..."; exit 1
fi

if [ ! -d .venv ]; then
  echo "Создаю окружение..."
  "$PY" -m venv .venv
fi
source .venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Открываю .env — впиши BOT_TOKEN, сохрани (Cmd+S) и закрой."
  open -e .env
  read -p "Когда сохранишь, нажми Enter..."
fi

echo "Бот запущен. Остановить: Ctrl+C"
python main.py
