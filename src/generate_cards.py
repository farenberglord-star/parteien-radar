#!/usr/bin/env python3
"""Карточки по партиям из data/polls.json → cards/latest.md и output/latest.json.

Метод (только арифметика, без прогнозов):
  окно A = последние 7 дней до даты отсчёта (включительно), окно B = 7 дней до этого; в каждом окне берётся последний опрос каждого института.
  «Опросы: X–Y%» — минимум и максимум в окне A; среднее — простое среднее по опросам окна A.
  «Сдвиг» = среднее A − среднее B; считается только если в обоих окнах у партии ≥ 2 значений, иначе «н/д».
  null (нет значения) не считается нулём и в среднее не входит.
Запуск: python3 src/generate_cards.py [--date YYYY-MM-DD] [--days 7]
"""
import argparse, json, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARTIES = ["AfD", "CDU/CSU", "SPD", "Grüne", "FDP", "Linke", "BSW"]
DISCLAIMER = "Агрегация публичных опросов. Не рекомендация, не прогноз, не призыв."
MIN_PER_WINDOW = 2


def window(polls, party, start, end):
    """Последний опрос каждого института в окне (институт с двумя публикациями в неделю не получает двойной вес)."""
    latest = {}
    for p in sorted(polls, key=lambda p: p["date"]):
        if start <= dt.date.fromisoformat(p["date"]) <= end and p["values"].get(party) is not None:
            latest[p["institute"].split(" (")[0].lower()] = (p["institute"], p["date"], p["url"], p["values"][party])
    return list(latest.values())


def mean(xs):
    return sum(xs) / len(xs) if xs else None


def card(polls, party, ref, days):
    a = window(polls, party, ref - dt.timedelta(days=days - 1), ref)
    b = window(polls, party, ref - dt.timedelta(days=2 * days - 1), ref - dt.timedelta(days=days))
    va, vb = [x[3] for x in a], [x[3] for x in b]
    shift = round(mean(va) - mean(vb), 2) if len(va) >= MIN_PER_WINDOW and len(vb) >= MIN_PER_WINDOW else None
    return {"party": party, "days": days, "n": len(va), "min": min(va) if va else None, "max": max(va) if va else None,
            "mean": round(mean(va), 2) if va else None, "mean_previous": round(mean(vb), 2) if vb else None, "n_previous": len(vb), "shift_pp": shift,
            "sources": [{"institute": i, "date": d, "url": u, "value": v} for i, d, u, v in sorted(a, key=lambda x: x[1], reverse=True)]}


def fmt(x):
    return ("%g" % x).replace(".", ",")


def md(c):
    if not c["n"]:
        return "[%s] | %d дней\nОпросы: нет данных за период\nСдвиг: н/д\nИсточник: —\n" % (c["party"], c["days"])
    rng = fmt(c["min"]) if c["min"] == c["max"] else "%s–%s" % (fmt(c["min"]), fmt(c["max"]))
    shift = "н/д (мало данных: в окнах %d и %d опросов, нужно ≥ %d)" % (c["n"], c["n_previous"], MIN_PER_WINDOW) if c["shift_pp"] is None \
        else "%s%s п.п." % ("+" if c["shift_pp"] > 0 else ("±" if c["shift_pp"] == 0 else "−"), fmt(abs(c["shift_pp"])))
    src = "; ".join("%s %s" % (s["institute"].split(" (")[0], s["date"]) for s in c["sources"])
    return "[%s] | %d дней\nОпросы: %s%% (среднее %s%% по %d %s)\nСдвиг: %s\nИсточник: %s\n" % (
        c["party"], c["days"], rng, fmt(c["mean"]), c["n"], "источнику" if c["n"] == 1 else "источникам", shift, src)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--date", help="дата отсчёта (по умолчанию сегодня)"); ap.add_argument("--days", type=int, default=7)
    a = ap.parse_args()
    doc = json.loads((ROOT / "data" / "polls.json").read_text(encoding="utf-8")); polls = doc["polls"]
    ref = dt.date.fromisoformat(a.date) if a.date else dt.date.today()
    cards = [card(polls, p, ref, a.days) for p in PARTIES]
    (ROOT / "output").mkdir(exist_ok=True); (ROOT / "cards").mkdir(exist_ok=True)
    (ROOT / "output" / "latest.json").write_text(json.dumps({"reference_date": ref.isoformat(), "window_days": a.days, "disclaimer": DISCLAIMER,
        "method": "mean of polls published in the last N days; shift = mean(last N days) - mean(previous N days), only if >= %d polls in both windows" % MIN_PER_WINDOW,
        "attribution": doc.get("attribution", "Daten von dawum.de (Open Database License (ODbL)) и открытые публикации институтов, см. url в data/polls.json"),
        "cards": cards}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    body = "\n".join(md(c) for c in cards)
    (ROOT / "cards" / "latest.md").write_text("# Parteien-Radar · Bundestag-Sonntagsfrage · на %s\n\n> %s\n\n%s\n---\nМетод и ограничения: см. README. Данные: data/polls.json.\n" % (ref.isoformat(), DISCLAIMER, body), encoding="utf-8")
    print("карточки: %d, дата отсчёта %s" % (len(cards), ref))


if __name__ == "__main__":
    main()
