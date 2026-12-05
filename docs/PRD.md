# PRD: Flashcards for Даша

*Written 5 Dec 2026 from the code, the git history and Daniel's notes. The app was started on 10 Aug 2025 (first commit; the app itself from 19 Aug 2025).*

## 1. What it is and why

A light flashcard app on Даша's phone (a PWA: opened from the home screen like an app) for the English words she meets in books, series and lessons.

**The centre is spaced repetition**, not the interface. Each word comes back just before it would be forgotten, so a few minutes a day keep hundreds of words alive. Daniel learned German this way, following *Fluent Forever* (Gabriel Wyner), which is built on Anki. Anki is the best tool for the method, but its interface did not suit Даша. So this app keeps only the central function, the scheduling, and wraps it in a simple interface of its own.

What has to be kept, whatever else changes:
1. **The schedule is the product.** Every review moves the card's next date; nothing (an import, an edit, a redesign, an AI tool) may reset or lose a card's history.
2. **Adding a word must be cheap.** The habit dies when adding is a chore. This is what the Claude tools are for (section 6).
3. **Coming back must feel good.** She uses it in waves; a summer stretch of daily use gave a visible jump. The app should make returning after a gap easy, not punishing.

## 2. The method as the app runs it today (from `js/spaced-repetition.js`, `js/app.js`)

**Algorithm: SM-2** (the original SuperMemo 2, the root of Anki's scheduler).

| Answer | Grade | What happens |
|---|---|---|
| Again | 0 | Fail: repetitions back to 0, lapses +1, next in 1 day |
| Hard | 2 | **Also a fail** (same as Again), ease drops more |
| Good | 3 | Pass: 1st pass → 1 day, 2nd → 6 days, then interval × ease |
| Easy | 5 | Pass, same intervals, ease grows |

- Ease starts at 2.5, moves by the SM-2 formula, kept between 1.3 and 5.0. Intervals are in whole days, capped at 100 years.
- Dates are the phone's local date (a midnight bug was fixed in March 2026).
- **A session**: all new cards first, then due and overdue cards, up to 50 per session. No daily limit on new cards.
- **Within a session** a failed card is put back later in the same session until it is answered right (relearning in place).
- **Two ways to answer**: flip the card (see Russian, recall English, grade yourself) or type the English (checked; typing wrong or "Hard" counts as a fail). Each card is "flip only" or "flip and type"; flip-and-type cards get one of the two at random.
- **Direction**: the front is Russian (with a clarifier in brackets when a word has several meanings, e.g. *подходить (об одежде)*), the back is English, verbs with "to". She is asked to produce the English, which is the harder and more useful direction.
- **Streak and calendar**: a day counts when every due card was done; the calendar shows those days green.
- **Built-in lists**: irregular verbs (111) and phrasal/prepositional verbs (235) can be turned into cards.
- **Adding a card**: by hand; a translate button suggests English for a Russian word (MyMemory, a free service); a duplicate warning when the front already exists in any deck.

### Where it differs from Anki (and Fluent Forever)
- **Hard is a fail here.** In Anki, Hard is a pass with a shorter step (×1.2). Today pressing Hard throws a card back to day 1, which punishes honest "I got it, barely" answers.
- **New cards come before reviews, with no daily cap.** Anki shows reviews first and caps new cards (20 a day by default). After a gap with many new words, a session can be all new cards and the reviews pile up, which is exactly when coming back feels heavy.
- **No learning steps in minutes** (Anki: 1 min, 10 min before the first day). The in-session repeat partly covers it.
- **No examples, pictures or sound.** Fluent Forever's core advice is pictures and a personal connection instead of translation, and several cards per word (meaning, spelling, forms). The app has text only.
- Anki has since added FSRS, a newer scheduler that predicts forgetting better than SM-2. Not needed now; noted for later.

## 3. How it is built and hosted

- **App**: plain HTML/CSS/JavaScript, no build step. Hosted free on **GitHub Pages** from this repo's `main`: https://d-lef.github.io/flashcard-webapp/ . A push to `main` is live in about a minute; the service worker version in `sw.js` must be bumped or phones keep the old copy.
- **Data**: **Supabase** free project "Flashcard app for Dasha" (`ysflavogvcdftoguzutz`). Tables: `decks`, `cards` (text and the schedule: ease, interval, reps, lapses, grade, due date, last reviewed), `review_stats` (per day), `irregular_verbs`, `verbs_governance`.
- **On the phone**: a copy of everything in the browser's storage, so the app opens and works when the database is unreachable.
- History: on 11–12 Feb 2026 the data moved to Daniel's server (SQLite + a small API) and back to Supabase the next day.

## 4. Problems found (5 Dec 2026)

**Data and reliability (fix first)**
1. **The database pauses.** Free Supabase projects pause after 7 days without requests, i.e. exactly when Даша takes a break. It was paused on 16 Nov 2026 and many times before. Restorable within 90 days; after that only a download.
2. **No backup of our own.** The only copies are Supabase and her phone.
3. **The database is open to anyone.** The app's key is public in this public repo, and the app works without a login, so anyone who reads the code could read or delete the cards. (To confirm the table rules once the database is back.)
4. **"Flip only" is not saved.** The card type lives only on the phone and is not stored in the database, so after a reload every card is "flip and type" again.
5. A dead server service from the February move kept restarting (fixed 5 Dec 2026).

**Method**
6. Hard counts as a fail (section 2).
7. New cards before reviews, no daily cap on new cards (section 2).

**Experience**
8. Adding words is manual typing on the phone. *(Claude tools, section 6.)*
9. No example sentences; the back has to stay the bare answer because the typing mode checks it.
10. The interface has not changed in a long time; a redesign waits for Daniel's thoughts.
11. The code carries a lot of debugging and test-mode machinery from early development, which makes changes slower and riskier.

## 5. Decision: Supabase or Daniel's server

**Recommendation: stay on Supabase, and add two small jobs on the server**: a daily request that keeps the project awake, and a nightly export of all the data to the server (and Drive).

| | Stay on Supabase + keep-awake + nightly backup | Move to the server |
|---|---|---|
| Works when the coworking loses power | Yes. The app and data don't depend on the server; only the keep-awake and backup skip a night | No. Saving and the Claude tools stop until the server is back (the phone copy keeps study going) |
| Work | Two small scheduled jobs | New API, exposing it to the internet, moving the data, rewriting the app's data layer (tried in Feb 2026 and reverted) |
| Pausing | Solved by the daily request | Gone |
| Backups | Our nightly export | Our nightly backup |
| Cost | Free | Free |
| Risk to her cards | Low | A migration is the riskiest moment for the data |

The server adds no benefit Даша would notice, and costs the one thing that matters: the app working when the server is down. If Supabase ever changes its free tier, the nightly export is the way out.

## 6. Claude tools for Даша

Даша uses Claude in the iPhone app. Her Claude gets four tools, served by her existing LifeOS connector (no new connector to add), reading and writing this app's database directly:

- **cards_view**: her decks and how many cards are new or due; or one deck's cards; or a search before adding.
- **cards_add**: add one or many cards; skips duplicates across all decks and says what it skipped.
- **cards_update**: fix a card's text, move it to another deck, delete it. Never touches the schedule.
- **cards_check**: a tidy-up report: duplicates, empty sides, swapped sides.

The language work is Claude's own, in the app: reading words off a photo of a book page, taking a dictated list, choosing the right meaning, writing the clarifier, splitting one word into several cards for its senses or forms. Design: `docs/prd/0010-cards.md` in the LifeOS repo.

Scenarios:
1. *Photo*: she photographs a page with underlined words → Claude reads them, proposes cards (Russian front with clarifier, English back), checks duplicates, adds them to the book's deck.
2. *Voice*: "add 'to give a lift' and 'passer-by' to Hamlet" → added, or "already in Little Women".
3. *Tidy*: "clean up my cards" → the check report, then fixes she agrees to.
4. *Forms and senses*: "add 'fit'" → Claude asks or proposes one card per sense she means (*подходить (об одежде)*, *помещаться*), not one card with three meanings.

**Not yet**: example sentences need a new field and a small app change (shown after the card is turned), so the typing check still compares only the answer. Waits for Daniel.

## 7. Next, in order
1. Restore the database (Daniel's login) → full export of every table before any change.
2. Keep-awake and nightly backup on the server.
3. Check and lock the database rules (problem 3).
4. Turn on the Claude tools on Даша's connector and test them on her real decks.
5. Method fixes (Hard as a pass, reviews first, a daily cap on new cards) and saving "flip only", after Daniel agrees.
6. Interface: after Daniel's thoughts.
