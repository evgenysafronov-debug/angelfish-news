"""Постоянная работа на сервере: python -m bot.server
Превью 3 свежих постов в «Избранное»: python -m bot.server preview"""
import asyncio, functools, io, logging, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from telethon import TelegramClient
from . import config, llm, sources, store, style

log = logging.getLogger("fish")

# Отдельные пулы потоков: медленные сайты (их много) не должны забирать потоки у публикации.
NET = ThreadPoolExecutor(max_workers=32, thread_name_prefix="net")
PUB = ThreadPoolExecutor(max_workers=4, thread_name_prefix="pub")


async def net(fn, *args, timeout=120):
    loop = asyncio.get_running_loop()
    return await asyncio.wait_for(loop.run_in_executor(NET, functools.partial(fn, *args)), timeout)


async def pub(fn, *args, timeout=150):
    loop = asyncio.get_running_loop()
    return await asyncio.wait_for(loop.run_in_executor(PUB, functools.partial(fn, *args)), timeout)
MSK = timezone(timedelta(hours=3))


class Bot:
    def __init__(self, client, preview=False):
        self.client, self.preview = client, preview
        self.st = store.load()
        self.queue = asyncio.Queue()
        self.last_post = 0.0
        self.channel_username = config.CHANNEL.lstrip("@") if config.CHANNEL.startswith("@") else ""
        self.review = "me"

    # ---------- сбор ----------
    def _accept(self, src, uid, date, first):
        if uid in self.st["seen"]:
            return False
        self.st["seen"].append(uid)
        if first:
            return False
        return date is None or datetime.now(timezone.utc) - date <= timedelta(hours=config.MAX_AGE_HOURS)

    async def poll_tg(self, src):
        first = src["id"] not in self.st["init"] and not self.preview
        msgs = await self.client.get_messages(src["chat"], limit=10 if not self.preview else 3)
        for m in reversed(msgs):
            text = (m.message or "").strip()
            uid = f"{src['id']}:{m.id}"
            if self.preview:
                if not m.fwd_from and len(text) >= 80:
                    await self.queue.put(self._tg_item(src, m, text))
                continue
            if not self._accept(src, uid, m.date, first) or m.fwd_from or len(text) < 80:
                continue
            await self.queue.put(self._tg_item(src, m, text))
        if first:
            self.st["init"].append(src["id"]); store.save(self.st)

    def _tg_item(self, src, m, text):
        title = text.split("\n", 1)[0][:200]
        return {"uid": f"{src['id']}:{m.id}", "source_name": src["name"], "lang": src["lang"], "title": title,
                "text": text, "url": f"https://t.me/{src['chat']}/{m.id}", "msg": m if m.photo else None}

    async def poll_rss(self, src):
        first = src["id"] not in self.st["init"] and not self.preview
        page = await net(sources.fetch, src["url"])
        items = sorted(sources.parse_rss(page, src), key=lambda x: x["date"] or datetime.now(timezone.utc))
        if self.preview:
            items = items[-1:]
        for it in items:
            if self.preview or self._accept(src, it["uid"], it["date"], first):
                it["msg"] = None
                await self.queue.put(it)
        if first:
            self.st["init"].append(src["id"]); store.save(self.st)

    async def poll_html(self, src):
        first = src["id"] not in self.st["init"] and not self.preview
        page = await net(sources.fetch, src["url"])
        links = sources.list_items(page, src)
        if not links:
            log.warning("[%s] на странице не нашлось ссылок на новости", src["id"])
        if self.preview:
            links = links[:1]
        anyorder = src.get("anyorder")                   # порталы, где новости не по порядку: судим по дате в адресе
        # Список идёт от новых к старым: всё, что ниже первой уже виденной ссылки, — старое, только запоминаем.
        seen_pos = [i for i, (u, _) in enumerate(links) if f"{src['id']}:{u}" in self.st["seen"]]
        cut = seen_pos[0] if seen_pos else len(links)
        taken = 0
        for i, (url, hint) in reversed(list(enumerate(links))):   # сначала более старые
            uid = f"{src['id']}:{url}"
            if not self.preview:
                if uid in self.st["seen"]:
                    continue
                if anyorder and not first and taken >= config.ANYORDER_MAX_PER_POLL:
                    continue                             # остальное — в следующий проход, не запоминаем
                self.st["seen"].append(uid)
                if first:
                    continue                             # первый запуск: старое только запоминаем
                if anyorder:
                    ud = sources.url_date(url)
                    if ud and datetime.now(timezone.utc) - ud > timedelta(hours=config.MAX_AGE_HOURS):
                        continue
                    taken += 1
                elif i > cut or i >= config.MAX_NEW_PER_POLL:
                    continue                             # ниже виденных или не из 5 самых свежих: только запоминаем
            try:
                art = sources.parse_article(await net(sources.fetch, url), url, src, hint)
            except Exception as e:
                log.info("[%s] статья не открылась: %s", src["id"], e); continue
            if not art["title"]:
                log.info("[%s] без заголовка: %s", src["id"], url); continue
            if art["date"] and datetime.now(timezone.utc) - art["date"] > timedelta(hours=config.MAX_AGE_HOURS):
                log.info("[%s] старая (%s): %s", src["id"], art["date"].date(), art["title"][:60]); continue
            words = {"fishery": config.FISHERY_WORDS_ZH}.get(src.get("keywords"))
            if words and not sources.matches_keywords(art, words):
                log.info("[%s] не про рыбу: %s", src["id"], art["title"][:60]); continue
            log.info("[%s] новая: %s", src["id"], art["title"][:70])
            art["msg"] = None
            await self.queue.put(art)
        if first:
            self.st["init"].append(src["id"])
        store.save(self.st)

    async def poll(self, src):
        kind = src["kind"]
        return await (self.poll_tg(src) if kind == "tg" else self.poll_rss(src) if kind == "rss" else self.poll_html(src))

    async def watcher(self, src):
        every = {"tg": config.TG_POLL_SEC, "rss": config.RSS_POLL_SEC}.get(src["kind"], config.HTML_POLL_SEC)
        while True:
            try:
                await self.poll(src)
            except Exception as e:
                log.warning("[%s] ошибка: %s", src["id"], e)
            await asyncio.sleep(every)

    # ---------- публикация ----------
    async def build(self, item):
        sid = item.get("source", "?")
        if store.is_dup(item["title"], self.st["titles"]):
            log.info("[%s] дубль: %s", sid, item["title"][:70]); return None
        try:
            rw = await pub(llm.rewrite, item) or llm.fallback(item)
        except Exception as e:
            log.warning("[%s] ИИ недоступен (%s): %s", sid, e, item["title"][:60])
            rw = llm.fallback(item)
        self.st["titles"].append(item["title"])
        if rw["skip"]:
            log.info("[%s] пропуск ИИ: %s", sid, item["title"][:70]); return None
        if rw["title"] and store.is_dup(rw["title"], self.st["titles"][:-1]):
            log.info("[%s] дубль по переводу: %s", sid, rw["title"][:70]); return None
        self.st["titles"].append(rw["title"] or item["title"])
        return rw["title"] or item["title"], style.render(rw["post"]) + style.footer(item)

    async def photo(self, item):
        try:
            if item.get("msg"):
                data = await self.client.download_media(item["msg"], bytes)
            else:
                url = item.get("image") or await pub(sources.og_image, item["url"])
                data = await pub(sources.download, url) if url else None
            if data:
                f = io.BytesIO(data); f.name = "photo.jpg"
                return f
        except Exception as e:
            log.info("без фото: %s", e)
        return None

    async def send(self, text, photo=None):
        target = self.review if (config.DRY_RUN or self.preview) else config.CHANNEL
        if photo:
            try:
                return await self.client.send_file(target, photo, caption=text, parse_mode="html")
            except Exception as e:
                log.info("фото не отправилось (%s), шлю текстом", e)
        return await self.client.send_message(target, text, parse_mode="html", link_preview=False)

    async def publisher(self):
        while True:
            item = await self.queue.get()
            try:
                built = await self.build(item)
                if built:
                    wait = config.MIN_GAP_SEC - (asyncio.get_running_loop().time() - self.last_post)
                    if wait > 0 and not self.preview:
                        await asyncio.sleep(wait)
                    title, text = built
                    msg = await self.send(text, await self.photo(item))
                    self.last_post = asyncio.get_running_loop().time()
                    self.today().append({"title": title, "url": item["url"], "mid": msg.id})
                    log.info("опубликовано: %s", title)
                if not self.preview:
                    store.save(self.st)
            except Exception as e:
                log.exception("не удалось опубликовать: %s", e)
            finally:
                self.queue.task_done()

    def today(self):
        day = datetime.now(MSK).date().isoformat()
        if self.st["day"] != day:
            self.st["day"], self.st["today"] = day, []
        return self.st["today"]

    async def digest_loop(self):
        while True:
            now = datetime.now(MSK)
            posts = self.today()
            if (now.hour >= config.DIGEST_HOUR_MSK and self.st["digest_day"] != now.date().isoformat()
                    and len(posts) >= config.DIGEST_MIN_ITEMS):
                await self.send(style.digest(now.date(), posts[-10:], self.channel_username))
                self.st["digest_day"] = now.date().isoformat(); store.save(self.st)
                log.info("дайджест отправлен")
            await asyncio.sleep(60)


async def review_target(client):
    """Куда слать посты в режиме проверки: группа из PREVIEW_CHAT или «Избранное»."""
    name = config.PREVIEW_CHAT
    if not name:
        return "me"
    if name.startswith(("@", "http", "t.me")) or name.lstrip("-").isdigit():
        return int(name) if name.lstrip("-").isdigit() else name
    async for d in client.iter_dialogs():
        if (d.name or "").strip().lower() == name.strip().lower():
            log.info("группа проверки: %s", d.name)
            return d.entity
    log.warning("группа «%s» не найдена, шлю в «Избранное»", name)
    return "me"


async def run(preview=False):
    client = TelegramClient(config.SESSION, config.API_ID, config.API_HASH)
    await client.connect()
    if not await client.is_user_authorized():
        sys.exit("Сначала войди в аккаунт: python -m bot.login")
    bot = Bot(client, preview)
    bot.review = await review_target(client)
    if preview:
        for src in config.SOURCES:
            try:
                await bot.poll(src)
            except Exception as e:
                log.warning("[%s] ошибка: %s", src["id"], e)
        pub = asyncio.create_task(bot.publisher())
        await bot.queue.join(); pub.cancel()
        print("Готово: посты в «Избранном»"); return
    log.info("старт, канал %s%s", config.CHANNEL, " (проверка: посты идут в группу/«Избранное»)" if config.DRY_RUN else "")
    tasks = [bot.watcher(s) for s in config.SOURCES] + [bot.publisher(), bot.digest_loop()]
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%d.%m %H:%M:%S")
    logging.getLogger("telethon").setLevel(logging.WARNING)
    asyncio.run(run(preview="preview" in sys.argv[1:]))
