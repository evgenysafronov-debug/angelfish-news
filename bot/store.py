import json, os, re
from . import config

EMPTY = {"seen": [], "titles": [], "init": [], "day": "", "today": [], "digest_day": ""}


def load():
    try:
        with open(config.STATE, encoding="utf-8") as f:
            return {**EMPTY, **json.load(f)}
    except FileNotFoundError:
        return json.loads(json.dumps(EMPTY))


def save(st):
    os.makedirs(config.DATA, exist_ok=True)
    st["seen"], st["titles"] = st["seen"][-5000:], st["titles"][-400:]
    tmp = config.STATE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)
    os.replace(tmp, config.STATE)


def _words(s):
    return {w[:6] for w in re.findall(r"[a-zа-яё0-9]{4,}", s.lower())}


def is_dup(title, titles, thr=0.5):
    a = _words(title)
    return any(a and (b := _words(t)) and len(a & b) / len(a | b) >= thr for t in titles)
