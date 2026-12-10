# WALRDLO — Flask + SQLite Web Application

Modular **Flask + SQLite** backend serving the existing static **HTML5 / CSS / Vanilla JS** frontend (no Jinja2 templates).

---

## 1. Project Directory Layout

```text
WALRDLO_WebTech/
├── README.md
├── requirements.txt
├── schema.sql                  # SQLite schema (users, levels, user_level_progress, daily_completions)
├── seed.py                     # Populates initial story levels & seed data into SQLite
├── instance/
│   └── walrdlo.sqlite          # SQLite database file (auto-created on init)
├── python/                     # Existing isometric map & people JSON generator
└── app/
    ├── __init__.py             # Flask Application Factory (create_app) & Blueprint registration
    ├── database.py             # SQLite connection helper, schema init, parameterized CRUD queries
    ├── routes.py               # Static HTML & asset serving routes (send_from_directory)
    ├── auth.py                 # Auth Blueprint (/api/auth/*: register, login, logout, me, login_required)
    ├── game_api.py             # Game & Progression Blueprint (/api/levels, /api/game/*, /api/profile)
    └── static/                 # Existing frontend served directly without Jinja2
        ├── html/
        │   ├── index.html
        │   ├── level-selector.html
        │   └── game.html
        ├── css/
        ├── js/
        │   ├── api.js          # Centralized fetch() helper (GET, POST, PUT, DELETE)
        │   ├── script.js
        │   ├── level-selector.js
        │   └── game.js
        ├── data/
        ├── img/
        ├── assets/
        └── uploads/
```

---

## 2. Flask Rules

- **Application Factory & Blueprints**: `app/__init__.py` exposes `create_app()`, configures `SECRET_KEY` and `DATABASE`, registers `routes`, `auth`, and `game_api` Blueprints. No monolithic single-file app.
- **Static HTML Serving (No Jinja2)**: HTML pages (`index.html`, `level-selector.html`, `game.html`) are served cleanly via `send_from_directory` / static routes.
- **Explicit Methods & Typed Converters**: Every API route declares explicit `methods=[...]` (`GET`, `POST`, `PUT`, `DELETE`) and typed URL converters (`<int:level_id>`, `<string:mode>`).
- **Payloads & Status Codes**:
  - JSON payloads parsed via `request.get_json(silent=True)`.
  - Form/multipart uploads handled via `request.form` and `request.files`.
  - Responses returned with `jsonify(...)` and proper HTTP status codes (`200`, `201`, `400`, `401`, `403`, `404`, `409`, `500`).
- **Wallet Help**: `GET /api/auth/me` includes the signed-in user's `coins` balance. `POST /api/profile/help` atomically spends 20 coins or returns `409` with the unchanged balance when funds are insufficient. Successful Help adds 60 seconds to the game timer and blocks completion rewards for that game.
- **Temporary Test Coins**: The `GET`/`POST /api/profile/test-coins` endpoint is for local testing only; the home page does not expose a `+100 Coins` button. The endpoint requires authentication and is available only in Flask debug mode or when `WALRDLO_ENABLE_TEST_COIN_GRANT=1` is set. To remove this temporary feature entirely, remove the `/profile/test-coins` route and `ENABLE_TEST_COIN_GRANT` setting, then remove its tests and this README rule; search for `test-coins`, `test coin grant`, and `ENABLE_TEST_COIN_GRANT` to find every related piece. Keep debug mode off and the environment variable unset in production.

---

## 3. SQLite Rules

- **Centralized Connection & Init**: All database connections, `PRAGMA foreign_keys = ON`, `sqlite3.Row` row factory, and `schema.sql` initialization live in `app/database.py`.
- **Database Location**: By default, user accounts and game progress are stored in `instance/walrdlo.sqlite` on the Flask server. A hosted deployment needs persistent storage for this file; the app does not include an admin UI for browsing user records.
- **Parameterized Queries Only**: Always use `?` placeholders. Never use string concatenation or f-strings in SQL.
- **Strict Constraints**: Every table defines explicit `PRIMARY KEY`, `NOT NULL`, `UNIQUE`, and `FOREIGN KEY` constraints.
- **Transactions & Error Handling**: Call `conn.commit()` on `INSERT`, `UPDATE`, `DELETE`, handle `sqlite3.IntegrityError` cleanly, and always close connections (`teardown_appcontext` / `with`).
- **Password Security**: Hash passwords with `werkzeug.security.generate_password_hash` and verify with `check_password_hash`. Never store plaintext passwords.
- **Account Identity**: Usernames are unique login identifiers; email addresses are not collected or stored.

### Game Progression & Economy Rules
- **User Wallet**: Each user has a `coins` balance (starts at `0`).
- **Story Levels (1–10)**:
  - A new account starts with **Level 1 unlocked (`available`)** and **Levels 2–10 `locked`**.
  - Completing a level for the **first time** awards its coin reward (`+coins` added to `users.coins` once), saves that first completion time, marks it `completed`, and unlocks `level + 1`.
  - Replaying an already-completed level does not change the saved time or award coins again.
- **Daily Mode**:
  - Awards 10 coins on the first completion per `(user_id, daily_date)` and keeps that first completion time; later completions that day do not change the time or award more coins.
- **Endless Mode**:
  - Awards 2 coins for each completed game.
  - Flask invokes `python/map_generator.py` with the existing `MAP_CONFIG`; Daily passes `seed=None`, so the generator uses the current UTC date and reuses that day's generated map.
  - Infinite mode passes `seed="random"` and generates a new PNG and people JSON for each new game. Generated files are stored under `instance/generated_maps/` and served by Flask.

The map generator's runtime dependencies, Pillow and NumPy, are included in `requirements.txt`.

---

## 4. JavaScript & Frontend Rules (No Jinja2)

- Keep existing HTML structure and client-side DOM rendering intact.
- Isolate all HTTP communication in `app/static/js/api.js` using `fetch` (`GET`, `POST`, `PUT`, `DELETE`) with `credentials: 'same-origin'` and JSON headers.
- Replace local/mock arrays and `localStorage` fallbacks with `api.js` calls to Flask JSON endpoints.

---

## 5. Setup & Run Instructions

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Initialize & seed SQLite database
python seed.py

# 4. Run Flask development server
flask --app app --debug run
```
