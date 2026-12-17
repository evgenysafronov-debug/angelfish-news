"""Пересказ новости в стиле канала (Claude API)."""
import json, re, urllib.request
from . import config, style

PROMPT = """Ты редактор русскоязычного Telegram-канала о МИРОВОМ рынке рыбы и морепродуктов для оптовиков, импортёров, ритейла и HoReCa.
Источники иностранные (английский, испанский, вьетнамский, индонезийский, китайский) — переводишь и пересказываешь по-русски.
Пишешь в фирменном стиле канала: коротко, живо, как новость в ленте, без канцелярита.

ПРИМЕРЫ ПОСТОВ КАНАЛА (именно так выглядит стиль):
---
{{bolt}} <b>НОВОСТНАЯ ЛЕНТА</b>

Только что на форуме <b>Blockchain Life 2026 Дуров</b> объявил о запуске ленты новостей в <b>Telegram</b> {{shock}}
---
{{fire}} <b>Скорость мессенджера выросла в несколько раз</b> — Дуров на <b>Blockchain Life 2026</b>

<b>2,5 млрд юзеров в Telegram</b> 😳
---
{{gem}} <b>СТЕЙКИНГ GRAM</b>

<b>16% годовых прямо в кошельке Telegram</b>
---

ПРАВИЛА:
- Первая строка: эмодзи-ключ в фигурных скобках + пробел + <b>ЗАГОЛОВОК КАПСОМ</b> (2–7 слов).
- Дальше пустая строка и 1–3 короткие строки. Главные цифры, компании, виды рыбы, регионы — <b>жирным</b>.
- Если есть детали или список (цены, квоты, несколько пунктов) — одним блоком <blockquote>…</blockquote>.
- Если новость удивляет (рекорд, обвал, запрет) — в конце строки поставь {{shock}}.
- Только факты из текста, ничего не выдумывай. Пиши по-русски своими словами, не копируй фразы источника.
- Укажи страну/регион новости, можно флагом (🇨🇱 🇻🇳 🇮🇩 🇨🇳 🇳🇴 🇺🇸). Названия компаний оставляй в оригинале латиницей, виды рыбы — по-русски.
- Валюты и цифры сохраняй как в источнике (USD, CLP, тонны).
- Объём до 450 знаков. Без хэштегов, без ссылок и без упоминания источника — подпись добавлю сам.
- Разрешены только теги <b>, <i>, <u>, <blockquote>. Эмодзи-ключи: {keys}. Обычные эмодзи (🐟🦀🦐📉📈🇨🇳) тоже можно, но умеренно.
- skip=true, если новость не про рыбу, морепродукты, водоросли, аквакультуру или рыбную отрасль (например, зерно, мясо,
  сельхозтехника, удобрения, общее фермерство).
- Также skip=true ТОЛЬКО если это: реклама, вакансия, анонс подписки или собственной выставки/мероприятия источника, любительская рыбалка,
  криминал и происшествия, чисто кадровая/наградная новость (назначили, наградили, поздравили) или новость о российском рынке.
  Всё, что касается промысла, аквакультуры, переработки, экспорта/импорта, цен, квот, запретов, сертификации, господдержки отрасли,
  программ министерств и ассоциаций для рыбаков и фермеров, — НЕ пропускай, даже если новость от ведомства.
  Если текста мало (только заголовок) — не пропускай, напиши 1 строку по заголовку.

Источник: {source} (язык: {lang})
Заголовок: {title}
Текст: {text}

Ответ — только JSON: {{"skip": false, "title": "короткий заголовок обычным текстом для дайджеста", "post": "HTML поста"}}"""


def rewrite(item):
    if not config.ANTHROPIC_API_KEY:
        return None
    body = json.dumps({
        "model": config.LLM_MODEL, "max_tokens": 900,
        "messages": [{"role": "user", "content": PROMPT.format(
            keys=", ".join("{" + k + "}" for k in style.EMOJI), source=item["source_name"],
            lang=item["lang"], title=item["title"], text=item["text"][:4000])}],
    }).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, headers={
        "x-api-key": config.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01",
        "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as r:
        data = json.loads(r.read())
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    return parse_reply(text)


def parse_reply(text):
    m = re.search(r"\{.*\}", text, re.S)
    res = json.loads(m.group(0))
    if res.get("skip"):
        return {"skip": True}
    if not res.get("post"):
        raise ValueError("пустой ответ модели")
    return {"skip": False, "title": (res.get("title") or "").strip()[:120], "post": res["post"].strip()}


def fallback(item):
    """Без ИИ: только русские источники — заголовок капсом + выдержка."""
    if item["lang"] != "ru":
        return {"skip": True}
    text = item["text"]
    if text.startswith(item["title"]):
        text = text[len(item["title"]):].strip()
    cut = text[:300].rsplit(" ", 1)[0] + "…" if len(text) > 300 else text
    title = item["title"][:90]
    return {"skip": False, "title": title, "post": "{alert} <b>" + title.upper() + "</b>\n\n" + cut}
