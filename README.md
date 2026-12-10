# WALRDLO

WALRDLO is a browser-based hidden-object game. Players search a crowded isometric city scene for `g1`, the positive target. Python generates maps from a collection of visual assets; Flask serves the application and its JSON APIs; SQLite stores accounts, currency, level progress, and daily results.

The project is intended for casual players and puzzle fans looking for short sessions and a repeatable daily challenge. The original proposal combined the visual search mechanics of *Where's Waldo?* with the minimalist presentation and daily challenge concept associated with *Wordle*. The implemented game focuses on finding a character in an image: it does not include Wordle-style word guesses or letter-by-letter feedback.

## Implemented product compared with the proposal

- **Daily challenge:** Players receive the same generated scene for a given UTC date. The proposal specified a date seed in the London timezone; the implementation uses UTC directly, so the shared-scene date can differ around the London daylight-saving transition. One completion is stored per account per day. The current leaderboard ranks that day's saved completion times; it does not accumulate a score across multiple daily challenges.
- **Story mode:** The repository contains ten prepared level scenes with image and JSON data under `assets/Levels`. They are not generated on demand from progressively increasing map-size and crowd-density parameters as proposed. The selector unlocks levels in sequence. Unlocked and completed levels can be replayed, but a replay does not award the level's coins again or replace its recorded first-completion time. Rewards are fixed by level: levels 1-5 award 5 coins each, levels 6-8 award 10, level 9 awards 15, and level 10 awards 20; the reward is not based on completion speed.
- **Endless mode:** Each new game requests a new randomly seeded map and awards 2 coins when completed. It is available from the main menu and is not gated behind Story level 10, unlike the proposal.
- **Hints and currency:** A hint costs 20 coins and focuses the view on a zone around the target. Using a hint adds 60 seconds to the timer and blocks the completion reward for that game. The Daily challenge awards 10 coins on the first completion for an account on that date.
- **Frontend and services:** The frontend is served as static HTML, CSS, and JavaScript, with jQuery used by some client scripts. Flask handles page and asset routes, authentication, and game APIs. SQLite stores game and account data. Daily and Endless scenes are rendered by the Python generator; generated person coordinates support the browser's target hit detection.

## Repository overview

- `app/` contains the Flask application, authentication, database operations, page routes, and game APIs.
- `python/` contains the procedural city generator and its rendering and placement modules.
- `website/` contains the browser scripts and frontend resources.
- `assets/` contains reusable map sprites and the prepared Story scenes.
- `schema.sql` defines the SQLite tables; `seed.py` inserts the ten Story level records.
- `tests/` and `app/test_wallet.py` contain backend tests.
- `instance/` is the runtime location for the SQLite database and generated Daily/Endless scene files.

## Documentation

- [Flask backend](./app/README.md)
- [Python map generator](./python/README.md)
- [Website scripts](./website/README.md)
