#!/usr/bin/env python3
"""Сбор опросов Sonntagsfrage (Bundestag) из открытой базы DAWUM и слияние с data/polls.json.

Источник: https://api.dawum.de/  (лицензия ODC-ODbL, ключ не нужен).
Атрибуция при публикации: «Daten von dawum.de (Open Database License (ODbL))».

Запуск:
  python3 src/fetch_polls.py                 # скачать и слить с data/polls.json
  python3 src/fetch_polls.py --file dawum.json  # взять локальный дамп (оффлайн / для проверки)
Если сеть недоступна, data/polls.json остаётся как есть (ручной ввод), скрипт завершится с кодом 0 и предупреждением.
"""
import argparse, json, sys, urllib.request
from pathlib import Path

URL = "https://api.dawum.de/"
POLLS = Path(__file__).resolve().parent.parent / "data" / "polls.json"
# нормализация коротких названий партий DAWUM к нашим именам
PARTY = {"cdu/csu": "CDU/CSU", "union": "CDU/CSU", "spd": "SPD", "grüne": "Grüne", "gruene": "Grüne", "fdp": "FDP",
         "linke": "Linke", "die linke": "Linke", "bsw": "BSW", "afd": "AfD"}
MIN_DATE = "2026-01-01"  # старше не берём: нужен только свежий срез


def load(path):
    if path:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    req = urllib.request.Request(URL, headers={"User-Agent": "parteien-radar/0.1 (open data, ODbL)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def bundestag_polls(db):
    """Формат DAWUM: Parliaments, Institutes, Parties, Surveys{id:{Date, Parliament_ID, Institute_ID, Results{party_id: %}}}."""
    bt = next((k for k, v in db.get("Parliaments", {}).items() if str(v.get("Shortcut", "")).lower() == "bundestag"), None)
    if bt is None:
        raise ValueError("в базе нет Bundestag")
    out = []
    for sid, s in db.get("Surveys", {}).items():
        if str(s.get("Parliament_ID")) != str(bt) or str(s.get("Date", "")) < MIN_DATE:
            continue
        vals = {p: None for p in ("AfD", "CDU/CSU", "SPD", "Grüne", "FDP", "Linke", "BSW")}
        for pid, pct in (s.get("Results") or {}).items():
            name = PARTY.get(str(db.get("Parties", {}).get(str(pid), {}).get("Shortcut", "")).lower())
            if name:
                vals[name] = float(pct)
        inst = db.get("Institutes", {}).get(str(s.get("Institute_ID")), {}).get("Name", "?")
        out.append({"institute": inst, "date": s["Date"], "date_kind": "published", "url": "https://dawum.de/Bundestag/", "values": vals, "dawum_id": str(sid)})
    return out


def merge(old, new):
    """Ручные записи (без dawum_id) сохраняются; записи DAWUM заменяются свежей выгрузкой; дубль институт+дата — приоритет ручной записи."""
    manual = [p for p in old if "dawum_id" not in p]
    seen = {(p["institute"].split(" (")[0].lower(), p["date"]) for p in manual}
    return sorted(manual + [p for p in new if (p["institute"].split(" (")[0].lower(), p["date"]) not in seen], key=lambda p: p["date"], reverse=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--file", help="локальный JSON-дамп DAWUM вместо сети")
    a = ap.parse_args()
    doc = json.loads(POLLS.read_text(encoding="utf-8")) if POLLS.exists() else {"polls": []}
    try:
        new = bundestag_polls(load(a.file))
    except Exception as e:  # сеть закрыта, формат изменился и т.п. — не ломаем ручные данные
        print("ПРЕДУПРЕЖДЕНИЕ: DAWUM недоступен или формат изменился (%s). polls.json не тронут; вводите данные вручную." % e, file=sys.stderr)
        return 0
    doc["polls"] = merge(doc.get("polls", []), new)
    doc["updated"] = max(p["date"] for p in doc["polls"])
    doc["attribution"] = "Daten von dawum.de (Open Database License (ODbL))"
    POLLS.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("polls.json: %d опросов (из DAWUM: %d)" % (len(doc["polls"]), len(new)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
