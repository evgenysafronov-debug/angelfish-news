"""Проверка источников с сервера: python -m bot.check [id ...]

Для каждого источника показывает, открывается ли страница, сколько ссылок нашлось,
самую свежую новость и сколько из найденных бот ещё не видел.
"""
import sys
from . import config, sources, store


def short(s, n=70):
    s = " ".join((s or "").split())
    return s if len(s) <= n else s[:n - 1] + "…"


def check(src, st):
    kind = src["kind"]
    try:
        page = sources.fetch(src["url"])
    except Exception as e:
        return f"❌ {src['id']}: страница не открылась — {short(str(e), 90)}"
    if kind == "rss":
        try:
            items = sources.parse_rss(page, src)
        except Exception as e:
            return f"❌ {src['id']}: RSS не читается — {short(str(e), 90)}"
        if not items:
            return f"⚠️ {src['id']}: RSS пустой"
        new = sum(1 for it in items if it["uid"] not in st["seen"])
        top = max(items, key=lambda x: x["date"].timestamp() if x["date"] else 0)
        return (f"✅ {src['id']}: {len(items)} шт., не виденных {new}; свежая "
                f"{top['date'].strftime('%d.%m %H:%M') if top['date'] else '?'} — {short(top['title'])}")
    if kind != "html":
        return f"·  {src['id']}: тип {kind}, не проверяю"
    links = sources.list_items(page, src)
    if not links:
        return f"⚠️ {src['id']}: страница открылась ({len(page)} симв.), но ссылок на новости нет"
    new = [u for u, _ in links if f"{src['id']}:{u}" not in st["seen"]]
    url, hint = links[0]
    try:
        art = sources.parse_article(sources.fetch(url), url, src, hint)
        info = f"{art['date'].strftime('%d.%m') if art['date'] else 'без даты'} — {short(art['title'])} (текст {len(art['text'])} симв.)"
    except Exception as e:
        info = f"статья не открылась — {short(str(e), 60)}"
    return f"✅ {src['id']}: ссылок {len(links)}, не виденных {len(new)}; первая: {info}"


def main(ids):
    st = store.load()
    print("init:", ", ".join(st["init"]) or "—")
    for src in config.SOURCES:
        if ids and src["id"] not in ids:
            continue
        print(check(src, st), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
