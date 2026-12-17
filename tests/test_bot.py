import asyncio, os, sys, tempfile, unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bot import config, llm, sources, store, style, server
from telethon.extensions import html as tl_html


class Style(unittest.TestCase):
    def test_render_emoji_and_tags(self):
        out = style.render('{bolt} <b>КВОТЫ НА КРАБА</b>\n\nЦена <b>1 300 ₽/кг</b> {shock}\n<blockquote>а & б</blockquote>')
        self.assertIn('<tg-emoji emoji-id="5305663896357478183">⚡️</tg-emoji>', out)
        self.assertIn("<b>1 300 ₽/кг</b>", out)
        self.assertIn("а &amp; б", out)
        text, ents = tl_html.parse(out)
        self.assertEqual({type(e).__name__ for e in ents},
                         {"MessageEntityCustomEmoji", "MessageEntityBold", "MessageEntityBlockquote"})

    def test_render_strips_bad(self):
        out = style.render('<script>x</script> <b>ok {nope}')
        self.assertNotIn("<script>", out); self.assertNotIn("<b>", out); self.assertNotIn("{nope}", out)

    def test_footer_and_digest(self):
        f = style.footer({"url": "https://t.me/a/1?x=1&y=2", "source_name": "A&B"})
        self.assertIn("x=1&amp;y=2", f)
        d = style.digest(datetime(2026, 12, 2).date(), [{"title": "Минтай +5%", "url": "u", "mid": 7}], "fishchan")
        self.assertIn("ГЛАВНОЕ ЗА 2 ДЕКАБРЯ", d); self.assertIn("https://t.me/fishchan/7", d)
        tl_html.parse(d)


class Logic(unittest.TestCase):
    def test_parse_reply(self):
        r = llm.parse_reply('```json\n{"skip": false, "title": "Минтай", "post": "{fire} <b>МИНТАЙ</b>"}\n```')
        self.assertEqual(r["title"], "Минтай")
        self.assertTrue(llm.parse_reply('{"skip": true}')["skip"])

    def test_fallback(self):
        r = llm.fallback({"lang": "ru", "title": "Цены выросли", "text": "Цены выросли\nНа 5%."})
        self.assertTrue(r["post"].startswith("{alert} <b>ЦЕНЫ ВЫРОСЛИ</b>"))
        self.assertTrue(llm.fallback({"lang": "en", "title": "x", "text": "x"})["skip"])

    def test_dup_foreign(self):
        vi = ["Ngành thủy sản hướng tới mục tiêu xuất khẩu 13 tỷ USD năm 2027",
              "Vấn đề phân vùng và cấp phép khai thác thủy sản ở vùng biển miền Trung",
              "Cần Thơ triển khai dự án thủy sản bền vững tại các vùng nuôi trọng điểm"]
        zh = ["厄瓜多尔虾饲料扩产提速：BioMar首阶段产能提升37%至", "印度虾农被逼到“停养”边缘：成本倒挂难解，2027年投苗季"]
        seen = []
        for t in vi + zh:
            self.assertFalse(store.is_dup(t, seen), t); seen.append(t)
        self.assertTrue(store.is_dup("印度虾农被逼到停养边缘：成本倒挂难解", zh))
        self.assertTrue(store.is_dup("Cần Thơ triển khai dự án thủy sản bền vững tại vùng nuôi trọng điểm", vi))

    def test_list_items_and_locked_article(self):
        src = {"id": "v", "name": "VASEP", "lang": "en", "url": "https://s.vn/shrimp/news", "link": r"/news/[a-z0-9-]+-\d+\.html"}
        page = '<a href="/news/shrimp-prices-up-40079.html"><img src=x></a><a class="t" href="/news/shrimp-prices-up-40079.html">Shrimp prices up</a>'
        self.assertEqual(sources.list_items(page, src), [("https://s.vn/news/shrimp-prices-up-40079.html", "Shrimp prices up")])
        art = sources.parse_article("<title>Login</title><p>" + "x" * 80 + "</p>", "https://s.vn/news/a-1.html", src, "Shrimp prices up")
        self.assertEqual(art["title"], "Shrimp prices up"); self.assertEqual(art["text"], "")

    def test_old_links_below_seen_are_not_posted(self):
        src = {"id": "h", "name": "H", "kind": "html", "lang": "en", "url": "https://h.com/list", "link": r"/a/\d+$"}
        page = "".join(f'<a href="/a/{n}">News {n}</a>' for n in range(40, 0, -1))   # 40 = самая новая
        b = server.Bot.__new__(server.Bot)
        b.preview = False; b.queue = asyncio.Queue()
        b.st = {"seen": [f"h:https://h.com/a/{n}" for n in range(40, 20, -1)], "init": ["h"], "titles": []}
        orig = sources.fetch
        sources.fetch = lambda url, timeout=25: page if url.endswith("list") else "<title>Big news headline here</title><p>" + "t" * 80 + "</p>"
        old_save = store.save; store.save = lambda st: None
        try:
            asyncio.run(b.poll_html(src))
            self.assertEqual(b.queue.qsize(), 0)                    # 20 старых снизу только запомнены
            page = '<a href="/a/42">News 42</a><a href="/a/41">News 41</a>' + page
            asyncio.run(b.poll_html(src))
            self.assertEqual(b.queue.qsize(), 2)                    # а две новые сверху — в очередь
        finally:
            sources.fetch = orig; store.save = old_save

    def test_gov_cn_keywords_and_dates(self):
        src = next(x for x in config.SOURCES if x["id"] == "moa")
        today = datetime.now(timezone.utc).strftime("%Y%m%d"); ym = today[:6]
        page = (f'<a href="./xw/zxfb/{ym}/t{today}_1.htm">渔业</a><a href="/xw/zwdt/202204/t20220415_2.htm">旧</a>'
                f'<a href="https://other.gov.cn/x/{ym}/t{today}_3.htm">外</a><a href="./xw/zxfb/{ym}/t{today}_4.htm">猪</a>')
        self.assertEqual([u for u, _ in sources.list_items(page, src)],
                         [f"https://www.moa.gov.cn/xw/zxfb/{ym}/t{today}_1.htm", "https://www.moa.gov.cn/xw/zwdt/202204/t20220415_2.htm",
                          f"https://www.moa.gov.cn/xw/zxfb/{ym}/t{today}_4.htm"])
        self.assertEqual(sources.url_date("https://a/b/202204/t20220415_2.htm").year, 2022)
        arts = {"1": '<meta name="ArticleTitle" content="福建对虾出口价格上涨"><meta name="PubDate" content="%s 10:00:00"><p>今年南美白对虾出口增加，养殖户收益提高。</p>',
                "4": '<meta name="ArticleTitle" content="生猪价格上涨"><meta name="PubDate" content="%s 10:00:00"><p>生猪出口和进口价格变化，库存增加明显。</p>'}
        b = server.Bot.__new__(server.Bot); b.preview = False; b.queue = asyncio.Queue()
        b.st = {"seen": [], "init": ["moa"], "titles": []}
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        orig, old_save = sources.fetch, store.save
        sources.fetch = lambda url, timeout=25: page if url.endswith(".cn/") else arts[url.rsplit("_", 1)[1].split(".")[0]] % day
        store.save = lambda st: None
        try:
            asyncio.run(b.poll_html(src))
            self.assertEqual(b.queue.qsize(), 1)                    # старая 2022 и свинина отсеяны
            self.assertIn("对虾", b.queue.get_nowait()["title"])
        finally:
            sources.fetch, store.save = orig, old_save

    def test_dup(self):
        self.assertTrue(store.is_dup("Вылов минтая в России вырос на 5%", ["Вылов минтая вырос на 5% в России"]))
        self.assertFalse(store.is_dup("Цены на сельдь снизились", ["Вылов минтая вырос"]))


class FakeClient:
    def __init__(self, msgs):
        self.msgs, self.sent = msgs, []

    async def get_messages(self, chat, limit=10):
        return list(reversed(self.msgs.get(chat, [])))[:limit][::-1][::-1]

    async def send_message(self, target, text, **kw):
        self.sent.append((target, text)); return SimpleNamespace(id=len(self.sent))

    async def send_file(self, target, f, caption="", **kw):
        self.sent.append((target, caption)); return SimpleNamespace(id=len(self.sent))

    async def download_media(self, m, kind):
        return b"img"


def msg(i, text, mins=1, fwd=None, photo=None):
    return SimpleNamespace(id=i, message=text, date=datetime.now(timezone.utc) - timedelta(minutes=mins),
                           fwd_from=fwd, photo=photo)


LONG = "Экспорт крабов в Китай обновил рекорд по итогам октября. " * 3


class Flow(unittest.TestCase):
    def test_first_run_then_new(self):
        with tempfile.TemporaryDirectory() as d:
            config.STATE, config.DATA = os.path.join(d, "s.json"), d
            config.CHANNEL, config.DRY_RUN, config.MIN_GAP_SEC = "@fishchan", False, 0
            src = {"id": "soyuz", "name": "Рыбный союз", "kind": "tg", "chat": "fish_union", "lang": "ru"}
            client = FakeClient({"fish_union": [msg(1, LONG), msg(2, "коротко")]})
            llm.rewrite = lambda item: {"skip": False, "title": item["title"][:40], "post": "{fire} <b>КРАБ</b>\n\nрекорд"}

            async def scenario():
                bot = server.Bot(client)
                await bot.poll_tg(src)                     # первый запуск: всё старое помечено прочитанным
                self.assertEqual(bot.queue.qsize(), 0)
                client.msgs["fish_union"].append(msg(3, "Цены на сельдь снизились на 7% за месяц. " * 3, photo=True))
                client.msgs["fish_union"].append(msg(4, LONG, fwd=True))   # репост — пропуск
                await bot.poll_tg(src)
                self.assertEqual(bot.queue.qsize(), 1)
                pub = asyncio.create_task(bot.publisher())
                await bot.queue.join(); pub.cancel()
                await bot.poll_tg(src)                     # повтор не дублирует
                self.assertEqual(bot.queue.qsize(), 0)
            asyncio.run(scenario())
            self.assertEqual(len(client.sent), 1)
            target, text = client.sent[0]
            self.assertEqual(target, "@fishchan")
            self.assertIn('emoji-id="5388561073022476329"', text)
            self.assertIn("https://t.me/fish_union/3", text)


LIST_PAGE = """<a href="/news/oceanpick-targeting-uk-chippies-with-its-farmed-barramundi">A</a>
<a href="/news/environment-sustainability">cat</a>
<a href="https://www.seafoodsource.com/news/topsail-steamer-opens-internal-dtc-service-plans">B</a>
<a href="/news/oceanpick-targeting-uk-chippies-with-its-farmed-barramundi">A again</a>"""
ART = """<html><head><meta property="og:title" content="Chile salmon exports rise 12%">
<meta property="og:description" content="Exports reached USD 6.1 billion.">
<meta property="article:published_time" content="2026-12-10T08:00:00Z">
<meta property="og:image" content="https://img.example/s.jpg"></head><body><nav><p>menu menu menu menu menu menu menu menu menu menu menu menu</p></nav>
<p>Chilean salmon exports grew 12% in the first ten months of 2026, driven by demand in the US and Brazil.</p></body></html>"""
SRC_HTML = {"id": "seafoodsrc", "name": "SeafoodSource", "kind": "html", "lang": "en",
            "url": "https://www.seafoodsource.com/news", "link": config.SOURCES[1]["link"]}


class Html(unittest.TestCase):
    def test_list_links(self):
        links = sources.list_links(LIST_PAGE, SRC_HTML)
        self.assertEqual(links, ["https://www.seafoodsource.com/news/oceanpick-targeting-uk-chippies-with-its-farmed-barramundi",
                                 "https://www.seafoodsource.com/news/topsail-steamer-opens-internal-dtc-service-plans"])

    def test_article(self):
        a = sources.parse_article(ART, "https://x/1", SRC_HTML)
        self.assertEqual(a["title"], "Chile salmon exports rise 12%")
        self.assertIn("USD 6.1 billion", a["text"]); self.assertIn("Brazil", a["text"]); self.assertNotIn("menu", a["text"])
        self.assertEqual(a["image"], "https://img.example/s.jpg"); self.assertEqual(a["date"].year, 2026)

    def test_html_flow(self):
        with tempfile.TemporaryDirectory() as d:
            config.STATE, config.DATA = os.path.join(d, "s.json"), d
            pages = {"list": LIST_PAGE}
            sources.fetch = lambda url, timeout=25: pages["list"] if url.endswith("/news") else ART.replace("2026-12-10T08:00:00Z", datetime.now(timezone.utc).isoformat())

            async def scenario():
                bot = server.Bot(FakeClient({}))
                await bot.poll_html(SRC_HTML)              # первый запуск — только запоминает
                self.assertEqual(bot.queue.qsize(), 0)
                pages["list"] = '<a href="/news/norway-cod-quota-cut-again-for-2027-season">C</a>' + LIST_PAGE   # новые — сверху
                await bot.poll_html(SRC_HTML)
                self.assertEqual(bot.queue.qsize(), 1)
                item = await bot.queue.get()
                self.assertEqual(item["lang"], "en"); self.assertTrue(item["image"])
            asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
