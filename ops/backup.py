"""Nightly copy of every table, which also keeps the free Supabase project awake.

    python ops/backup.py [--out DIR] [--keep N]

Reads decks, cards, review_stats, irregular_verbs and verbs_governance through
the REST API and writes one JSON file per run: <out>/flashcards-YYYY-MM-DD.json.
A real query every day is what stops Supabase pausing the project after 7 idle
days. Keeps the newest N files (default 60). Exit 1 and a LifeOS fault if a
read fails; the fault clears on the next good run.

Settings from the environment: FLASHCARDS_SUPABASE_URL, FLASHCARDS_SUPABASE_KEY.
"""
import argparse
import datetime
import json
import os
import pathlib
import subprocess
import sys
import urllib.error
import urllib.request

TABLES = ["decks", "cards", "review_stats", "irregular_verbs", "verbs_governance"]
PAGE = 1000
FAULT = pathlib.Path.home() / "projects" / "scribe" / "bin" / "fault"
FAULT_KEY = "flashcards-backup"


def read_table(url: str, key: str, table: str) -> list:
    rows, start = [], 0
    while True:
        req = urllib.request.Request(
            f"{url}/rest/v1/{table}?select=*",
            headers={"apikey": key, "Authorization": f"Bearer {key}",
                     "Range-Unit": "items", "Range": f"{start}-{start + PAGE - 1}",
                     "User-Agent": "flashcards-backup"})
        with urllib.request.urlopen(req, timeout=60) as r:
            page = json.loads(r.read().decode("utf-8"))
        rows.extend(page)
        if len(page) < PAGE:
            return rows
        start += PAGE


def fault(action: str, detail: str = "") -> None:
    if not FAULT.exists():
        return
    args = [str(FAULT), action, FAULT_KEY]
    if action == "raise":
        args += ["Flashcards: nightly backup failed", detail,
                 "--project", "2025-08 Make English flashcards for Даша"]
    try:
        subprocess.run(args, timeout=60, check=False)
    except OSError:
        pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(pathlib.Path.home() / "data" / "flashcards-backups"))
    ap.add_argument("--keep", type=int, default=60)
    a = ap.parse_args()

    url = os.environ.get("FLASHCARDS_SUPABASE_URL", "").rstrip("/")
    key = os.environ.get("FLASHCARDS_SUPABASE_KEY", "")
    if not url or not key:
        print("FLASHCARDS_SUPABASE_URL / FLASHCARDS_SUPABASE_KEY not set", file=sys.stderr)
        return 1

    data = {"taken_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "tables": {}}
    try:
        for t in TABLES:
            data["tables"][t] = read_table(url, key, t)
    except (urllib.error.URLError, OSError, ValueError) as e:
        msg = (f"Flashcards backup failed reading {t}: {e}. If the host does not resolve, "
               f"the free Supabase project is paused: restore it at "
               f"https://supabase.com/dashboard/project/{url.split('//')[-1].split('.')[0]}")
        print(msg, file=sys.stderr)
        fault("raise", msg)
        return 1

    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"flashcards-{datetime.date.today().isoformat()}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)

    for old in sorted(out.glob("flashcards-*.json"))[:-a.keep]:
        old.unlink()

    counts = ", ".join(f"{t} {len(r)}" for t, r in data["tables"].items())
    print(f"{path}: {counts}")
    fault("clear")
    return 0


if __name__ == "__main__":
    sys.exit(main())
