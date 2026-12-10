# Python Map Generator

This package turns a map configuration into two coordinated files:

1. An isometric PNG containing the generated city and its people.
2. A JSON sidecar containing the resolved generation seed and each rendered person's pixel position and visible sprite bounds.

The JSON is intended to let a consumer place interactive hit areas over people in the PNG. The special sprite `g1` is marked as a positive target; every other person is marked as a negative target. This Python package only generates the image and coordinate data. It does not create capsule colliders or implement click handling.

## Requirements

- Python 3.10 or later.
- Pillow for loading, transforming, and rendering PNG sprites.
- NumPy for calculating sprite anchor points.
- The repository's `assets` directory, including house, person, and urban-object PNGs.

Install the Python dependencies with:

```powershell
python -m pip install Pillow numpy
```

Sprite assets are resolved from the repository root, not relative to the current directory. The expected directories are:

```text
assets/
  houses/
  people/
  urbanObject/
```

The `assets/people` directory must contain `g1.png`. Other PNG files in that directory become possible ordinary people sprites. House and tree sprite files are loaded from their respective asset directories.

## Generate a map from JSON

Run the generator from the repository root and provide a JSON object with the map settings:

```powershell
python python\map_generator.py --config python\map-config.json
```

Example `map-config.json`:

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

`coordinates_output_path` is optional. When omitted, the generator takes the `output_path` without its extension and appends `_people.json` (for example, `city.png` produces `city_people.json`). Output paths are interpreted relative to the process's current working directory. The output directory must already exist.

The same operation is available from Python by passing a dictionary with these settings to `generate_map(config)`. Run the following with the `python` directory on the import path (for example, with the current directory set to `python`):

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
    "coordinates_output_path": "output/city_people.json",
})

print(result["output_path"])
print(result["coordinates_output_path"])
```

### Configuration fields

| Field | Required | Meaning |
| --- | --- | --- |
| `map_width` | Yes | Number of columns in the terrain grid. Must be positive. |
| `map_height` | Yes | Number of rows in the terrain grid. Must be positive. |
| `population_density` | Yes | Probability, from `0` to `1`, of placing an ordinary person on each eligible cell. `g1` is placed separately. |
| `seed` | Yes | A fixed value for repeatable generation, `null` to use the current UTC date, or `"random"` to create a fresh random seed. |
| `tile_w` | Yes | Base width, in pixels, of an isometric terrain tile. |
| `tile_h` | Yes | Base height, in pixels, of an isometric terrain tile. |
| `render_scale` | Yes | Multiplier applied to tile dimensions and rendered details. |
| `output_path` | Yes | Destination path for the PNG. |
| `coordinates_output_path` | No | Destination path for the JSON sidecar; defaults to `<output basename>_people.json`. |

A fixed seed is the recommended choice when the image and its coordinates need to remain a stable pair across runs. Re-use the PNG and JSON produced in the same generation: positions may change when the seed, map settings, assets, or rendering parameters change.

## Output files

### Isometric PNG

The renderer writes an RGBA PNG to `output_path`. The image includes terrain, roads, sidewalks, plazas, houses, trees, and all people in the generated population matrix. Its dimensions are determined by the map grid, tile dimensions, scale, elevations, and sprite extents; they are not simply `map_width * tile_w` by `map_height * tile_h`.

The image uses a transparent background outside the rendered map. Pixel coordinates in the sidecar refer to the PNG's intrinsic pixel dimensions, before any resizing by a consuming application.

### Person-coordinate JSON

The sidecar has this structure:

```json
{
  "schema_version": 1,
  "seed": "demo-map-001",
  "image": {
    "path": "output/city.png",
    "width": 1088,
    "height": 672
  },
  "people": [
    {
      "id": "person-4-7",
      "character": "g1",
      "event": "positive",
      "grid": {
        "row": 4,
        "column": 7
      },
      "anchor": {
        "x": 552,
        "y": 313
      },
      "bounds": {
        "x": 540,
        "y": 285,
        "width": 25,
        "height": 29
      }
    }
  ]
}
```

The numeric values above are illustrative. The generator writes the actual image dimensions and coordinates for each run.

- `schema_version` identifies the JSON layout.
- `seed` is the resolved seed actually used for this generation. It is included even when the configuration used `null` or `"random"`.
- `image.path` is the configured PNG path; `width` and `height` are its actual pixel dimensions.
- `people` contains one entry for every non-empty cell in the population grid that is rendered.
- `id` is stable for the person's map cell (`person-<row>-<column>`).
- `character` is the person sprite asset name without the `.png` extension.
- `event` is `"positive"` only for `g1`; all other character names are `"negative"`.
- `grid.row` and `grid.column` identify the source matrix cell. These are zero-based.
- `anchor.x` and `anchor.y` are the rendered sprite's foot-contact point in PNG pixels.
- `bounds` is the visible, non-transparent sprite bounding rectangle in PNG pixels. `x` and `y` are its top-left corner; `width` and `height` are its dimensions. Bounds are clipped to the image canvas, and the right and bottom edges are exclusive.

Pixel origin `(0, 0)` is the top-left corner of the PNG, with `x` increasing to the right and `y` increasing downwards. A consumer can use `bounds` to derive an appropriate capsule hit area and `event` to select the corresponding positive or negative action. It must account for any scaling or cropping applied to the image when displaying it.

The generated bounds describe the sprite's visible alpha region, not a pre-built capsule shape. The renderer can also draw other objects later in the depth order over part of a person; the sidecar describes the person's sprite placement, not the final set of unobstructed pixels.

## Generation pipeline

`map_generator.generate_map` coordinates the full operation:

1. Validate map dimensions and population density, and resolve the seed.
2. Generate a 2D city matrix and a house lookup table.
3. Generate a tree matrix from the city layout and seed.
4. Generate a population matrix, including exactly one `g1` on a valid walkable cell.
5. Render the terrain and layered sprites to the PNG.
6. Collect each rendered person's pixel anchor and visible bounds, then write the JSON sidecar.
7. Write the resolved seed into the JSON, then return the PNG and JSON paths, plus the seed and/or population matrix if requested.

All matrix-generation stages use the resolved seed to make placements repeatable. A missing `g1` asset or a map with no valid cell for `g1` causes generation to fail with an error instead of silently omitting the special character.

## Python modules

The modules below are listed in the order that their main responsibilities feed the generation pipeline. Several are shared by more than one stage.

### Entry point and city layout

- **`map_generator.py`** — Public orchestration entry point. Defines `MAP_CONFIG` and `generate_map(config=None, return_seed=False, return_population=False)`. It accepts a Python dictionary, writes the PNG and coordinate JSON, and supports `--config <file.json>` when run as a script. Running without `--config` uses `MAP_CONFIG`.
- **`landscape.py`** — Builds the terrain matrix by combining block placement, crosswalks, block-edge sidewalks, plazas, road padding, and houses. It can return both the matrix and `houses_by_cell`.
- **`isolati.py`** — Places rectangular city-block clusters (`O`) using configured shape and spacing constraints. It also provides road-padding logic used while assembling the terrain.
- **`addonsMap.py`** — Adds crosswalk cells, sidewalks around blocks, diagonal sidewalk corners, and plazas to the terrain matrix.
- **`fillHouses.py`** — Fills block clusters with house footprints and preset types. House objects are indexed by occupied grid cells so that placement and rendering can account for multi-cell buildings; unoccupied block cells become inner sidewalk.

### Trees and people

- **`TreeMap.py`** — Creates a tree matrix on eligible sidewalk and plaza cells. It uses configured tree weights, saturation values, and house occlusion to choose tree types deterministically. It also exposes a tree occlusion mask used to keep people from spawning under trees.
- **`population.py`** — Builds house/tree occlusion masks and places ordinary people according to the requested density. It chooses the special `g1` separately from ordinary characters and guarantees one placement when a valid walkable cell exists.

### Rendering support

- **`2dImage.py`** — Main isometric renderer. It calculates tile and sprite positions, loads and scales assets, draws terrain and procedural surface tiles, and depth-orders houses, trees, and people. While drawing each person, it captures the foot anchor and clipped visible alpha bounds that are returned to `map_generator.py` for JSON export.
- **`calcolo.py`** — Scans house and person PNG assets and computes bottom-center anchors from non-transparent pixels. The person anchors are used to place sprites at their feet rather than at their top-left corner.
- **`sidewalksMapping.py`** — Classifies sidewalk and plaza neighborhoods into orientation/edge codes. The renderer uses these masks to select an appropriate procedural tile sprite.
- **`sidewalk.py`** — Renders anti-aliased subdivided sidewalk and plaza tile sprites, including edge profiles and decorative details. `2dImage.py` composes these generated sprites into the map.
- **`colorPalette.py`** — Creates coordinated colors and maps them to terrain, buildings, people, roads, and other visual roles.
- **`utils.py`** — Shared repository/asset path constants, deterministic hashing, color interpolation, and rectangle-coordinate helpers.

`sidewalk.py` also has a standalone demonstration entry point that writes `marciapiede.png`; it is not the full map-generation command.

## Public Python API

```python
from map_generator import generate_map

result = generate_map(config, return_seed=True, return_population=True)
```

The returned dictionary always includes:

- `output_path`: the generated PNG path.
- `coordinates_output_path`: the generated JSON path.

The JSON sidecar always includes the resolved `seed`. When enabled, `return_seed=True` also adds it to the returned dictionary, and `return_population=True` adds the 2D population matrix. The JSON sidecar is generated regardless of these optional return values.

The lower-level `2dImage.generate_iso(...)` function returns a render summary with the final image `width`, `height`, and `people` coordinate records. The orchestration module owns writing that data as JSON.

## Scope and limitations

- This package generates image pixels and metadata only. It does not draw clickable regions, choose an exact capsule geometry, or process interaction events.
- Coordinates use the original PNG pixel space. Any display-size changes must be reflected by the consumer when mapping pointer positions to the image.
- A sprite bounding rectangle is a useful input for a capsule collider, but it is not itself a capsule definition.
- `g1` is the positive target and every non-`g1` person is the negative target. The output contains no per-person client behavior.
- The coordinate JSON and PNG are a matched output pair. Do not mix files generated from different configurations or seeds.
