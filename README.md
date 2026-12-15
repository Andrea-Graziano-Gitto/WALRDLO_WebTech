# WALRDLO

WALRDLO is a browser-based hidden-object game. Players search a crowded isometric city scene for our version of Waldo (`g1`, the positive target). Python generates maps from a collection of visual assets; Flask serves the application and its JSON APIs; SQLite stores accounts, currency, level progress, and daily results.

The project is intended for casual players and puzzle fans looking for short sessions and a repeatable daily challenge. The original proposal combined the visual search mechanics of *Where's Waldo?* with the minimalist presentation and daily challenge concept associated with *Wordle*. The implemented game focuses on finding a character in an image: it does not include Wordle-style word guesses or letter-by-letter feedback.

## Implemented product compared with the proposal

- **Daily challenge:** Players receive the same generated scene for a given UTC date. The proposal specified a date seed in the London timezone; the implementation uses UTC directly, so the shared-scene date can differ around the London daylight-saving transition. One completion is stored per account per day. The current leaderboard ranks that day's saved completion times; it does not accumulate a score across multiple daily challenges.
- **Story mode:** The repository contains ten prepared level scenes with image and JSON data under `assets/Levels`. They are not generated on demand from progressively increasing map-size and crowd-density parameters as proposed. The selector unlocks levels in sequence. Unlocked and completed levels can be replayed, but a replay does not award the level's coins again or replace its recorded first-completion time. Rewards are fixed by level: levels 1-5 award 5 coins each, levels 6-8 award 10, level 9 awards 15, and level 10 awards 20; the reward is not based on completion speed.
- **Endless mode:** Each new game requests a new randomly seeded map and awards 2 coins when completed. It is available from the main menu and is not gated behind Story level 10, unlike the proposal.
- **Hints and currency:** A hint costs 20 coins and focuses the view on a zone around the target. Using a hint adds 60 seconds to the timer and blocks the completion reward for that game. The Daily challenge awards 10 coins on the first completion for an account on that date.
- **Frontend and services:** The frontend is served as static HTML, CSS, and JavaScript, with jQuery used by some client scripts. Flask handles page and asset routes, authentication, and game APIs. SQLite stores game and account data. Daily and Endless scenes are rendered by the Python generator; generated person coordinates support the browser's target hit detection.

## Architecture

```mermaid
%% Reorganized from GitDiagram export for WALRDLO_WebTech
flowchart TD

node_player(("Player"))

subgraph group_browser_ui["Browser UI"]
  direction LR
  node_main_menu["Main Menu<br/>[script.js]"]
  node_wallet_ui["Wallet UI<br/>[wallet.js]"]
  node_level_selector["Level Selector<br/>[level-selector.js]"]
  node_game_screen["Game Screen<br/>[game.js]"]
  node_api_client["API Client<br/>[api.js]"]
end

subgraph group_flask_backend["Flask Backend"]
  direction LR
  node_flask_app{{"Flask App<br/>[__init__.py]"}}
  node_page_routes["Page Routes<br/>[routes.py]"]
  node_auth_api["Auth API<br/>[auth.py]"]
  node_game_api["Game API<br/>[game_api.py]"]
end

subgraph group_city_generator["Procedural City Generator"]
  direction TB

  subgraph group_gen_core["Core & Scene"]
    direction LR
    node_map_generator["Map Generator<br/>[map_generator.py]"]
    node_landscape_gen["Landscape Generator<br/>[landscape.py]"]
    node_scene_renderer["Scene Renderer<br/>[2dImage.py]"]
  end

  subgraph group_gen_urban["Urban & Environment"]
    direction LR
    node_cluster_gen["Cluster Generator<br/>[isolati.py]"]
    node_map_addons["Map Addons<br/>[addonsMap.py]"]
    node_house_fill["House Filling<br/>[fillHouses.py]"]
    node_tree_map["Tree Map<br/>[TreeMap.py]"]
    node_sidewalk_render["Sidewalk Rendering<br/>[sidewalk.py]"]
    node_sidewalk_mapping["Sidewalk Mapping"]
  end

  subgraph group_gen_entities["Entities & Styling"]
    direction LR
    node_population_gen["Population Placement<br/>[population.py]"]
    node_person_anchors["Person Anchors<br/>[calcolo.py]"]
    node_color_palette["Color Palette<br/>[colorPalette.py]"]
  end
end

subgraph group_data_layer["Data and Assets"]
  direction LR
  node_database_layer["Database Layer<br/>[database.py]"]
  node_sqlite_store[("SQLite Store<br/>[schema.sql]")]
  node_story_levels["Story Levels"]
  node_sprite_assets["Sprite Assets"]
end

%% Player -> UI
node_player -->|"plays game"| node_game_screen
node_player -.->|"opens menu"| node_main_menu

%% UI -> Backend
node_game_screen -.->|"calls via HTTP"| node_api_client
node_api_client -.->|"calls via HTTP"| node_game_api
node_level_selector -.->|"calls via HTTP"| node_game_api
node_wallet_ui -.->|"calls via HTTP"| node_auth_api
node_main_menu -.->|"calls via HTTP"| node_auth_api

%% Backend wiring
node_flask_app -->|"registers routes"| node_page_routes
node_flask_app -->|"registers auth"| node_auth_api
node_flask_app -->|"registers game API"| node_game_api
node_page_routes -->|"serves pages"| node_game_screen
node_page_routes -->|"serves assets"| node_story_levels

%% Backend -> Data & Generator
node_auth_api -->|"uses database"| node_database_layer
node_game_api -->|"requires login"| node_auth_api
node_game_api -->|"uses database"| node_database_layer
node_game_api -.->|"requests scene"| node_map_generator
node_database_layer -->|"reads writes"| node_sqlite_store

%% City Generator internal flow
node_map_generator -->|"generates landscape"| node_landscape_gen
node_map_generator -->|"places population"| node_population_gen
node_map_generator -->|"generates trees"| node_tree_map
node_map_generator -.->|"renders scene"| node_scene_renderer

node_landscape_gen -->|"generates clusters"| node_cluster_gen
node_landscape_gen -->|"applies addons"| node_map_addons
node_landscape_gen -->|"fills houses"| node_house_fill

node_tree_map -->|"uses addons"| node_map_addons
node_tree_map -->|"uses houses"| node_house_fill
node_tree_map -->|"uses clusters"| node_cluster_gen

node_population_gen -->|"uses anchors"| node_person_anchors
node_population_gen -->|"uses occlusion"| node_tree_map

node_scene_renderer -->|"renders landscape"| node_landscape_gen
node_scene_renderer -->|"uses placement"| node_population_gen
node_scene_renderer -->|"uses palette"| node_color_palette
node_scene_renderer -->|"uses anchors"| node_person_anchors
node_scene_renderer -->|"uses trees"| node_tree_map
node_scene_renderer -->|"uses sidewalks"| node_sidewalk_render
node_scene_renderer -->|"maps sidewalks"| node_sidewalk_mapping
node_scene_renderer -.->|"uses sprites"| node_sprite_assets

node_sidewalk_render -->|"uses palette"| node_color_palette
node_sidewalk_mapping -->|"uses landscape"| node_landscape_gen

%% Click links
click node_flask_app "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/app/__init__.py"
click node_page_routes "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/app/routes.py"
click node_auth_api "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/app/auth.py"
click node_game_api "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/app/game_api.py"
click node_database_layer "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/app/database.py"
click node_sqlite_store "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/schema.sql"
click node_main_menu "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/website/js/script.js"
click node_api_client "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/website/js/api.js"
click node_game_screen "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/website/js/game.js"
click node_level_selector "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/website/js/level-selector.js"
click node_wallet_ui "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/website/js/wallet.js"
click node_story_levels "https://github.com/andrea-graziano-gitto/walrdlo_webtech/tree/main/assets/Levels"
click node_sprite_assets "https://github.com/andrea-graziano-gitto/walrdlo_webtech/tree/main/assets"
click node_map_generator "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/python/map_generator.py"
click node_landscape_gen "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/python/landscape.py"
click node_cluster_gen "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/python/isolati.py"
click node_map_addons "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/python/addonsMap.py"
click node_house_fill "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/python/fillHouses.py"
click node_tree_map "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/python/TreeMap.py"
click node_population_gen "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/python/population.py"
click node_scene_renderer "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/python/2dImage.py"
click node_person_anchors "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/python/calcolo.py"
click node_color_palette "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/python/colorPalette.py"
click node_sidewalk_render "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/python/sidewalk.py"
click node_sidewalk_mapping "https://github.com/andrea-graziano-gitto/walrdlo_webtech/blob/main/python/sidewalksMapping.py"

%% Styling
classDef toneBlue fill:#dbeafe,stroke:#2563eb,stroke-width:1.5px,color:#172554
classDef toneAmber fill:#fef3c7,stroke:#d97706,stroke-width:1.5px,color:#78350f
classDef toneMint fill:#dcfce7,stroke:#16a34a,stroke-width:1.5px,color:#14532d
classDef toneRose fill:#ffe4e6,stroke:#e11d48,stroke-width:1.5px,color:#881337
classDef toneIndigo fill:#e0e7ff,stroke:#4f46e5,stroke-width:1.5px,color:#312e81

class node_main_menu,node_api_client,node_game_screen,node_level_selector,node_wallet_ui toneBlue
class node_flask_app,node_page_routes,node_auth_api,node_game_api toneAmber
class node_database_layer,node_sqlite_store,node_story_levels,node_sprite_assets toneMint
class node_map_generator,node_landscape_gen,node_cluster_gen,node_map_addons,node_house_fill,node_tree_map,node_population_gen,node_scene_renderer,node_person_anchors,node_color_palette,node_sidewalk_render,node_sidewalk_mapping toneRose
class node_player toneIndigo

```

## Repository overview

- `app/` contains the Flask application, authentication, database operations, page routes, and game APIs.
- `python/` contains the procedural city generator and its rendering and placement modules.
- `website/` contains the browser scripts and frontend resources.
- `assets/` contains reusable map sprites and the prepared Story scenes.
- `schema.sql` defines the SQLite tables; `seed.py` inserts the ten Story level records.
- `run.py` starts the Flask development server directly with Python.
- `start.bat` automates setup, starts Flask, waits for it to respond, and opens the game in a browser on Windows.

## Running locally

From the repository root, create a virtual environment:

```shell
python -m venv .venv
```

Activate it with the appropriate command:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

```shell
# macOS / Linux
source .venv/bin/activate
```

Then install the dependencies, initialize the Story levels (once), and start the app:

```shell
python -m pip install -r requirements.txt
python seed.py
python run.py
```

Open <http://127.0.0.1:5000/> in your browser. Alternatively, on Windows, run `start.bat` to automate dependency installation, initialization, and browser launch.

## Documentation

- [Flask backend](./app/README.md)
- [Python map generator](./python/README.md)
- [Website scripts](./website/README.md)

## Author and Contributions

This project was developed individually by **Andrea Graziano Gitto** (Student ID: `905148`), who was solely responsible for:

- **Frontend:** HTML, CSS, JavaScript/jQuery UI, interactive canvas zoom/pan, target hit detection, and API integration.
- **Backend & Database:** Flask application architecture, routing, authentication, game APIs, SQLite schema, and seeding.
- **Procedural Map Generator:** Python isometric city generation, asset rendering, and entity placement.
- **Testing & Documentation:** Test suite, setup scripts, and project documentation.

