"""Пересказ новости своими словами на русском (Claude API)."""
import json, re, urllib.request
from . import config

PROMPT = """Ты редактор Telegram-канала для B2B-покупателей рыбы и морепродуктов (оптовики, ритейл, HoReCa, переработка) в России.
Источник: {source}. Язык источника: {lang}.

Заголовок: {title}
Текст: {text}

Верни ТОЛЬКО JSON:
{{"skip": true/false, "title": "...", "body": "...", "tag": "..."}}

Правила:
- skip=true, если это реклама, вакансия, анонс собственного мероприятия/подписки источника, любительская рыбалка, криминальная хроника и происшествия, политика без связи с рынком. Если текста нет или он короткий — не пропускай, а напиши 1–2 предложения только по заголовку, без выдуманных деталей.
- title: по-русски, до 90 знаков, конкретно, без кликбейта и без точки в конце.
- body: 2–4 предложения по-русски СВОИМИ словами (не копируй фразы источника): что произошло, цифры, что это значит для рынка. Только факты из текста, ничего не выдумывай.
- tag: одно слово-хэштег без #: цены, вылов, экспорт, импорт, аквакультура, ритейл, переработка, регулирование, Китай, мир, логистика, рынок."""


def rewrite(item):
    if not config.ANTHROPIC_API_KEY:
        return None
    body = json.dumps({
        "model": config.LLM_MODEL, "max_tokens": 700,
        "messages": [{"role": "user", "content": PROMPT.format(
            source=item["source_name"], lang=item["lang"], title=item["title"], text=item["text"][:4000])}],
    }).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, headers={
        "x-api-key": config.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01",
        "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read())
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    return parse_reply(text)


def parse_reply(text):
    m = re.search(r"\{.*\}", text, re.S)
    res = json.loads(m.group(0))
    if res.get("skip"):
        return {"skip": True}
    if not res.get("title") or not res.get("body"):
        raise ValueError("пустой ответ модели")
    return {"skip": False, "title": res["title"].strip()[:120], "body": res["body"].strip()[:900],
            "tag": re.sub(r"[^\wА-Яа-яёЁ]", "", res.get("tag") or "рынок") or "рынок"}
