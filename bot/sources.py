"""Сбор новостей: RSS и публичные Telegram-каналы."""
import html, re, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def fetch(url, timeout=25, deadline=45, limit=6_000_000):
    """Скачать страницу. deadline — общий предел в секундах: медленный сайт не должен вешать бота."""
    t0 = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en,ru;q=0.8",
                                               "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        chunks, size = [], 0
        while True:
            if time.monotonic() - t0 > deadline:
                raise TimeoutError(f"сайт отвечает дольше {deadline} с")
            b = r.read1(65536)
            if not b:
                break
            chunks.append(b); size += len(b)
            if size > limit:
                break
        raw = b"".join(chunks)
        cs = r.headers.get_content_charset()
    if not cs:
        m = re.search(rb'<meta[^>]+charset=["\']?([\w-]+)', raw[:4000], re.I) or re.search(rb'encoding=["\']([\w-]+)', raw[:200])
        cs = m.group(1).decode() if m else "utf-8"
    cs = {"gb2312": "gb18030", "gbk": "gb18030"}.get(cs.lower(), cs)
    try:
        return raw.decode(cs, "replace")
    except LookupError:
        return raw.decode("utf-8", "replace")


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


def list_links(page, src, limit=40):
    """Ссылки на статьи со страницы-списка (по шаблону src['link']), без повторов, в порядке появления."""
    return [u for u, _ in list_items(page, src, limit)]


def list_items(page, src, limit=40):
    """То же, что list_links, но вместе с текстом ссылки (заголовком на странице-списке)."""
    seen, out = {}, []
    for m in re.finditer(r'<a\b[^>]*?href=["\']([^"\']+)["\'][^>]*>(.*?)</a>|href=["\']([^"\']+)["\']', page, re.S | re.I):
        href = html.unescape(m.group(1) or m.group(3))
        if not re.search(src["link"], href):
            continue
        url = urllib.parse.urljoin(src["url"], href).split("#")[0]
        if src.get("same_host") and urllib.parse.urlsplit(url).netloc != urllib.parse.urlsplit(src["url"]).netloc:
            continue
        text = strip_tags(m.group(2) or "").replace("\n", " ").strip()
        if url not in seen:
            seen[url] = len(out); out.append([url, text])
        elif text and len(text) > len(out[seen[url]][1]):
            out[seen[url]][1] = text
    return [tuple(x) for x in out[:limit]]


def _meta(page, *names):
    for n in names:
        m = (re.search(r'<meta[^>]+(?:property|name)=["\']%s["\'][^>]+content=["\']([^"\']*)' % re.escape(n), page, re.I)
             or re.search(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']%s["\']' % re.escape(n), page, re.I))
        if m and m.group(1).strip():
            return html.unescape(m.group(1)).strip()
    return ""


def parse_article(page, url, src, hint=""):
    """Заголовок, текст, дата и картинка статьи. hint — заголовок со страницы-списка, если статья закрыта или без заголовка."""
    title = _meta(page, "og:title", "twitter:title", "ArticleTitle")
    if not title:
        m = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S | re.I) or re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
        title = strip_tags(m.group(1)) if m else ""
    body = re.sub(r"<(script|style|nav|header|footer|aside)\b.*?</\1>", " ", page, flags=re.S | re.I)
    paras = [strip_tags(p) for p in re.findall(r"<p\b[^>]*>(.*?)</p>", body, re.S | re.I)]
    paras = [p for p in paras if len(p) > (20 if src.get("lang") in ("zh", "ja", "ko") else 60)]
    desc = _meta(page, "og:description", "description")
    text = "\n".join(([desc] if desc else []) + paras)[:5000]
    dt = None
    raw = _meta(page, "article:published_time", "og:updated_time", "date", "pubdate", "publishdate", "firstpublishedtime")
    if raw:
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        except Exception:
            dt = None
    title = strip_tags(title)
    locked = re.search(r"\b(log ?in|sign ?in|đăng nhập|access denied)\b", title, re.I) is not None
    short = 4 if src.get("lang") in ("zh", "ja", "ko") else 12
    if hint and (locked or len(title) < short or title.lower() == src["name"].lower()):
        title = hint
        if locked:
            text = ""
    return {"uid": f"{src['id']}:{url}", "source": src["id"], "source_name": src["name"], "lang": src["lang"],
            "title": title[:250], "text": text, "url": url, "date": dt,
            "image": _meta(page, "og:image", "twitter:image") or None}


def url_date(url):
    """Дата из адреса статьи китайских госсайтов: .../t20261217_123.htm, /art/2026/12/17/art_..., /202612/..."""
    m = re.search(r"t(20\d\d)(\d\d)(\d\d)_\d+|/art/(20\d\d)/(\d{1,2})/(\d{1,2})/|/(20\d\d)(\d\d)(\d\d)/", url)
    if not m:
        return None
    y, mo, d = [g for g in m.groups() if g][:3]
    try:
        return datetime(int(y), int(mo), int(d), tzinfo=timezone.utc)
    except ValueError:
        return None


def matches_keywords(item, words):
    """Есть ли в заголовке или тексте хотя бы одно слово из списка."""
    hay = (item.get("title") or "") + "\n" + (item.get("text") or "")
    return any(w in hay for w in words)
