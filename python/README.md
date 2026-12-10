# Python Map Generator

The modules in `python/` generate WALRDLO's isometric city scenes. The public entry point is `map_generator.py`, which coordinates city layout, houses, trees, people, rendering, and export of the person-coordinate JSON.

The renderer places the special `g1` sprite as the positive target. Other person sprites are negative targets. For every rendered person, the JSON sidecar records its grid cell, foot-contact anchor, and visible pixel bounds. The browser uses that information to map clicks to people. The Python package produces pixels and coordinate data; it does not handle browser input or implement the hit-testing interaction.

## Requirements and assets

The repository supports Python 3.10 or later. Pillow is used to load and render PNG files; NumPy is used for pixel and anchor calculations. Both dependencies, along with Flask and Werkzeug, are listed in [`../requirements.txt`](../requirements.txt). From the repository root, install them with:

```powershell
python -m pip install -r requirements.txt
```

Asset paths are resolved relative to the repository root, not relative to the current working directory:

```text
assets/
  houses/
  people/
  urbanObject/
  Levels/
```

`assets/people/g1.png` is required. Other person sprites are candidate ordinary characters. House and urban-object sprites are used by the city and tree rendering stages. `assets/Levels/` contains prepared scenes used by Story mode; those files are separate from the on-demand generator outputs.

## Running the generator

Run commands from the repository root. Without options, `map_generator.py` uses `MAP_CONFIG`:

| Setting | Default |
| --- | --- |
| `map_width`, `map_height` | `35`, `35` |
| `population_density` | `0.9` |
| `seed` | `"random"` |
| `tile_w`, `tile_h` | `32`, `16` |
| `render_scale` | `8.0` |
| `output_path` | Generated PNG destination |

The default run writes a PNG and its matching person-coordinate JSON sidecar in the current directory. The output directory must already exist.

```powershell
python python\map_generator.py
```

The command-line interface can load a JSON configuration and override the seed mode or output paths:

```powershell
python python\map_generator.py --config config.json
python python\map_generator.py --seed-mode daily --output-path output\daily.png --coordinates-output-path output\daily_people.json
python python\map_generator.py --seed-mode random --output-path output\infinite.png --coordinates-output-path output\infinite_people.json
```

`--seed-mode daily` uses the current UTC date as the seed; `--seed-mode random` resolves a fresh random seed. A custom configuration is a JSON object with the map settings, for example:

```json
{
  "map_width": 15,
  "map_height": 15,
  "population_density": 0.9,
  "seed": "demo-map-001",
  "tile_w": 32,
  "tile_h": 16,
  "render_scale": 2.0,
  "output_path": "output/city.png",
  "coordinates_output_path": "output/city_people.json"
}
```

The supported keys are `map_width`, `map_height`, `population_density`, `seed`, `tile_w`, `tile_h`, `render_scale`, `output_path`, and optional `coordinates_output_path`. A seed of `null` resolves to the current UTC date; `"random"` selects a new random seed; any other value is stringified and used deterministically. Relative configuration and output paths are interpreted from the process's current working directory. When the sidecar path is omitted, the generator appends `_people.json` to the PNG basename. The destination directory still needs to exist.

The same operation can be called from Python:

```python
from map_generator import generate_map

result = generate_map({
    "map_width": 15,
    "map_height": 15,
    "population_density": 0.9,
    "seed": "demo-map-001",
    "tile_w": 32,
    "tile_h": 16,
    "render_scale": 2.0,
    "output_path": "output/city.png",
})

print(result["output_path"])
print(result["coordinates_output_path"])
```

`generate_map(config=None, return_seed=False, return_population=False)` always returns the image and sidecar paths. The optional flags also return the resolved seed and/or population matrix.

## Generated files

The PNG is RGBA and includes the rendered terrain and sprites. Its final dimensions depend on the map, tile dimensions, scale, elevations, and sprite extents; they are not simply the map dimensions multiplied by tile size.

The sidecar JSON contains:

- `schema_version` and the resolved `seed`;
- `image.path`, `image.width`, and `image.height`;
- a `people` array with `id`, `character`, `event`, `grid`, `anchor`, and `bounds` for each placed character.

The `anchor` identifies the rendered sprite's foot-contact point in image pixels. `bounds` describes the visible non-transparent rectangle, clipped to the PNG canvas. The positive event belongs to `g1`; other characters receive the negative event. Bounds are not capsule shapes: the game client derives its interactive hit areas from them.

The PNG and JSON are a matched pair. Do not mix outputs from different seeds, configurations, assets, or rendering parameters. Any later resizing or cropping must be accounted for by the consuming application when using the coordinates.

## Generation pipeline and modules

`generate_map()` performs these stages:

1. Validates dimensions and density, then resolves the seed.
2. Builds the landscape matrix and house lookup table.
3. Creates a seeded tree matrix.
4. Places `g1` and ordinary people on eligible, unoccluded cells.
5. Renders the city and records each rendered person's coordinates.
6. Writes the PNG and JSON sidecar.

| Module | Responsibility |
| --- | --- |
| `map_generator.py` | Public entry point, configuration, seed resolution, generation orchestration, and JSON export. |
| `landscape.py` | Combines block placement, sidewalks, crosswalks, plazas, roads, and houses into the terrain matrix. |
| `isolati.py` | Places rectangular city-block clusters and provides road-padding logic. |
| `addonsMap.py` | Adds sidewalks, corners, crosswalks, and plaza cells to the map. |
| `fillHouses.py` | Fills block clusters with house footprints and records their occupied cells. |
| `TreeMap.py` | Places trees deterministically and provides a tree-occlusion mask. |
| `population.py` | Builds occlusion masks and places `g1` and ordinary people. |
| `2dImage.py` | Renders the isometric image and collects person anchors and visible bounds. |
| `calcolo.py` | Scans house/person PNG alpha pixels to calculate bottom-center anchors. |
| `sidewalksMapping.py` | Classifies sidewalk and plaza neighborhoods by orientation and edge. |
| `sidewalk.py` | Renders anti-aliased sidewalk and plaza tile sprites. |
| `colorPalette.py` | Defines the coordinated colors used by map rendering. |
| `utils.py` | Shared asset paths, deterministic hashing, color interpolation, and coordinate helpers. |
| `scalerdown.py` | Standalone image-downscaling utility. Its `__main__` example uses a machine-specific input path; call `downscale_image(input_path, scale, output_path)` with your own paths instead. |

`g1` placement requires a walkable cell. If the sprite is missing or the map has no eligible cell for the target, generation fails rather than silently omitting it.

## Flask integration

The Flask backend launches `map_generator.py` as a separate process. Daily scenes use the current UTC date seed and reuse the generated image/JSON pair for that date. Infinite scenes use a random seed and produce a new pair for each game request. Flask prepares the configured runtime output directory before invoking the generator and serves the images from there. Story mode uses the pre-generated image and JSON files registered in SQLite instead.

See [`../app/README.md`](../app/README.md) for the API, database, and application details.
On Windows, [`../start.bat`](../start.bat) can install the dependencies, initialize Story level data, start the complete Flask application, and open it in a browser.
