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
RSS_POLL_SEC = 120        # как часто проверять RSS-ленты
HTML_POLL_SEC = 300       # как часто проверять страницы новостей сайтов
MIN_GAP_SEC = 45          # минимальная пауза между постами
MAX_AGE_HOURS = 48        # старее — не публикуем
DIGEST_HOUR_MSK = 20      # после этого часа — дайджест дня
DIGEST_MIN_ITEMS = 3

SITE = ("Ангелфиш", "https://angelfish.ru")

# kind: rss — RSS-лента; html — страница со списком новостей (link — шаблон ссылок на статьи); tg — Telegram-канал
SOURCES = [
    {"id": "ucn",        "name": "Undercurrent News", "kind": "rss",  "lang": "en", "url": "https://www.undercurrentnews.com/feed/"},
    {"id": "seafoodsrc", "name": "SeafoodSource",     "kind": "html", "lang": "en", "url": "https://www.seafoodsource.com/news",
     "link": r"^(?:https://www\.seafoodsource\.com)?/news/(?:[a-z0-9]+-){4,}[a-z0-9]+/?$"},
    {"id": "globefish",  "name": "FAO GLOBEFISH",     "kind": "html", "lang": "en", "url": "https://www.fao.org/in-action/globefish/news-events/news/GetContent/1/en/",
     "link": r"/in-action/globefish/news-events/news/news-detail/[^\"'/?#]+/en"},
    {"id": "vasep",      "name": "VASEP",             "kind": "html", "lang": "en", "url": "https://seafood.vasep.com.vn/total-seafood-trade/news",
     "link": r"/news/[a-z0-9-]+-\d+\.html"},
    {"id": "vasep2",     "name": "VASEP",             "kind": "html", "lang": "en", "url": "https://seafood.vasep.com.vn/key-seafood-sectors/shrimp/news",
     "link": r"/news/[a-z0-9-]+-\d+\.html"},
    {"id": "agrospec",   "name": "AgroSpectrum Asia", "kind": "html", "lang": "en", "url": "https://www.agrospectrumasia.com/category/livestock/aquaculture-2",
     "link": r"/(?:news|features|interviews)/\d+/\d+/[a-z0-9-]+\.html"},
    {"id": "partnerfish","name": "PartnerFish",       "kind": "html", "lang": "en", "url": "https://partnerfish.cl/en/archivo/",
     "link": r"/en/noticias/[a-z0-9-]{15,}/"},
    {"id": "mundoacui",  "name": "Mundo Acuícola",    "kind": "html", "lang": "es", "url": "https://www.mundoacuicola.cl/new/category/noticias/",
     "link": r"/new/(?!category/|tag/|author/|page/|newsletter)[a-z0-9-]{20,}/"},
    {"id": "infopesca",  "name": "INFOPESCA",         "kind": "html", "lang": "es", "url": "https://www.infopesca.org/noticias",
     "link": r"/(?:content/[^\"'?#<>\s]{15,}|node/\d+)"},
    {"id": "thuysan",    "name": "Thủy sản Việt Nam", "kind": "rss",  "lang": "vi", "url": "https://thuysanvietnam.com.vn/feed/"},
    {"id": "kkp",        "name": "KKP Indonesia",     "kind": "html", "lang": "id", "url": "https://www.kkp.go.id/news.html",
     "link": r"news/news-detail/[^\"'?#<>\s]+\.html"},
    {"id": "cappma",     "name": "CAPPMA",            "kind": "html", "lang": "zh", "url": "https://www.cappma.org.cn/more.php?pid=1&ty=11",
     "link": r"view\.php\?id=\d+"},
    {"id": "cappma2",    "name": "CAPPMA",            "kind": "html", "lang": "zh", "url": "https://www.cappma.org.cn/more.php?pid=66&ty=227",
     "link": r"view\.php\?id=\d+"},
    {"id": "wsshanghai", "name": "World Seafood Shanghai", "kind": "html", "lang": "zh", "url": "https://www.worldseafoodshanghai.com/xinwendongtai/",
     "link": r"/xinwenmeiti/\d+\.html$"},
    {"id": "fishfirst",  "name": "FishFirst",         "kind": "html", "lang": "zh", "url": "https://www.fishfirst.cn/",
     "link": r"^(?:https?://(?:www\.)?fishfirst\.cn)?/?(?:[^\"'#<>\s:?]*\d{3,}[^\"'#<>\s:?/]*\.s?html?|[^\"'#<>\s:]*\?(?:[^\"'#<>\s]*&)?(?:id|aid|newsid|articleid)=\d+)$"},
]
