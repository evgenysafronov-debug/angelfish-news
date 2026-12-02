# Рыбные новости — канал Ангелфиш

Бот работает на сервере и публикует новости **через 20–60 секунд** после источника — от твоего аккаунта,
в стиле @salomol_crypto: премиум-эмодзи, ЗАГОЛОВОК КАПСОМ, ключевое жирным, фото из источника.
Вечером (после 20:00 МСК) — дайджест дня.

Источники: Рыбная полка, Рыбный союз, Рыбфронт (Telegram, проверка каждые 20 с), Fishnews и Undercurrent News (сайты, каждые 60 с).

## Установка
1. Купи VPS с Ubuntu 22/24 (1 ГБ RAM хватит).
2. На my.telegram.org → API development tools получи `api_id` и `api_hash`.
3. В консоли сервера:
   ```
   curl -sLO https://raw.githubusercontent.com/evgenysafronov-debug/angelfish-news/main/install.sh && bash install.sh
   ```
4. `nano /opt/angelfish-news/.env` — заполни ключи (DRY_RUN=1 оставь для проверки).
5. `cd /opt/angelfish-news && .venv/bin/python -m bot.login` — телефон, код из Telegram, пароль 2FA.
6. `.venv/bin/python -m bot.server preview` — 3 свежих поста придут тебе в «Избранное».
7. Нравится → в `.env` поставь `DRY_RUN=` (пусто) и запусти: `systemctl enable --now angelfish-news`.

Логи: `journalctl -u angelfish-news -f` · перезапуск: `systemctl restart angelfish-news`

## Важно
- Премиум-эмодзи работают, только если у аккаунта есть Telegram Premium.
- Файл `data/account.session` = доступ к твоему аккаунту. Никому не передавай.
- Настройки (источники, частота, час дайджеста) — `bot/config.py`. Эмодзи и подпись — `bot/style.py`.
