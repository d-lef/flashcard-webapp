"""How long a tap takes to change the screen, on a phone-speed profile.

    python tests/measure_taps.py

CPU slowed 4x (Chrome DevTools throttling) and every database request delayed
400 ms inside the page (a fetch wrapper), about what a phone in Belgrade sees
from Supabase. The page itself records the time from the tap (pointerdown) to
the first frame showing the result, so the test harness adds nothing.
"""
import re
import sys
import time

from playwright.sync_api import sync_playwright

sys.path.insert(0, __file__.rsplit("tests", 1)[0] + "tests")
from test_live_refresh import FakeDB, serve, card  # noqa: E402

DELAY = 0.4


SLOW_FETCH = """(() => { const f = window.fetch.bind(window);
  window.fetch = (...a) => String(a[0] && (a[0].url || a[0])).includes('supabase.co')
      ? new Promise(r => setTimeout(r, %d)).then(() => f(...a)) : f(...a);
  document.addEventListener('pointerdown', () => { window.__t0 = performance.now(); }, true);
})()""" % int(DELAY * 1000)


class SlowDB(FakeDB):
    pass


def measure(page, action, done, label, out):
    page.wait_for_timeout(1500)          # let background work settle, as between two real taps
    page.evaluate("""cond => { window.__done = null; window.__t0 = null;
        const tick = () => { if (window.__t0 !== null && eval(cond)) { window.__done = performance.now(); return; }
                             requestAnimationFrame(tick); };
        requestAnimationFrame(tick); }""", done)
    action()
    page.wait_for_function("window.__done !== null", timeout=10000)
    out[label] = round(page.evaluate("window.__done - window.__t0"))


def main():
    srv = serve()
    db = SlowDB()
    db.cards = [card(i, f"слово {i}", f"word {i}") for i in range(1, 9)]
    for c in db.cards[:5]:
        c.update(reps=2, interval=3, due_date="2026-01-01", last_reviewed="2025-12-29", card_type="flip")
    url = f"http://127.0.0.1:{srv.server_address[1]}/index.html"
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, service_workers="block", has_touch=True, is_mobile=True)
        page = ctx.new_page()
        page.add_init_script("window.alert = () => {}; window.confirm = () => true;")
        page.add_init_script(SLOW_FETCH)
        page.route(re.compile(r".*supabase\.co/.*"), db.handle)
        page.goto(url)
        page.wait_for_function("window.app && storage.isInitialized", timeout=30000)
        cdp = ctx.new_cdp_session(page)
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})

        # search → tap a result → the card opens
        page.evaluate("app.showView('overview')")
        page.fill("#global-search-input", "слово 3")
        page.wait_for_selector(".search-result-item", timeout=5000)
        measure(page, lambda: page.tap(".search-result-item"),
                "app.getCurrentView() === 'edit-card' || document.getElementById('card-stats-modal').classList.contains('active')",
                "search result → card", out)
        page.evaluate("app.hideCardStatsModal && app.hideCardStatsModal()")

        # edit → Save → back on the deck
        page.evaluate("app.currentDeck = storage.decks[0]; app.editCard(storage.decks[0].cards[0].id)")
        page.wait_for_timeout(300)
        page.fill("#edit-card-back-input", "word one")
        measure(page, lambda: page.tap("#save-edited-card"), "app.getCurrentView() !== 'edit-card'", "Save → screen changes", out)

        # study: tap to flip, then a grade → the next card
        page.evaluate("app.currentDeck = storage.decks[0]; app.showView('study'); app.showStudyModeSelection()")
        page.wait_for_timeout(800)
        for i in range(2):
            page.evaluate("app.combinedPairs.forEach(p => p.mode = 'flip'); app.renderCombinedPairInterface()")
            page.wait_for_timeout(500)
            measure(page, lambda: page.tap("#flashcard"), "document.querySelector('#flashcard').classList.contains('flipped')",
                    f"tap card → flipped ({i + 1})", out)
            page.evaluate("window.__idx = app.currentCardIndex")
            measure(page, lambda: page.tap('#good-btn'),
                    "app.currentCardIndex !== window.__idx", f"Good → next card ({i + 1})", out)

        # calendar back one month
        page.evaluate("app.showView('overview')")
        page.wait_for_timeout(500)
        page.evaluate("window.__m = document.getElementById('overview-current-month').textContent")
        measure(page, lambda: page.tap("#calendar-prev-month"),
                "document.getElementById('overview-current-month').textContent !== window.__m", "calendar ‹ → month changes", out)
        b.close()
    srv.shutdown()
    for k, v in out.items():
        print(f"{v:6d} ms  {k}")


if __name__ == "__main__":
    main()
