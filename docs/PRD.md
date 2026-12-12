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
- **A session** ("study all"): today's cards first, then overdue (oldest first), then new cards, up to 50 per session (Daniel, 12 Dec 2026). The Overview tiles start a session of only today's, only overdue or only new cards; her Claude has the same four choices, named in plain words. No daily limit on new cards: if she wants to learn them all at once, nothing stops her (Daniel, 12 Dec 2026). Until 12 Dec new cards came first.
- **Within a session** a failed card is saved as failed at once (back to tomorrow, a lapse) and put back later in the session for practice until answered right; that later answer does not grade it again (since 12 Dec 2026, problem 13).
- **Two ways to answer**: flip the card (see Russian, recall English, grade yourself) or type the English (checked; typing wrong or "Hard" counts as a fail). Card types and activities are separate (Daniel, 12 Dec 2026). Types: "flip only", "flip and type", and **gap** (below). Activities: flip, typing, and studying aloud with Claude. Flip-and-type and gap cards get flip or typing at random in the app. The type is stored, loaded and, since 12 Dec 2026, saved when a card is edited in the app (until then an edit in the app never reached the database).
- **Gap cards** (since 12 Dec 2026): the front is an English sentence with one gap `___` and the Russian of the missing words in parentheses after it; the back is only the missing words. *She ___ (зависит) on her parents.* → *depends*. Turned over, the app shows the whole sentence with the answer in place; typing checks only the missing words; Claude reads it aloud with "blank" and accepts the missing words or the whole sentence. One form per card, so each form has its own statistics. A sentence to translate whole is an ordinary card (Russian sentence → English sentence).
- **Direction**: the front is Russian (with a clarifier in brackets when a word has several meanings, e.g. *подходить (об одежде)*), the back is English, verbs with "to". She is asked to produce the English, which is the harder and more useful direction.
- **Streak and calendar**: a day counts when every card planned for that day was done (overdue cards from earlier days do not hold it back); the calendar shows those days green. Kept as it was on 12 Dec 2026: Daniel would prefer "overdue done too" only if the current rule were different, and with 472 overdue that stricter rule would leave no green day for weeks. Since 12 Dec 2026 a day she studied but did not finish is half green (Даша's old request), with a legend.
- **Statistics through Claude** (12 Dec 2026): on request and at the end of every voice session her Claude gives the numbers (today, tomorrow, overdue left, scheduled later, the next month) and draws her month: the last 30 days (done, partial, none, cards per day) and the next 30 days' load.
- **Built-in lists**: irregular verbs (111) and phrasal/prepositional verbs (235) can be turned into cards.
- **Adding a card**: by hand; a translate button suggests English for a Russian word (MyMemory, a free service); a duplicate warning when the front already exists in any deck.

### Where it differs from Anki (and Fluent Forever)
- **Hard is a fail here.** In Anki, Hard is a pass with a shorter step (×1.2). Today pressing Hard throws a card back to day 1, which punishes honest "I got it, barely" answers.
- ~~New cards come before reviews.~~ Reviews first since 12 Dec 2026 (today's, then overdue), as in Anki. No daily cap on new cards, by Daniel's choice (Anki caps at 20).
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
3. **The database is open to anyone.** The app's key is public in this public repo, and the app works without a login, so anyone who reads the code can read or delete the cards. Confirmed 6 Dec 2026 (a test deck was created and deleted with the public key). Cannot be locked without adding a login to the app; the decision is Daniel's (LifeOS item 1164). Until then the nightly copy limits any loss to one day.
4. ~~"Flip only" is not kept.~~ **Fixed 6 and 12 Dec 2026.** The app neither read the card type back (fixed 6 Dec) nor wrote it when a card was edited (fixed 12 Dec; the 6 Dec note wrongly said it was saved). Cards added through Claude always carried it.
5. A dead server service from the February move kept restarting (fixed 5 Dec 2026).

**Method**
6. Hard counts as a fail (section 2). Kept as it was (Daniel, 12 Dec 2026: keep it unless clearly better). In typing, a near miss is graded Hard; Claude in voice study avoids Hard.
7. ~~New cards before reviews.~~ Fixed 12 Dec 2026: reviews first. No daily cap, on purpose.

**Experience**
8. Adding words is manual typing on the phone. *(Claude tools, section 6.)*
9. No example sentences; the back has to stay the bare answer because the typing mode checks it.
10. The interface has not changed in a long time; a redesign waits for Daniel's thoughts.
11. The code carries a lot of debugging and test-mode machinery from early development, which makes changes slower and riskier.
14. ~~Slow taps, sticky buttons, white strip, double-tap search~~ **Fixed 12 Dec 2026** (Daniel tested on his iPhone):
   - Taps no longer wait for the database: a grade, a save or a delete changes the screen at once, and the write runs in the background, one at a time and in order. A failed write waits in the offline queue, and the live refresh holds off while writes are on their way. Measured on a phone-speed profile (`tests/measure_taps.py`): Good → next card 1.7 s → 15 ms, Save 0.9 s → 16 ms.
   - Hover styles apply only where there is a mouse, so no button stays highlighted after a tap.
   - The status bar strip takes the theme's colour.
   - The theme follows the phone ("Как в системе", the default).
   - Search results are a plain list; one tap opens the card, and Back or Save returns to the results.
   - The card editor fits one screen, with Flip / Flip + type / Gap as one control, also when adding a card.
   - No screen scrolls when its content fits (12 Dec 2026, evening). The page was sized by 100vh, which in an iPhone home-screen app counts the status bar too. On top of that, each screen was its own scroll box inside the page. Now the page is exactly the screen and only the page scrolls, and coming back from a card keeps the place in the deck. Tested: `tests/test_no_scroll.py`, which simulates the iOS quirk; it fails on the old code and passes on the new.
12. ~~Cards added through Claude don't appear in an open app.~~ **Fixed 6 Dec 2026** (Daniel: any data change shows in the interface in real time). The app re-reads the database when it comes back to the screen and every minute while it is on screen. It never changes a study session or a half-filled form; the refresh waits and lands on the next list screen. Changes waiting in the offline queue are sent first, and if they can't be, nothing is replaced. Tested end to end: `tests/test_live_refresh.py`. Supabase's live push (realtime) was not used: it needs a change to the database's settings and gives nothing she would notice over a refresh on return.
13. ~~A forgotten card leaves no trace in the main study mode.~~ **Fixed 12 Dec 2026** (Daniel: a bug, fix it). In the combined mode "Again" or a wrong typed answer only put the card back into the session, and the later right answer graded it Good from its old state, so forgotten words kept growing their intervals and `lapses` never counted them. Now the first answer is the grade; the re-ask is practice. Tested: `tests/test_study.py`.

## 5. Decision: Supabase or Daniel's server

**Decided 6 Dec 2026 (Daniel): stay on Supabase**, with one nightly job on the server that copies every table and so keeps the project awake (`ops/backup.py`, systemd timer `flashcards-backup`, on since 6 Dec 2026; copies in `~/data/flashcards-backups`, newest 60 kept).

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

Даша uses Claude in the iPhone app. Her Claude gets eight tools, served by her existing LifeOS connector (no new connector to add) from Daniel's own server, reading and writing this app's Supabase database directly. Design: `docs/prd/0010-cards.md` in the LifeOS repo.

| Tool | What it does |
|---|---|
| **cards_view** | Her decks with new and due counts; one deck's cards; a search across all decks |
| **cards_add** | Add one or many cards; an irregular or phrasal verb made the app's way (below); duplicates skipped |
| **cards_update** | Fix a card's text, move it to another deck, set flip only / flip and type, delete it. Never touches the schedule |
| **cards_deck** | Create, rename, or delete an empty deck |
| **cards_stats** | Due today, overdue, next 7 days; the hardest cards; days studied and % remembered in the last 30 days |
| **cards_check** | A tidy-up report: duplicates, empty sides, swapped sides |
| **cards_study** | The next cards to study, in the app's order (new first, then due), or only reviews, or only new words |
| **cards_review** | Grade a card she answered (again / hard / good / easy, or undo): the app's SM-2, counted in her statistics, calendar and streak like a review in the app |

The language work is Claude's own, in the app: reading words off a photo, taking a dictated list, choosing the meaning, writing the clarifier.

**Duplicates.** A card is skipped when its front (with its clarifier) or its English back is already in any deck. The same word with another clarifier is added and named (*подходить (о цвете)* next to *подходить (об одежде)*), so Claude can say "you also have…".

**The method, for her Claude.** A short note on how the app schedules (SM-2, what Good/Again do, why daily beats long sessions, and that a card forgotten again and again is usually a card to reword) sits in the connector's instructions, not in a seventh tool: it is a few sentences, so every conversation with the card tools has it without Claude having to fetch it.

### Studying aloud (voice mode in the Claude app), since 12 Dec 2026
Даша can study with her Claude instead of the app: Claude takes a few cards with `cards_study`, says the Russian, she answers in English aloud, Claude judges meaning and form (not accent or a speech-to-text slip), says the right answer, and grades with `cards_review` every 3–5 cards. A card is graded once a day, on her first answer; a forgotten card is asked again at the end for practice (problem 13 is why the app differs). `undo` puts back a misjudged grade. The app sees these reviews as its own: next dates, statistics, calendar, streak. Tested on her database with a temporary card, removed afterwards.

### Structured entry: the app's helpers, through Claude

The app has two helpers for entering words with structure, each backed by a ready list kept in the database:

| Helper in the app | List | What one entry becomes |
|---|---|---|
| **Irregular verbs** | `irregular_verbs`, 111 verbs (infinitive, past simple, past participle, Russian) | **3 cards**: *идти (infinitive)* → *to go*, *идти (past simple)* → *went*, *идти (past participle)* → *gone* |
| **Phrasal verbs** | `verbs_governance`, 235 phrasal and prepositional verbs | **1 card**: its Russian meaning → *to give up* / *to account for something* |

Other entry aids: the translate button (suggests English for a Russian word), the duplicate warning, and each card's type (flip only, or flip and type).

Through Claude: `cards_add` takes `{irregular: "go"}` or `{phrasal: "give up"}` and makes exactly the cards the app makes, from the same lists. An irregular verb missing from the list is added to it when Claude gives its forms, so the list grows and the app's own helper knows the verb too. A verb form card's back may equal another form's (*bent*, *bent*); that is not treated as a duplicate.

**Do the in-app helpers stay? Yes, for now.** They cost nothing to keep, they share the lists the Claude tools now use, and they are the fallback when she adds a word without Claude. Whether to remove them is a question for the interface redesign.

### Scenarios
1. *Photo*: she photographs a page with underlined words → Claude reads them, proposes cards (Russian front with clarifier, English back), checks duplicates, adds them to the book's deck.
2. *Voice*: "add 'to give a lift' and 'passer-by' to Hamlet" → added, or "already in Little Women".
3. *An irregular verb*: "add 'slay'" → three cards (infinitive, past simple, past participle) in the app's format; the verb joins the app's list.
4. *A phrasal verb*: "add 'give up'" → one card from the app's list.
5. *Senses*: "add 'fit'" → Claude proposes one card per sense she means, each with its clarifier, not one card with three meanings.
6. *Fix and move*: "that card about the slippers should say тапки", "move the Alice words to a new deck 'Books'" → edited and moved; the schedule is kept.
7. *Decks*: "rename Сериалы to Series", "make a deck for Little Women", "delete the empty deck".
8. *How am I doing*: "what's due, which words do I keep forgetting?" → today's load, the hardest cards, and proposals to reword them (split, a clearer clarifier, a one-word answer), changed only when she agrees.
9. *Tidy*: "clean up my cards" → the check report, then the fixes she agrees to.

**Where cards come from** (Daniel, 12 Dec 2026): Даша proposes the words. She and Daniel read and watch in English together; she dictates or sends a photo or screenshot, and her Claude makes the word cards. Sometimes Daniel says which grammar or whole-phrase cards to make. Claude may *propose* extra cards for those words (a gap card for a form, the whole phrase, a synonym), and during voice study offers a card when she is stuck on grammar; it never creates them on its own, only what she says yes to. No review step by Daniel.

**Not yet**: example sentences on word cards. Gap cards cover grammar in context for now.

## 7. Next, in order
*Done 12 Dec 2026: studying aloud with her Claude (cards_study, cards_review); gap cards in the app and the tools; reviews before new cards; a forgotten card is saved as forgotten; the card type is saved on edit. Done 6 Dec 2026: restored; full copy taken (13 decks, 516 cards, every February card present); nightly copy on; access checked (open, item 1164); Claude tools live on Даша's connector; the open app refreshes by itself; "flip only" is kept.*
1. A login for the app, if Daniel decides so (problem 3).
2. Small app fixes and removals (proposed to Daniel 12 Dec 2026).
3. Interface: the app stays (Daniel, 12 Dec 2026). Ideas for activities, small delights and thumb-friendly controls were sent to him to pick from; the redesign follows his comments.
