#!/bin/bash
# Установка на сервер (Ubuntu/Debian): bash install.sh
set -e
DIR=/opt/angelfish-news
apt-get update -y && apt-get install -y python3 python3-venv git
if [ -d "$DIR/.git" ]; then git -C "$DIR" pull; else git clone https://github.com/evgenysafronov-debug/angelfish-news.git "$DIR"; fi
cd "$DIR"
python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt
[ -f .env ] || cp .env.example .env
cat > /etc/systemd/system/angelfish-news.service <<UNIT
[Unit]
Description=Angelfish fish news
After=network-online.target
[Service]
WorkingDirectory=$DIR
ExecStart=$DIR/.venv/bin/python -m bot.server
Restart=always
RestartSec=10
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
echo
echo "Установлено. Дальше:"
echo "  1) nano $DIR/.env         — впиши ключи"
echo "  2) cd $DIR && .venv/bin/python -m bot.login"
echo "  3) .venv/bin/python -m bot.server preview   — 3 поста в «Избранное»"
echo "  4) systemctl enable --now angelfish-news"
