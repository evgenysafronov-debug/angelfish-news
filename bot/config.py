"""Настройки канала. Меняй здесь источники, расписание и оформление."""
import os

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
CHANNEL_ID = os.environ.get("CHANNEL_ID", "")          # @username канала или -100...
CHANNEL_USERNAME = CHANNEL_ID.lstrip("@") if CHANNEL_ID.startswith("@") else ""
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
LLM_MODEL = os.environ.get("LLM_MODEL", "claude-haiku-5-5")
DRY_RUN = os.environ.get("DRY_RUN", "") == "1"         # 1 = ничего не постить, только печатать

MAX_PER_RUN = int(os.environ.get("MAX_PER_RUN", "1"))  # сколько новостей за один запуск
MAX_AGE_HOURS = 30                                     # старее — не публикуем
DIGEST_HOUR_MSK = 19                                   # после этого часа выходит дайджест дня
DIGEST_MIN_ITEMS = 3

SITE_BUTTON = ("🐟 Ангелфиш — рыба оптом", "https://angelfish.ru")

# kind: rss — RSS-лента; tg — публичный Telegram-канал (читается через t.me/s/...)
SOURCES = [
    {"id": "fishnews", "name": "Fishnews",        "kind": "rss", "url": "https://fishnews.ru/rss", "lang": "ru"},
    {"id": "polka",    "name": "Рыбная полка",    "kind": "tg",  "url": "https://t.me/s/rybhoz_channel", "lang": "ru"},
    {"id": "soyuz",    "name": "Рыбный союз",     "kind": "tg",  "url": "https://t.me/s/fish_union", "lang": "ru"},
    {"id": "rybfront", "name": "Рыбфронт",        "kind": "tg",  "url": "https://t.me/s/Ribfront", "lang": "ru"},
    {"id": "ucn",      "name": "Undercurrent News", "kind": "rss", "url": "https://www.undercurrentnews.com/feed/", "lang": "en"},
]
