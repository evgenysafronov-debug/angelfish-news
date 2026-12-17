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
MAX_NEW_PER_POLL = 5      # html-источник: не больше 5 самых свежих за проход
DIGEST_HOUR_MSK = 20      # после этого часа — дайджест дня
DIGEST_MIN_ITEMS = 3

SITE = ("Ангелфиш", "https://angelfish.ru")
ANYORDER_MAX_PER_POLL = 15  # госсайты КНР: не больше 15 статей за проход

# Фильтр для общих агросайтов КНР: берём новость, только если в ней есть одно из слов.
# Список 1 — рыба и морепродукты, список 2 — промысел и рынок (присланы Таней, 17.12).
FISH_WORDS_ZH = [
    "大麻哈鱼", "鲑鱼", "扇贝", "海鲷", "金头鲷", "鱿鱼", "比目鱼", "银鲑", "蛤蜊", "花蛤", "对虾", "虾",
    "斑节对虾", "南美白对虾", "旗鱼", "油鱼", "贻贝", "狭鳕", "海鲈鱼", "章鱼", "大比目鱼", "大西洋鲑",
    "鲈鱼", "欧洲海鲈", "鲭鱼", "罗非鱼", "金枪鱼", "鳗鱼", "鳟鱼", "无须鳕", "新西兰蓝尖尾无须鳕", "鱼", "水产品",
]
MARKET_WORDS_ZH = [
    "水产养殖", "捕捞量下降", "产量下降", "禁止捕捞", "禁渔", "休渔期", "伏季休渔", "开捕", "开渔", "结束休渔",
    "捕捞量增加", "鱼类资源减少", "原料短缺", "供应增加", "供应减少", "价格上涨", "价格下跌", "批发价格",
    "出口价格", "进口", "出口", "库存", "水产品加工", "价格预测",
]
# Общие рыночные слова («импорт», «рост цен») есть почти в каждой агроновости, поэтому одних их мало:
# нужна рыба/морепродукты (список 1) или чисто рыбный термин из списка 2.
FISHERY_WORDS_ZH = FISH_WORDS_ZH + ["水产养殖", "捕捞", "禁渔", "休渔", "开捕", "开渔", "鱼类资源", "水产品加工", "渔业"]

# kind: rss — RSS-лента; html — страница со списком новостей (link — шаблон ссылок на статьи); tg — Telegram-канал
# Ссылки на статьи китайских госсайтов (TRS: t20261217_123.htm; JCMS: /art/2026/12/17/art_1_2.html; Гуандун: /content/post_1.html)
GOV_CN_LINK = r"(?:t20\d{6}_\d+\.s?html?|/art/20\d\d/\d{1,2}/\d{1,2}/art_\d+_\d+\.html|/content/post_\d+\.html|/20\d{6}/[0-9a-f]{16,}\.s?html?)$"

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
    {"id": "moa", "name": "Минсельхоз КНР", "kind": "html", "lang": "zh", "url": "https://www.moa.gov.cn/", "anyorder": True, "same_host": True,
     "keywords": "fishery", "link": GOV_CN_LINK},
    {"id": "moayyj", "name": "Минсельхоз КНР, рыболовство", "kind": "html", "lang": "zh", "url": "https://yyj.moa.gov.cn/", "anyorder": True, "same_host": True,
     "keywords": "fishery", "link": GOV_CN_LINK},
    {"id": "agricn", "name": "Agri.cn", "kind": "html", "lang": "zh", "url": "https://www.agri.cn/", "anyorder": True, "same_host": True,
     "keywords": "fishery", "link": GOV_CN_LINK},
    {"id": "sd", "name": "Агродепартамент Шаньдуна", "kind": "html", "lang": "zh", "url": "https://nync.shandong.gov.cn/", "anyorder": True, "same_host": True,
     "keywords": "fishery", "link": GOV_CN_LINK},
    {"id": "zj", "name": "Агродепартамент Чжэцзяна", "kind": "html", "lang": "zh", "url": "https://nynct.zj.gov.cn/", "anyorder": True, "same_host": True,
     "keywords": "fishery", "link": GOV_CN_LINK},
    {"id": "ln", "name": "Агродепартамент Ляонина", "kind": "html", "lang": "zh", "url": "https://nync.ln.gov.cn/", "anyorder": True, "same_host": True,
     "keywords": "fishery", "link": GOV_CN_LINK},
    {"id": "fj", "name": "Агродепартамент Фуцзяни", "kind": "html", "lang": "zh", "url": "https://nynct.fujian.gov.cn/", "anyorder": True, "same_host": True,
     "keywords": "fishery", "link": GOV_CN_LINK},
    {"id": "gd", "name": "Агродепартамент Гуандуна", "kind": "html", "lang": "zh", "url": "https://dara.gd.gov.cn/", "anyorder": True, "same_host": True,
     "keywords": "fishery", "link": GOV_CN_LINK},
    {"id": "hn", "name": "Агродепартамент Хайнаня", "kind": "html", "lang": "zh", "url": "https://agri.hainan.gov.cn/", "anyorder": True, "same_host": True,
     "keywords": "fishery", "link": GOV_CN_LINK},
]
