"""Стиль канала: премиум-эмодзи, очистка HTML, подпись, дайджест."""
import html, re
from . import config

# Анимированные эмодзи из @salomol_crypto. Ключ → (запасной эмодзи, id премиум-эмодзи)
EMOJI = {
    "alert": ("❗️", "5368353204650155919"),
    "bolt":  ("⚡️", "5305663896357478183"),
    "zap":   ("⚡️", "5384507809305995856"),
    "fire":  ("🔥", "5388561073022476329"),
    "flame": ("🔥", "5384510205897747801"),
    "gem":   ("💎", "5305774942736913171"),
    "gift":  ("🎁", "5267001154809657887"),
    "shock": ("😳", "5305445819393021229"),
    "heart": ("🩷", "5305316626776760293"),
}
MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа",
          "сентября", "октября", "ноября", "декабря"]
ALLOWED = re.compile(r"&lt;(/?(?:b|i|u|blockquote)|blockquote expandable|/a|a href=&quot;https?://[^\s&]+(?:&amp;[^\s&]+)*&quot;)&gt;")
TAG = re.compile(r"<(/?)(b|i|u|blockquote|a)\b[^>]*>")


def emoji(key):
    fb, eid = EMOJI.get(key, ("", ""))
    return f'<tg-emoji emoji-id="{eid}">{fb}</tg-emoji>' if eid else ""


def _balanced(s):
    stack = []
    for m in TAG.finditer(s):
        if m.group(1):
            if not stack or stack.pop() != m.group(2):
                return False
        else:
            stack.append(m.group(2))
    return not stack


def render(text):
    """Текст модели → безопасный HTML для Telegram: только разрешённые теги и эмодзи из палитры."""
    s = html.escape(text.strip(), quote=True)
    s = ALLOWED.sub(lambda m: "<" + html.unescape(m.group(1)) + ">", s)
    if not _balanced(s):
        s = TAG.sub("", s)
    s = re.sub(r"\{(\w+)\}", lambda m: emoji(m.group(1)), s)
    return re.sub(r"\n{3,}", "\n\n", s)


def footer(item):
    name, url = config.SITE
    return (f'\n\n🐟 <a href="{html.escape(item["url"])}">{html.escape(item["source_name"])}</a>'
            f' · <a href="{url}">{name}</a>')


def digest(day, posts, channel_username):
    lines = []
    for i, p in enumerate(posts, 1):
        link = f"https://t.me/{channel_username}/{p['mid']}" if channel_username and p.get("mid") else p["url"]
        lines.append(f'{i}. <a href="{html.escape(link)}">{html.escape(p["title"])}</a>')
    return (f'{emoji("bolt")} <b>ГЛАВНОЕ ЗА {day.day} {MONTHS[day.month - 1].upper()}</b>\n\n'
            f'<blockquote expandable>' + "\n".join(lines) + '</blockquote>')
