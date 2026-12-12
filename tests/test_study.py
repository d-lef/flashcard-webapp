"""End to end: studying in the app (12 Dec 2026).

    python tests/test_study.py

- A forgotten card is saved as forgotten on the first answer; getting it right later in
  the same session is practice and does not move it again (PRD problem 13).
- A session takes due cards before new ones.
- A gap card shows the sentence with the answer in place when turned over, and its
  typing mode checks only the missing words.
- The card type is saved when a card is edited, and a gap card stays a gap card.

Same harness as test_live_refresh.py: local server, headless Chromium at phone size,
every Supabase request answered by an in-memory fake.
"""
import json
import re
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, __file__.rsplit("tests", 1)[0] + "tests")
from test_live_refresh import FakeDB, serve, card, DECK  # noqa: E402

ok = fails = 0


def check(name, cond, detail=""):
    global ok, fails
    ok, fails = ok + bool(cond), fails + (not cond)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"\n      {str(detail)[:500]}"))


def main():
    srv = serve()
    db = FakeDB()
    due = card(1, "насилие", "violence", "flip")
    due.update(reps=3, interval=6, ease=2.5, due_date="2026-01-01", last_reviewed="2025-12-26")
    db.cards = [due, card(2, "предательство", "betrayal", "flip")]
    gap = card(3, "She ___ (зависит) on her parents.", "depends", "gap")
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

        order = page.evaluate("spacedRepetition.getCardsForStudy(storage.decks[0], 50).map(c => c.front)")
        check("a session takes due cards before new ones", order == ["насилие", "предательство"], order)
        order = page.evaluate("""(() => { const t = spacedRepetition.getLocalDateString();
            const deck = {cards: [{front: 'new', reps: 0, lapses: 0},
                                  {front: 'old', reps: 2, lapses: 0, due_date: '2026-01-02'},
                                  {front: 'today', reps: 2, lapses: 0, due_date: t},
                                  {front: 'older', reps: 2, lapses: 0, due_date: '2025-12-01'}]};
            return spacedRepetition.getCardsForStudy(deck, 50).map(c => c.front); })()""")
        check("the order is today's, then overdue oldest first, then new", order == ["today", "older", "old", "new"], order)

        # --- problem 13: forget, then get it right later in the session
        page.evaluate("app.currentDeck = storage.decks[0]; app.showView('study'); app.showStudyModeSelection()")
        page.wait_for_timeout(500)
        cur = lambda: page.evaluate("app.combinedPairs[app.currentCardIndex] && app.combinedPairs[app.currentCardIndex].card.front")
        answered_again = False
        for _ in range(8):
            front = cur()
            if front is None:
                break
            page.evaluate("app.flipCard()")
            ans = "again" if front == "насилие" and not answered_again else "good"
            answered_again = answered_again or ans == "again"
            page.evaluate(f"app.answerCard('{ans}')")
            page.wait_for_timeout(450)
        c1 = next(c for c in db.cards if c["front"] == "насилие")
        check("a forgotten card is saved as forgotten: a lapse, reps back to 0, interval 1",
              answered_again and c1["lapses"] == 1 and c1["reps"] == 0 and c1["interval"] == 1, c1)
        check("getting it right later in the session does not grade it again", c1["reps"] == 0, c1)
        c2 = next(c for c in db.cards if c["front"] == "предательство")
        check("a card right the first time is graded as before", c2["reps"] == 1 and c2["interval"] == 1, c2)

        # --- gap cards
        db.cards.append(gap)
        page.evaluate("app.showView('overview'); app.refreshFromServer()")
        page.wait_for_function("storage.decks[0].cards.length === 3", timeout=5000)
        g = "storage.decks[0].cards.find(c => c.card_type === 'gap')"
        page.evaluate(f"app.currentDeck = storage.decks[0]; app.showView('study'); app.renderFlipInterface({g})")
        page.wait_for_timeout(500)
        front = page.inner_text("#card-front")
        back_html = page.inner_html("#card-back")
        check("a gap card's front is the sentence with the gap and the hint", front == "She ___ (зависит) on her parents.", front)
        check("turned over: the whole sentence, the answer in place, the hint gone",
              page.inner_text("#card-back") == "She depends on her parents."
              and '<strong class="gap-answer">depends</strong>' in back_html, back_html)
        page.evaluate(f"app.renderTypingInterface({g})")
        page.wait_for_timeout(500)
        check("typing a gap card checks only the missing words",
              page.evaluate("app.currentAnswer") == "depends"
              and page.evaluate("app.compareAnswers('depends', app.currentAnswer)") == "correct", page.evaluate("app.currentAnswer"))
        check("an ordinary card's back is unchanged",
              page.evaluate("(() => { const el = document.createElement('div'); app.renderCardBack(el, {front: 'a ___ b', back: 'x', card_type: 'flip'}); return el.innerHTML; })()") == "x")

        # --- the card type is saved
        db.writes.clear()
        page.evaluate("app.currentDeck = storage.decks[0]; app.showView('deck')")
        page.evaluate("app.editCard('00000000-0000-0000-0000-000000000002')")
        page.wait_for_timeout(300)
        page.click("#edit-type-segments button[data-type='flip_type']"); page.evaluate("app.saveEditedCard()")
        page.wait_for_timeout(800)
        sent = [json.loads(w[2]) for w in db.writes if w[1] == "cards" and w[0] in ("PATCH", "POST") and w[2]]
        sent = [r for b in sent for r in (b if isinstance(b, list) else [b])]
        check("editing a card saves its type", any(r.get("card_type") == "flip_type" and r.get("front") == "предательство" for r in sent),
              [(r.get("front"), r.get("card_type")) for r in sent])
        db.writes.clear()
        page.evaluate("app.currentDeck = storage.decks[0]; app.showView('deck')")
        page.evaluate("app.editCard('00000000-0000-0000-0000-000000000003')")
        page.wait_for_timeout(300)
        page.evaluate("app.saveEditedCard()")
        page.wait_for_timeout(800)
        sent = [json.loads(w[2]) for w in db.writes if w[1] == "cards" and w[0] in ("PATCH", "POST") and w[2]]
        sent = [r for b in sent for r in (b if isinstance(b, list) else [b])]
        check("an edited gap card stays a gap card", any(r.get("card_type") == "gap" for r in sent),
              [(r.get("front"), r.get("card_type")) for r in sent])

        # --- calendar: done, partial, none
        cls = page.evaluate("""(() => {
            const s = window.statistics || window.statisticsManager || window.stats;
            const el = document.createElement('div');
            s.currentYear = 2026; s.currentMonth = 11;
            s.renderCalendarToContainer(el, [{day: '2026-12-01', reviews: 20, correct: 15, all_due_completed: true},
                                             {day: '2026-12-02', reviews: 3, correct: 2, all_due_completed: false},
                                             {day: '2026-12-03', reviews: 0, correct: 0, all_due_completed: null}], true);
            const days = [...el.querySelectorAll('.calendar-day')].filter(d => !d.classList.contains('header') && !d.classList.contains('other-month'));
            return [1, 2, 3].map(n => days[n - 1].className); })()""")
        check("calendar: a finished day is green, a studied but unfinished day is half green, no study is empty",
              "complete-study" in cls[0] and "partial-study" in cls[1] and "complete-study" not in cls[1]
              and "partial-study" not in cls[2] and "complete-study" not in cls[2], cls)
        check("the calendar has a legend for both", page.locator(".calendar-legend .partial-study").count() == 1
              and page.locator(".calendar-legend .complete-study").count() == 1)

        # --- search: one tap opens the card, Back returns to the results
        page.evaluate("app.showView('overview')")
        page.fill("#global-search-input", "betrayal")
        page.wait_for_selector(".search-result-item", timeout=5000)
        check("search results are a plain list: no icon, no pencil",
              page.locator(".search-result-icon").count() == 0 and page.locator(".search-edit-btn").count() == 0)
        page.click(".search-result-item")
        page.wait_for_timeout(300)
        check("one tap on a result opens the card", page.evaluate("app.getCurrentView()") == "edit-card")
        page.click("#back-to-deck-from-edit")
        page.wait_for_timeout(400)
        check("Back returns to the overview with the results still there",
              page.evaluate("app.getCurrentView()") == "overview"
              and page.input_value("#global-search-input") == "betrayal"
              and page.is_visible(".search-result-item"))
        page.click(".search-result-item"); page.wait_for_timeout(300)
        page.click("#save-edited-card"); page.wait_for_timeout(400)
        check("Save returns there too", page.evaluate("app.getCurrentView()") == "overview" and page.is_visible(".search-result-item"))

        # --- theme: follows the phone by default
        check("the theme follows the phone by default", page.evaluate("settings.settings.theme") == "system"
              and page.input_value("#theme-select") == "system")
        page.emulate_media(color_scheme="dark"); page.wait_for_timeout(200)
        check("the phone switches to dark: the app follows", page.evaluate("document.body.getAttribute('data-theme')") == "dark")
        page.emulate_media(color_scheme="light"); page.wait_for_timeout(200)
        check("and back to light", page.evaluate("document.body.getAttribute('data-theme')") is None)

        # --- no hover styles on touch
        hover_rules = page.evaluate("""[...document.styleSheets].flatMap(ss => { try { return [...ss.cssRules]; } catch (e) { return []; } })
            .filter(r => r.selectorText && r.selectorText.includes(':hover')).length""")
        check("no hover rule applies outside (hover: hover)", hover_rules == 0, hover_rules)

        check("no page errors", not errors, errors)
        browser.close()
    srv.shutdown()
    print(f"\n{ok} passed, {fails} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
