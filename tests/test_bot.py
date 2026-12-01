import json, os, sys, tempfile, unittest
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ["DRY_RUN"] = "1"
os.environ["CHANNEL_ID"] = "@test_fish"
from bot import config, llm, main, sources, telegram

NOW = datetime(2026, 11, 26, 17, 0, tzinfo=timezone.utc)   # 20:00 МСК
RSS = """<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel><title>t</title>
<item><title>Вылов минтая вырос на 5%</title><link>https://fishnews.ru/news/1</link><guid>https://fishnews.ru/news/1</guid>
<description>&lt;p&gt;Рыбаки добыли 1,9 млн тонн минтая.&lt;/p&gt;</description><pubDate>Thu, 26 Nov 2026 18:09:47 +1000</pubDate></item>
<item><title>Старая новость</title><link>https://fishnews.ru/news/0</link><guid>g0</guid>
<description>x</description><pubDate>Mon, 02 Nov 2026 10:00:00 +1000</pubDate></item></channel></rss>"""
LONG = "Оптовые цены на сельдь снизились на 7% за месяц.<br/>Причина — рост предложения с Дальнего Востока и слабый спрос переработчиков, <b>сообщает</b> аналитический центр. <div class=\"x\">вложенный блок</div> Продолжение текста о ценах."
TG = f"""<div class="tgme_widget_message_wrap js-widget_message_wrap"><div class="tgme_widget_message" data-post="fish_union/100">
<div class="tgme_widget_message_text js-message_text" dir="auto">{LONG}</div>
<time datetime="2026-11-26T10:00:00+00:00" class="time">13:00</time></div></div>
<div class="tgme_widget_message_wrap"><div class="tgme_widget_message" data-post="fish_union/101">
<div class="tgme_widget_message_forwarded_from">Forwarded</div>
<div class="tgme_widget_message_text" dir="auto">{LONG}</div></div></div>
<div class="tgme_widget_message_wrap"><div class="tgme_widget_message" data-post="fish_union/102">
<div class="tgme_widget_message_text" dir="auto">Коротко</div></div></div>"""
SRC_RSS = {"id": "fishnews", "name": "Fishnews", "kind": "rss", "lang": "ru"}
SRC_TG = {"id": "soyuz", "name": "Рыбный союз", "kind": "tg", "lang": "ru"}


class T(unittest.TestCase):
    def test_rss(self):
        it = sources.parse_rss(RSS, SRC_RSS)
        self.assertEqual(len(it), 2)
        self.assertEqual(it[0]["text"], "Рыбаки добыли 1,9 млн тонн минтая.")
        self.assertEqual(it[0]["date"].utcoffset(), timedelta(hours=10))

    def test_tg(self):
        it = sources.parse_tg(TG, SRC_TG)
        self.assertEqual(len(it), 1)                      # репост и короткий пост отброшены
        self.assertEqual(it[0]["url"], "https://t.me/fish_union/100")
        self.assertIn("вложенный блок", it[0]["text"])
        self.assertIn("Продолжение текста", it[0]["text"])
        self.assertEqual(it[0]["title"], "Оптовые цены на сельдь снизились на 7% за месяц.")

    def test_dup(self):
        self.assertTrue(main.is_dup("Вылов минтая в России вырос на 5%", ["Вылов минтая вырос на 5% в России"]))
        self.assertFalse(main.is_dup("Цены на сельдь снизились", ["Вылов минтая вырос на 5%"]))

    def test_llm_parse(self):
        r = llm.parse_reply('```json\n{"skip": false, "title": "Минтай: +5%", "body": "Текст.", "tag": "#вылов"}\n```')
        self.assertEqual(r["tag"], "вылов")
        self.assertTrue(llm.parse_reply('{"skip": true}')["skip"])

    def test_html_escape(self):
        txt = telegram.post_text({"url": "https://a.b/?x=1&y=2", "source_name": "A&B"},
                                 {"title": "5 < 6", "body": "a & b", "tag": "цены"})
        self.assertIn("5 &lt; 6", txt); self.assertIn("x=1&amp;y=2", txt)

    def test_run(self):
        with tempfile.TemporaryDirectory() as d:
            main.STATE = os.path.join(d, "s.json")
            pages = {"rss": RSS, "tg": TG}
            sources.fetch = lambda url, timeout=25: pages["rss" if "rss" in url else "tg"]
            config.SOURCES = [dict(SRC_RSS, url="x/rss"), dict(SRC_TG, url="x/tg")]
            config.MAX_PER_RUN, config.DIGEST_MIN_ITEMS = 1, 2
            sent = []
            telegram.send = lambda text, buttons=None: sent.append(text) or len(sent)
            self.assertEqual(main.run(NOW), 1)            # первый запуск: 1 пост, остальное прочитано
            st = json.load(open(main.STATE, encoding="utf-8"))
            self.assertEqual(len(st["seen"]), 3)
            self.assertEqual(main.run(NOW), 0)            # повтор ничего не дублирует
            # новая запись на следующем запуске → пост + дайджест (2 новости, после 19:00 МСК)
            pages["tg"] = TG.replace("fish_union/100", "fish_union/200").replace("Оптовые цены на сельдь снизились на 7% за месяц", "Экспорт крабов в Китай обновил рекорд по итогам октября")
            self.assertEqual(main.run(NOW), 1)
            self.assertIn("Рыбный дайджест · 26 ноября", sent[-1])
            self.assertIn("https://t.me/test_fish/", sent[-1])
            n = len(sent); main.run(NOW)
            self.assertEqual(len(sent), n)                # дайджест один раз в день


if __name__ == "__main__":
    unittest.main()
