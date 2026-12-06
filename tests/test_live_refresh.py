"""End to end: the open app shows cards added elsewhere (her Claude) without a restart,
never during a study session, and never at the cost of a review still waiting to sync.

    python tests/test_live_refresh.py

Serves this folder locally, opens it in headless Chromium at phone size, and answers
every Supabase request from an in-memory fake, so the real database is never touched.
"""
import functools
import http.server
import json
import re
import sys
import threading
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DECK = "11111111-1111-1111-1111-111111111111"


def card(i, front, back, card_type="flip_type"):
    return {"id": f"00000000-0000-0000-0000-00000000000{i}", "deck_id": DECK, "front": front, "back": back,
            "ease": 2.5, "interval": 1, "reps": 0, "lapses": 0, "grade": None, "due_date": None,
            "last_reviewed": None, "created_at": "2026-12-06T10:00:00Z", "updated_at": "2026-12-06T10:00:00Z",
            "card_type": card_type}


class FakeDB:
    def __init__(self):
        self.decks = [{"id": DECK, "name": "Статьи", "created_at": "2026-12-06T10:00:00Z",
                       "updated_at": "2026-12-06T10:00:00Z"}]
        self.cards = [card(1, "насилие", "violence"), card(2, "предательство", "betrayal", "flip")]
        self.writes = []
        self.offline = False

    def handle(self, route):
        req = route.request
        if self.offline:
            return route.abort()
        u = urlparse(req.url)
        table = u.path.rsplit("/", 1)[-1]
        q = parse_qs(u.query)
        if req.method in ("POST", "PATCH", "DELETE"):
            self.writes.append((req.method, table, req.post_data))
            if table == "cards" and req.method in ("POST", "PATCH") and req.post_data:
                body = json.loads(req.post_data)
                for row in body if isinstance(body, list) else [body]:
                    for c in self.cards:
                        if c["id"] == row.get("id") or ("id" in q and q["id"][0].endswith(c["id"])):
                            c.update({k: v for k, v in row.items() if k in c})
            return route.fulfill(status=201, content_type="application/json", body="[]")
        if table == "decks":
            sel = q.get("select", [""])[0]
            if "cards" in sel:
                body = [{**d, "cards": [c for c in self.cards if c["deck_id"] == d["id"]]} for d in self.decks]
            else:
                body = self.decks
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(body),
                                 headers={"Content-Range": f"0-{len(body)}/{len(body)}"})
        # verb lists and stats: say they are already populated, and empty otherwise
        return route.fulfill(status=200, content_type="application/json", body="[]",
                             headers={"Content-Range": "0-0/111"})


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    handler.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


ok = fails = 0


def check(name, cond, detail=""):
    global ok, fails
    if cond:
        ok += 1
    else:
        fails += 1
        print(f"FAIL {name}\n      {str(detail)[:400]}")


def main():
    srv = serve()
    db = FakeDB()
    url = f"http://127.0.0.1:{srv.server_address[1]}/index.html"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.add_init_script("window.alert = () => {}; window.confirm = () => true;")
        page.route(re.compile(r".*supabase\.co/.*"), db.handle)
        page.goto(url)
        page.wait_for_function("window.app && window.storage && storage.isInitialized", timeout=15000)

        decks = lambda: page.evaluate("storage.decks.map(d => [d.name, d.cards.length])")
        check("the app starts with the database's cards", decks() == [["Статьи", 2]], decks())
        check("'flip only' is read back from the database",
              page.evaluate("storage.decks[0].cards.find(c => c.front === 'предательство').card_type") == "flip",
              page.evaluate("storage.decks[0].cards.map(c => c.card_type)"))

        # Claude adds a card while the app is open on the deck list
        page.evaluate("app.showView('decks')")
        db.cards.append(card(3, "требовать", "to require"))
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        page.wait_for_function("storage.decks[0].cards.length === 3", timeout=5000)
        check("coming back to the app shows the card Claude added", decks() == [["Статьи", 3]], decks())
        page.wait_for_timeout(300)
        check("and the deck list on screen says so", "3" in page.inner_text("#decks-view"),
              page.inner_text("#decks-view")[:300])

        # a deck open on screen is updated in place
        page.evaluate(f"app.openDeck ? app.openDeck('{DECK}') : (app.currentDeck = storage.decks[0], app.showView('deck'))")
        page.wait_for_timeout(300)
        db.cards.append(card(4, "среди", "among"))
        page.evaluate("app.refreshFromServer()")
        page.wait_for_function("document.querySelector('#cards-list').innerText.includes('среди')", timeout=5000)
        check("an open deck shows the new card", "среди" in page.inner_text("#cards-list"))

        # never during study: the session's cards stay; the change lands afterwards
        page.evaluate("app.currentDeck = storage.decks[0]; app.showView('study')")
        db.cards.append(card(5, "общество", "society"))
        page.evaluate("app.refreshFromServer()")
        page.wait_for_timeout(500)
        check("during a study session nothing is replaced", len(page.evaluate("storage.decks[0].cards")) == 4,
              decks())
        check("the change waits", page.evaluate("app.pendingRefresh") is True)
        page.evaluate("app.showView('overview')")
        page.wait_for_function("storage.decks[0].cards.length === 5", timeout=5000)
        check("and lands when the session ends", decks() == [["Статьи", 5]], decks())

        # an offline review still in the queue is never overwritten by a refresh
        page.evaluate("""supabaseService.syncQueue.push({type: 'saveDeck', data: {deck: storage.decks[0], isNew: false},
                          timestamp: Date.now()})""")
        db.offline = True
        db.cards.append(card(6, "среди", "among"))
        page.evaluate("app.refreshFromServer()")
        page.wait_for_timeout(500)
        check("with unsent changes and no network, nothing is replaced", decks() == [["Статьи", 5]], decks())
        db.offline = False
        page.evaluate("app.refreshFromServer()")
        page.wait_for_function("storage.decks[0].cards.length === 6", timeout=5000)
        check("back online: the queue is sent first, then the refresh",
              page.evaluate("supabaseService.syncQueue.length") == 0 and any(w[0] in ("POST", "PATCH") for w in db.writes),
              (page.evaluate("supabaseService.syncQueue.length"), db.writes[-3:]))

        # a deck deleted elsewhere while it is open: back to the deck list, no crash
        page.evaluate("app.currentDeck = storage.decks[0]; app.showView('deck')")
        page.wait_for_timeout(200)
        db.decks, db.cards = [], []
        page.evaluate("app.refreshFromServer()")
        page.wait_for_function("app.getCurrentView() === 'decks'", timeout=5000)
        check("a deck deleted elsewhere closes to the deck list", page.evaluate("app.getCurrentView()") == "decks")

        check("no page errors", not errors, errors)
        browser.close()
    srv.shutdown()
    print(f"\n{ok} passed, {fails} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
