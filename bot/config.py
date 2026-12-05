"""Настройки. Секреты — в файле .env рядом с проектом (см. .env.example)."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_env():
    path = os.path.join(ROOT, ".env")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


_load_env()
env = lambda k, d="": os.environ.get(k, d).strip()

API_ID = int(env("TG_API_ID", "0") or 0)          # my.telegram.org → API development tools
API_HASH = env("TG_API_HASH")
CHANNEL = env("CHANNEL_ID")                        # @username канала, куда постим
ANTHROPIC_API_KEY = env("ANTHROPIC_API_KEY")
LLM_MODEL = env("LLM_MODEL", "claude-sonnet-5-5")
DRY_RUN = env("DRY_RUN") == "1"                    # 1 = посты уходят в группу проверки (или «Избранное»), а не в канал
PREVIEW_CHAT = env("PREVIEW_CHAT")                 # группа для проверки: @username, ссылка или точное название

DATA = os.path.join(ROOT, "data")
SESSION = os.path.join(DATA, "account")            # файл входа в аккаунт (никому не передавать)
STATE = os.path.join(DATA, "state.json")

TG_POLL_SEC = 20          # как часто проверять Telegram-источники
RSS_POLL_SEC = 60         # как часто проверять сайты
MIN_GAP_SEC = 45          # минимальная пауза между постами
MAX_AGE_HOURS = 6         # старее — не публикуем
DIGEST_HOUR_MSK = 20      # после этого часа — дайджест дня
DIGEST_MIN_ITEMS = 3

SITE = ("Ангелфиш", "https://angelfish.ru")

SOURCES = [
    {"id": "polka",    "name": "Рыбная полка",      "kind": "tg",  "chat": "rybhoz_channel", "lang": "ru"},
    {"id": "soyuz",    "name": "Рыбный союз",       "kind": "tg",  "chat": "fish_union",     "lang": "ru"},
    {"id": "rybfront", "name": "Рыбфронт",          "kind": "tg",  "chat": "Ribfront",       "lang": "ru"},
    {"id": "fishnews", "name": "Fishnews",          "kind": "rss", "url": "https://fishnews.ru/rss", "lang": "ru"},
    {"id": "ucn",      "name": "Undercurrent News", "kind": "rss", "url": "https://www.undercurrentnews.com/feed/", "lang": "en"},
]
