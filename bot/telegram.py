import html, json, urllib.request, urllib.error
from . import config

MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа",
          "сентября", "октября", "ноября", "декабря"]
esc = lambda s: html.escape(s, quote=False)


def send(text, buttons=None):
    payload = {"chat_id": config.CHANNEL_ID, "text": text, "parse_mode": "HTML",
               "link_preview_options": {"is_disabled": True}}
    if buttons:
        payload["reply_markup"] = {"inline_keyboard": buttons}
    if config.DRY_RUN:
        print("--- DRY RUN ---\n" + text + "\n" + json.dumps(buttons, ensure_ascii=False))
        return 0
    req = urllib.request.Request(f"https://api.telegram.org/bot{config.BOT_TOKEN}/sendMessage",
                                 data=json.dumps(payload).encode(), headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())["result"]["message_id"]
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Telegram {e.code}: {e.read().decode()[:300]}")


def post_text(item, rw):
    return (f"🐟 <b>{esc(rw['title'])}</b>\n\n"
            f"<blockquote>{esc(rw['body'])}</blockquote>\n\n"
            f"#{rw['tag']} · Источник: <a href=\"{html.escape(item['url'])}\">{esc(item['source_name'])}</a>")


def post_buttons(item):
    label, url = config.SITE_BUTTON
    return [[{"text": "📰 Читать в источнике", "url": item["url"]}], [{"text": label, "url": url}]]


def digest_text(day, posts):
    lines = [f"📊 <b>Рыбный дайджест · {day.day} {MONTHS[day.month - 1]}</b>", "",
             "<i>Главное за день для рынка рыбы и морепродуктов:</i>", ""]
    for i, p in enumerate(posts, 1):
        link = (f"https://t.me/{config.CHANNEL_USERNAME}/{p['mid']}"
                if config.CHANNEL_USERNAME and p.get("mid") else p["url"])
        lines.append(f"{i}. <a href=\"{html.escape(link)}\">{esc(p['title'])}</a> <i>— {esc(p['src'])}</i>")
    return "\n".join(lines)
