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


if __name__ == "__main__":
    unittest.main()
