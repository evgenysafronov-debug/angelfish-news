"""Сбор новостей: RSS и публичные Telegram-каналы."""
import html, re, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

UA = "Mozilla/5.0 (compatible; AngelfishNewsBot/1.0)"


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ru,en"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def strip_tags(s):
    s = re.sub(r"<br\s*/?>", "\n", s or "", flags=re.I)
    s = re.sub(r"</p\s*>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s).replace("\xa0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n", s).strip()


def parse_rss(xml_text, src):
    root = ET.fromstring(xml_text.encode("utf-8"))
    out = []
    for it in root.iter("item"):
        g = lambda tag: (it.findtext(tag) or "").strip()
        link = g("link")
        if not link or not g("title"):
            continue
        try:
            dt = parsedate_to_datetime(g("pubDate"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        except Exception:
            dt = None
        out.append({"uid": f"{src['id']}:{g('guid') or link}", "source": src["id"], "source_name": src["name"],
                    "lang": src["lang"], "title": strip_tags(g("title")), "text": strip_tags(g("description")),
                    "url": link, "date": dt})
    return out


def _div_inner(chunk, start):
    """Содержимое <div>, открывающегося в позиции start (с учётом вложенных div)."""
    open_end = chunk.index(">", start) + 1
    depth, pos = 1, open_end
    for m in re.finditer(r"<(/?)div\b", chunk[open_end:]):
        depth += -1 if m.group(1) else 1
        if depth == 0:
            return chunk[open_end:open_end + m.start()]
    return chunk[open_end:]


def parse_tg(page, src):
    out = []
    for chunk in page.split('tgme_widget_message_wrap')[1:]:
        m = re.search(r'data-post="([^"]+)"', chunk)
        if not m or "tgme_widget_message_forwarded_from" in chunk:
            continue                                   # репосты пропускаем — возьмём из оригинала
        t = re.search(r'<div class="tgme_widget_message_text[^"]*"', chunk)
        if not t:
            continue
        text = strip_tags(_div_inner(chunk, t.start()))
        if len(text) < 120:
            continue
        d = re.search(r'<time[^>]*datetime="([^"]+)"', chunk)
        try:
            dt = datetime.fromisoformat(d.group(1)) if d else None
        except Exception:
            dt = None
        title = re.split(r"(?<=[.!?…])\s|\n", text, maxsplit=1)[0][:200]
        out.append({"uid": f"{src['id']}:{m.group(1)}", "source": src["id"], "source_name": src["name"],
                    "lang": src["lang"], "title": title, "text": text,
                    "url": f"https://t.me/{m.group(1)}", "date": dt})
    return out


def collect(sources, log=print):
    items = []
    for src in sources:
        try:
            page = fetch(src["url"])
            got = parse_rss(page, src) if src["kind"] == "rss" else parse_tg(page, src)
            log(f"[{src['id']}] получено {len(got)}")
            items.append(got)
        except Exception as e:                         # один упавший источник не ломает запуск
            log(f"[{src['id']}] ошибка: {e}")
            items.append([])
    return items


def og_image(url):
    """Картинка статьи (og:image) для RSS-новостей."""
    try:
        page = fetch(url, timeout=15)
    except Exception:
        return None
    m = (re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', page)
         or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image', page))
    return html.unescape(m.group(1)) if m else None


def download(url, limit=10_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = r.read(limit + 1)
    return data if len(data) <= limit else None
