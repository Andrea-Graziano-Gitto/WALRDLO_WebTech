# Website JavaScript

This document covers the browser scripts in `website/js/`. They connect the frontend to Flask APIs and implement client-side state, game interaction, and time rendering. Most scripts use jQuery for DOM selection and event handling; `api.js` uses `fetch` as the shared HTTP layer.

## Scripts

| Script | Purpose |
| --- | --- |
| `api.js` | Defines `window.walrdloApi`, a shared request interface for levels, mode selection, scenes, game start/completion, Daily leaderboard, authentication, account deletion, and hints. It sends same-origin credentials, requests JSON, and exposes non-success HTTP responses as errors. |
| `script.js` | Initializes the displayed date and home-page account flow. It handles register/login, logout, and account deletion, and can send mode-selection requests for controls marked with `data-mode`. It also initializes the optional map zoom/pan workspace when its expected elements are present. |
| `game.js` | Loads a scene, builds target hit areas from the JSON bounds, handles map zoom and panning, tracks elapsed time, responds to target clicks and hints, displays the completion view, synchronizes completion/rewards, and loads the Daily leaderboard. |
| `wallet.js` | Loads the signed-in user's coin balance, enables or disables Help based on authentication and game state, submits hint purchases, and presents success or error feedback. |
| `level-selector.js` | Requests level metadata and progress, falls back to local level JSON if the API request fails, renders level selection, formats recorded times, and navigates to the selected Story level. |
| `time-format.js` | Renders a centisecond duration as `HH:MM:SS:CC`, with the centisecond digits in a separate `walrdlo-time-centiseconds` span. The associated stylesheet controls that span's relative and minimum font sizes. |

## Loading and shared interfaces

`api.js` is loaded on the pages that need account or game APIs. `time-format.js` must be available before `game.js` and `level-selector.js`; it exposes `window.walrdloTime.render(element, centiseconds)`. The page scripts also expect jQuery to be loaded first.

| Script | HTML references | CSS references |
| --- | --- | --- |
| `api.js` | `html/index.html`, `html/game.html`, `html/level-selector.html` | - |
| `script.js` | `html/index.html` | `css/styles.css` |
| `game.js` | `html/game.html` | `css/game.css`, `css/wallet.css` |
| `wallet.js` | `html/game.html`, `html/level-selector.html` | `css/wallet.css` |
| `level-selector.js` | `html/level-selector.html` | `css/game.css`, `css/level-selector.css`, `css/wallet.css` |
| `time-format.js` | `html/game.html`, `html/level-selector.html` | `css/game.css` |

For Flask endpoints and server-side behavior, see [`../app/README.md`](../app/README.md). For the Python map-generation scripts, see [`../python/README.md`](../python/README.md).
