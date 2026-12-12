"""No screen scrolls when its content fits (Daniel, 12 Dec 2026: "Все равно могу скролить зачем-то").

    python tests/test_no_scroll.py

iPhone 14/15 sizes, as a home-screen app (with the iOS 100vh quirk simulated): the safe areas are put into the CSS in place of
env(...) (Chromium has none), once as with the standard status bar (top 0, bottom 34) and
once as with the translucent one (top 47, bottom 34). For each short screen the page must
be no taller than the window; a long deck must still scroll.
"""
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_live_refresh import FakeDB, serve, card  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ok = fails = 0


def check(name, cond, detail=""):
    global ok, fails
    ok, fails = ok + bool(cond), fails + (not cond)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"\n      {detail}"))


def run(p, srv, top, height, theme):
    css = (ROOT / "css/styles.css").read_text(encoding="utf-8")
    css = css.replace("env(safe-area-inset-top)", f"{top}px").replace("env(safe-area-inset-bottom)", "34px")
    if not top:
        # iOS quirk: in a home-screen app with the standard status bar, 100vh is the
        # window plus the status bar (47px). Simulated here, since Chromium has no such bug.
        css = re.sub(r"(?<![\w-])100vh", "calc(100vh + 47px)", css)
    db = FakeDB()
    db.cards = [card(1, "изменять (партнёру)", "to cheat on"), card(2, "She ___ (зависит) on her parents.", "depends", "gap")]
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 390, "height": height}, service_workers="block", has_touch=True,
                        is_mobile=True, color_scheme=theme)
    pg = ctx.new_page()
    pg.route(re.compile(r".*supabase\.co/.*"), db.handle)
    pg.route(re.compile(r".*/css/styles\.css.*"), lambda r: r.fulfill(status=200, content_type="text/css", body=css))
    pg.add_init_script("window.alert = () => {}; window.confirm = () => true;")
    pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/index.html")
    pg.wait_for_function("window.app && storage.isInitialized", timeout=20000)
    over = lambda: pg.evaluate("document.scrollingElement.scrollHeight - window.innerHeight")
    label = f"[{theme}, status bar {'translucent' if top else 'standard'}]"
    screens = [("overview", "app.showView('overview')"), ("decks", "app.showView('decks')"),
               ("settings", "app.showView('settings')"),
               ("deck", "app.currentDeck = storage.decks[0]; app.showView('deck')"),
               ("card editor", "app.currentDeck = storage.decks[0]; app.editCard(storage.decks[0].cards[0].id)"),
               ("gap card editor", "app.currentDeck = storage.decks[0]; app.editCard(storage.decks[0].cards[1].id)"),
               ("new card", "app.currentDeck = storage.decks[0]; app.showNewCardForm()"),
               ("study", "app.currentDeck = storage.decks[0]; app.showView('study'); app.showStudyModeSelection()")]
    for name, js in screens:
        pg.evaluate(js)
        pg.wait_for_timeout(400)
        check(f"{label} {name}: no scroll when it fits", over() <= 0, f"page is {over()}px taller than the screen")
    # a long deck still scrolls
    db.cards = [card(i, f"слово {i}", f"word {i}") for i in range(1, 10)] + \
               [dict(card(9, "x", "y"), id=f"00000000-0000-0000-0000-0000000001{i:02d}") for i in range(30)]
    pg.evaluate("app.showView('overview'); app.refreshFromServer()")
    pg.wait_for_function("storage.decks[0].cards.length > 30", timeout=5000)
    pg.evaluate("app.currentDeck = storage.decks[0]; app.showView('deck')")
    pg.wait_for_timeout(400)
    pg.evaluate("window.scrollTo(0, 400)"); pg.wait_for_timeout(100)
    pg.evaluate("app.editCard(storage.decks[0].cards[20].id)"); pg.wait_for_timeout(200)
    check(f"{label} a card opens at the top", pg.evaluate("window.scrollY") == 0, pg.evaluate("window.scrollY"))
    pg.click("#back-to-deck-from-edit"); pg.wait_for_timeout(300)
    check(f"{label} back from the card keeps the place in the deck", abs(pg.evaluate("window.scrollY") - 400) < 5, pg.evaluate("window.scrollY"))
    check(f"{label} a long deck still scrolls", over() > 0,
          pg.evaluate("[document.body.className, document.scrollingElement.scrollHeight, window.innerHeight, storage.decks[0].cards.length, document.querySelectorAll('#cards-list .card-item').length, app.getCurrentView()]"))
    b.close()


def main():
    srv = serve()
    with sync_playwright() as p:
        run(p, srv, 0, 797, "dark")      # standard status bar: the window starts below it
        run(p, srv, 47, 844, "light")    # translucent: the window is the whole screen
    srv.shutdown()
    print(f"\n{ok} passed, {fails} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
