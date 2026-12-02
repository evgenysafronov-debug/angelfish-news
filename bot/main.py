"""Один запуск: собрать новости → отфильтровать → пересказать → опубликовать → дайджест."""
import json, os, re, sys, time
from datetime import datetime, timedelta, timezone
from itertools import zip_longest
from . import config, llm, sources, telegram

STATE = os.environ.get("STATE_FILE", "state.json")
MSK = timezone(timedelta(hours=3))


def load_state():
    try:
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"seen": [], "titles": [], "day": "", "today": [], "digest_day": ""}


def save_state(st):
    st["seen"], st["titles"] = st["seen"][-4000:], st["titles"][-300:]
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)


def words(s):
    return {w[:6] for w in re.findall(r"[a-zа-яё0-9]{4,}", s.lower())}


def is_dup(title, titles):
    a = words(title)
    for t in titles:
        b = words(t)
        if a and b and len(a & b) / len(a | b) >= 0.55:
            return True
    return False


def fallback(item):
    """Без ключа ИИ: русские источники — заголовок + короткая выдержка; английские пропускаем."""
    if item["lang"] != "ru":
        return {"skip": True}
    text = item["text"]
    if text.startswith(item["title"]):
        text = text[len(item["title"]):].strip()
    cut = text[:260].rsplit(" ", 1)[0] + "…" if len(text) > 260 else text
    return {"skip": False, "title": item["title"][:120], "body": cut or item["title"], "tag": "рынок"}


def run(now=None):
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(MSK).date()
    st = load_state()
    if st["day"] != today.isoformat():
        st["day"], st["today"] = today.isoformat(), []

    first_run = not st["seen"]
    per_source = sources.collect(config.SOURCES)
    # по очереди из каждого источника, внутри источника — сначала старые
    for lst in per_source:
        lst.sort(key=lambda x: x["date"] or now)
    queue = [x for row in zip_longest(*per_source) for x in row if x]

    seen, posted = set(st["seen"]), 0
    for item in queue:
        if item["uid"] in seen:
            continue
        fresh = item["date"] is None or now - item["date"] <= timedelta(hours=config.MAX_AGE_HOURS)
        if first_run and posted >= config.MAX_PER_RUN:
            fresh = False                              # первый запуск: остальное помечаем прочитанным
        if not fresh or posted >= config.MAX_PER_RUN:
            if not fresh:
                seen.add(item["uid"]); st["seen"].append(item["uid"])
            continue
        seen.add(item["uid"]); st["seen"].append(item["uid"])
        if is_dup(item["title"], st["titles"]):
            print(f"дубль: {item['title'][:70]}")
            continue
        try:
            rw = llm.rewrite(item) or fallback(item)
        except Exception as e:
            print(f"ИИ недоступен ({e}), публикую без пересказа")
            rw = fallback(item)
        st["titles"].append(item["title"])
        if rw["skip"]:
            print(f"пропуск: {item['title'][:70]}")
            continue
        if is_dup(rw["title"], st["titles"][:-1]):
            continue
        mid = telegram.send(telegram.post_text(item, rw), telegram.post_buttons(item))
        st["titles"].append(rw["title"])
        st["today"].append({"title": rw["title"], "url": item["url"], "src": item["source_name"], "mid": mid})
        posted += 1
        print(f"опубликовано: {rw['title']}")
        save_state(st)
        time.sleep(2)

    if (now.astimezone(MSK).hour >= config.DIGEST_HOUR_MSK and st["digest_day"] != today.isoformat()
            and len(st["today"]) >= config.DIGEST_MIN_ITEMS):
        telegram.send(telegram.digest_text(today, st["today"][-10:]),
                      [[{"text": config.SITE_BUTTON[0], "url": config.SITE_BUTTON[1]}]])
        st["digest_day"] = today.isoformat()
        print("дайджест отправлен")
    save_state(st)
    return posted


if __name__ == "__main__":
    if not config.DRY_RUN and not (config.BOT_TOKEN and config.CHANNEL_ID):
        sys.exit("Нужны BOT_TOKEN и CHANNEL_ID")
    run()
