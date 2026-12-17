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


_CJK = r"\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af"


def _words(s):
    """Слова заголовка для сравнения. Латиница/кириллица/вьетнамский — слова от 3 букв (первые 6 букв),
    китайский/японский/корейский — пары соседних иероглифов. Числа не учитываются (годы дают ложные дубли)."""
    s = (s or "").lower()
    out = set()
    for run in re.findall("[%s]+" % _CJK, s):
        out |= {run[i:i + 2] for i in range(len(run) - 1)}
    rest = re.sub("[%s]+" % _CJK, " ", s)
    out |= {w[:6] for w in re.findall(r"[^\W\d_]{3,}", rest)}
    return out


def is_dup(title, titles, thr=0.5):
    a = _words(title)
    if len(a) < 4:
        return False
    for t in titles:
        b = _words(t)
        if len(b) >= 4 and len(a & b) / len(a | b) >= thr:
            return True
    return False
