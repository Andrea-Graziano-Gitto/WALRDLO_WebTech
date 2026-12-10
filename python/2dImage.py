import hashlib
import os
from utils import HOUSES_DIR, PEOPLE_DIR, PROJECT_ROOT
import random
from PIL import Image, ImageDraw, ImageOps
from landscape import generate_landscape, print_landscape
from colorPalette import build_palette_roles, derive_person_color, generate_palette
from calcolo import PERSON_ANCHORS
from population import (
    OCCLUSION_PADDING,
    PEOPLE_OCCLUSION_PADDING,
    generate_occlusion_map,
    generate_population_map,
    print_occlusion,
    print_population,
)
from TreeMap import TREE_CONFIG, generate_tree_map
from sidewalk import (
    PLAZA_DETAILS,
    PLAZA_TYPE_EDGES,
    SIDEWALK_DETAILS,
    generate_plaza_sprites,
    generate_sidewalk_sprites,
)
from sidewalksMapping import generate_region_mask, generate_sidewalks_mask


PALETTE_PAIRS = [("#5b75a5","#202546"), ("#5ba580","#4f7b8d"),("#a55b6b","#945ba5")]
PALETTE_BASE = PALETTE_PAIRS[0][0]
PALETTE = generate_palette(PALETTE_BASE)
PALETTE_ROLES = build_palette_roles(PALETTE_BASE)
#PERSON_PALETTE_BASE = derive_person_color(PALETTE_BASE)  # Colore guida per la palette delle persone
PERSON_PALETTE_BASE =PALETTE_PAIRS[0][1]
PERSON_PALETTE_ROLES = build_palette_roles(PERSON_PALETTE_BASE)
PERSON_WHITE_TINT = PERSON_PALETTE_ROLES["white"]
PERSON_SCALE = 0.9
TREE_SCALE = (1.1, 1.3)
TREE_PALETTE = "people"  # Può essere "buildings" o "people"
VECTOR_COLORS_HEX = {
    name: "#{:02x}{:02x}{:02x}".format(*color)
    for name, color in PALETTE_ROLES.items()
    if name not in ("houses", "people")
}


def hex_to_rgba(h, alpha=255):
    """Convert a hex color string to an (R, G, B, A) tuple."""
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4)) + (alpha,)


def lerp_color(hex_color, factor):
    """Lighten (factor > 1) or darken (factor < 1) a hex color."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return (
        max(0, min(255, int(r * factor))),
        max(0, min(255, int(g * factor))),
        max(0, min(255, int(b * factor))),
        255,
    )


def tint_sprite(sprite, tint_color, white_tint=None):
    """Tint a sprite using the chosen palette while preserving luminance."""
    rgba = sprite.convert("RGBA")
    grayscale = ImageOps.grayscale(rgba)
    shadow_color = tuple(max(0, int(channel * 0.65)) for channel in tint_color)
    tinted_rgb = ImageOps.colorize(
        grayscale,
        black=shadow_color,
        white=tint_color,
    )

    tinted = tinted_rgb.convert("RGBA")
    tinted.putalpha(rgba.getchannel("A"))
    if white_tint is not None:
        white_tinted_rgb = ImageOps.colorize(
            grayscale,
            black=shadow_color,
            white=white_tint,
        )
        white_tinted = white_tinted_rgb.convert("RGBA")
        white_tinted.putalpha(rgba.getchannel("A"))
        white_mask = grayscale.point(
            lambda value: max(0, min(255, round((value - 220) * 25.5)))
        )
        tinted = Image.composite(white_tinted, tinted, white_mask)
    return tinted


def random_house_tint(rng):
    """Return a random tint from the house palette."""
    return rng.choice(PALETTE_ROLES["houses"])


def diamond_coords(sx, sy, half_w, half_h, elev=0):
    """Return the 4 isometric diamond vertex coordinates for a tile."""
    return [
        (sx, sy - half_h - elev),
        (sx + half_w, sy - elev),
        (sx, sy + half_h - elev),
        (sx - half_w, sy - elev),
    ]


def draw_raised_tile(draw, sx, sy, half_w, half_h, elev, base_hex, show_left=True, show_right=True):
    """Draw a raised isometric tile with optional left and right side faces."""
    top_color = lerp_color(base_hex, 1.07)
    right_color = lerp_color(base_hex, 0.90)
    left_color = lerp_color(base_hex, 0.72)

    if elev > 0:
        if show_left:
            left_face = [
                (sx - half_w, sy),
                (sx, sy + half_h),
                (sx, sy + half_h - elev),
                (sx - half_w, sy - elev),
            ]
            draw.polygon(left_face, fill=left_color)
        if show_right:
            right_face = [
                (sx, sy + half_h),
                (sx + half_w, sy),
                (sx + half_w, sy - elev),
                (sx, sy + half_h - elev),
            ]
            draw.polygon(right_face, fill=right_color)

    draw.polygon(diamond_coords(sx, sy, half_w, half_h, elev), fill=top_color)


def draw_crosswalk(draw, land, r, c, sx, sy, half_w, half_h, street_hex, stripe_hex):
    """Draw a striped crosswalk tile oriented by 'S' (vertical) or 'H' (horizontal)."""
    rows = len(land)
    cols = len(land[0]) if rows > 0 else 0
    ch = land[r][c]

    # Metà strada dal dizionario styles
    draw.polygon(diamond_coords(sx, sy, half_w, half_h, 0), fill=hex_to_rgba(street_hex))

    if ch in ("H", "="):
        along_r = False
    elif ch == "S":
        has_v_sidewalk = (r > 0 and land[r - 1][c] in ("_", "|")) or (r + 1 < rows and land[r + 1][c] in ("_", "|"))
        has_h_sidewalk = (c > 0 and land[r][c - 1] in ("_", "|")) or (c + 1 < cols and land[r][c + 1] in ("_", "|"))
        along_r = has_v_sidewalk or not has_h_sidewalk
    else:
        along_r = True

    def grid_uv_to_screen(u, v):
        px = sx + (u - v) * half_w
        py = sy + (u + v - 1.0) * half_h
        return (px, py)

    if along_r:
        half_poly = [
            grid_uv_to_screen(0.0, 0.0),
            grid_uv_to_screen(1.0, 0.0),
            grid_uv_to_screen(1.0, 0.5),
            grid_uv_to_screen(0.0, 0.5),
        ]
    else:
        half_poly = [
            grid_uv_to_screen(0.0, 0.0),
            grid_uv_to_screen(0.5, 0.0),
            grid_uv_to_screen(0.5, 1.0),
            grid_uv_to_screen(0.0, 1.0),
        ]

    draw.polygon(half_poly, fill=hex_to_rgba(stripe_hex))


# Punti di ancoraggio esatti (vertice Sud della base a terra)
# misurati sui tuoi nuovi file PNG in houses/ (modulo unitario 204x102 px)
HOUSE_ANCHORS = {
    "1x1": (103, 215),
"1x2": (100, 377),
"1x3": (100, 540),
"2x1": (203, 377),
"2x2": (200, 650),
"3x1": (307, 540),
}
BASE_TILE_W = 204.0  # Larghezza nativa del modulo 1x1 nei nuovi asset


def load_house_sprites(tile_w=96, scale=None, houses_dir=None):
    """Load house sprites and scale them proportionally to the isometric tile size."""
    if scale is not None:
        tile_w = int(32 * scale)

    if houses_dir is None:
        houses_dir = HOUSES_DIR

    scale_sprite = tile_w / BASE_TILE_W
    sprites = {}

    for preset_name, (orig_ax, orig_ay) in HOUSE_ANCHORS.items():
        sprite_path = os.path.join(houses_dir, f"{preset_name}.png")
        if not os.path.exists(sprite_path):
            continue

        raw_sprite = Image.open(sprite_path).convert("RGBA")
        new_w = max(1, int(raw_sprite.width * scale_sprite))
        new_h = max(1, int(raw_sprite.height * scale_sprite))
        scaled_sprite = raw_sprite.resize((new_w, new_h), Image.Resampling.LANCZOS)

        sprites[preset_name] = {
            "image": scaled_sprite,
            "anchor_x": int(orig_ax * scale_sprite),
            "anchor_y": int(orig_ay * scale_sprite),
        }

    return sprites


def load_person_sprites(tile_h, people_dir=None):
    """Scale each person sprite while preserving its calculated foot anchor."""
    if people_dir is None:
        people_dir = PEOPLE_DIR

    sprites = {}
    for name, (orig_ax, orig_ay) in PERSON_ANCHORS.items():
        sprite_path = os.path.join(people_dir, f"{name}.png")
        if not os.path.exists(sprite_path):
            raise FileNotFoundError(f"Person sprite not found: {sprite_path}")

        with Image.open(sprite_path) as image:
            raw_sprite = image.convert("RGBA")

        scale_sprite = tile_h * PERSON_SCALE / orig_ay
        new_size = (
            max(1, int(raw_sprite.width * scale_sprite)),
            max(1, int(raw_sprite.height * scale_sprite)),
        )
        sprites[name] = {
            "image": raw_sprite.resize(new_size, Image.Resampling.LANCZOS),
            "anchor_x": int(orig_ax * scale_sprite),
            "anchor_y": int(orig_ay * scale_sprite),
        }

    return sprites


def _calculate_sprite_ground_anchor(sprite):
    """Compute the bottom-center non-transparent anchor point of a sprite."""
    alpha = sprite.getchannel("A").point(
        lambda value: 255 if value > 10 else 0
    )
    bbox = alpha.getbbox()
    if bbox is None:
        raise ValueError("Tree sprite is fully transparent")

    anchor_y = bbox[3] - 1
    bottom_xs = [
        x for x in range(bbox[0], bbox[2])
        if alpha.getpixel((x, anchor_y)) > 10
    ]
    if not bottom_xs:
        raise ValueError("Tree sprite has no visible pixels at its bottom edge")
    return round((min(bottom_xs) + max(bottom_xs)) / 2), anchor_y


def _person_pixel_scale(tile_h):
    """Compute the average pixel scale factor for person sprites relative to tile_h."""
    if not PERSON_ANCHORS:
        raise ValueError("Cannot scale tree sprites without person anchors")
    return sum(
        tile_h * PERSON_SCALE / anchor_y
        for _, anchor_y in PERSON_ANCHORS.values()
    ) / len(PERSON_ANCHORS)


def load_tree_sprites(tile_h, trees_dir=None):
    """Scale tree sprites with the average pixel scale used for people."""
    sprites = {}
    for asset_name, settings in TREE_CONFIG.items():
        image_path = settings.get("image")
        if not isinstance(image_path, str) or not image_path:
            raise ValueError(f"Tree {asset_name!r} must have a non-empty image path")
        if os.path.isabs(image_path):
            sprite_path = image_path
        elif trees_dir is None:
            sprite_path = os.path.join(
                PROJECT_ROOT,
                image_path,
            )
        else:
            sprite_path = os.path.join(trees_dir, os.path.basename(image_path))
        if not os.path.exists(sprite_path):
            raise FileNotFoundError(f"Tree sprite not found: {sprite_path}")

        with Image.open(sprite_path) as image:
            raw_sprite = image.convert("RGBA")

        orig_ax, orig_ay = _calculate_sprite_ground_anchor(raw_sprite)
        scale_sprite = _person_pixel_scale(tile_h)
        new_size = (
            max(1, int(raw_sprite.width * scale_sprite)),
            max(1, int(raw_sprite.height * scale_sprite)),
        )
        sprites[asset_name] = {
            "image": raw_sprite.resize(new_size, Image.Resampling.LANCZOS),
            "anchor_x": int(orig_ax * scale_sprite),
            "anchor_y": int(orig_ay * scale_sprite),
        }

    return sprites


def get_house_ground_anchor(house, tile_w, tile_h, offset_x, offset_y):
    """Compute the exact south vertex of a house's isometric footprint."""
    # La cella più a sud è (r0 + h - 1, c0 + w - 1). Il suo vertice inferiore (Sud) si trova a:
    south_x = (house.c0 - house.r0 + house.w - house.h) * (tile_w / 2)
    south_y = (house.c0 + house.r0 + house.w + house.h - 1) * (tile_h / 2)
    return south_x + offset_x, south_y + offset_y


def paste_house_sprite(
    canvas,
    preset_info,
    house,
    tile_w,
    tile_h,
    offset_x,
    offset_y,
    elevation=0,
    house_tints=None,
):
    """Ancora lo sprite esattamente al vertice sud del marciapiede."""
    ground_x, ground_y = get_house_ground_anchor(
        house,
        tile_w,
        tile_h,
        offset_x,
        offset_y,
    )
    sprite = preset_info["image"]
    house_key = (
        house.r0,
        house.c0,
        house.h,
        house.w,
        house.preset_name,
    )

    if house_tints is None:
        house_tints = {}
    if house_key not in house_tints:
        rng = random.Random(
            f"{house.r0}:{house.c0}:{house.h}:{house.w}:{house.preset_name}"
        )
        house_tints[house_key] = random_house_tint(rng)

    sprite = tint_sprite(sprite, house_tints[house_key])
    anchor_x = preset_info["anchor_x"]
    anchor_y = preset_info["anchor_y"]
    paste_x = round(ground_x - anchor_x)
    paste_y = round(ground_y - anchor_y - elevation)
    canvas.paste(sprite, (paste_x, paste_y), sprite)


def order_sprites_for_painting(items):
    """Interleave houses, trees, and people while respecting footprint depth."""
    count = len(items)
    graph = [set() for _ in items]
    indegree = [0] * count

    def bounds(item):
        if item["kind"] == "house":
            house = item["value"]
            return (
                house.r0,
                house.c0,
                house.r0 + house.h - 1,
                house.c0 + house.w - 1,
            )
        r, c = item["value"]
        return r, c, r, c

    def depth(item):
        r0, c0, r1, c1 = bounds(item)
        if item["kind"] == "house":
            return r1 + c1 + 1
        return r0 + c0

    def precedes(first, second):
        fr0, fc0, fr1, fc1 = bounds(first)
        sr0, sc0, sr1, sc1 = bounds(second)
        rows_overlap = fr0 <= sr1 and sr0 <= fr1
        cols_overlap = fc0 <= sc1 and sc0 <= fc1
        north = fr1 < sr0 and cols_overlap
        west = fc1 < sc0 and rows_overlap
        diagonal = fr1 < sr0 and fc1 < sc0
        return north or west or diagonal

    for first_index in range(count):
        for second_index in range(first_index + 1, count):
            first = items[first_index]
            second = items[second_index]
            if precedes(first, second):
                graph[first_index].add(second_index)
                indegree[second_index] += 1
            elif precedes(second, first):
                graph[second_index].add(first_index)
                indegree[first_index] += 1

    ordered = []
    remaining = set(range(count))
    while remaining:
        ready = [
            index
            for index in remaining
            if indegree[index] == 0
        ]
        if not ready:
            ready = list(remaining)

        kind_order = {"house": 0, "tree": 1, "person": 2}
        ready.sort(
            key=lambda index: (
                depth(items[index]),
                bounds(items[index]),
                kind_order.get(items[index]["kind"], 3),
            )
        )
        current = ready[0]
        ordered.append(items[current])
        remaining.remove(current)
        for successor in graph[current]:
            indegree[successor] -= 1

    return ordered


def person_tile_style(seed, row, col, half_w, half_h):
    """Derive deterministic position, tint, and orientation for one person."""
    seed_bytes = str(seed if seed is not None else "default").encode("utf-8")
    digest = hashlib.sha256(
        seed_bytes + f":person:{row}:{col}".encode("utf-8")
    ).digest()
    max_value = (1 << 64) - 1
    unit_x = int.from_bytes(digest[:8], "big") / max_value
    unit_y = int.from_bytes(digest[8:16], "big") / max_value
    tint_index = int.from_bytes(digest[16:24], "big") % len(
        PERSON_PALETTE_ROLES["people"]
    )
    return (
        round((unit_x * 2 - 1) * half_w / 2),
        round((unit_y * 2 - 1) * half_h / 2),
        PERSON_PALETTE_ROLES["people"][tint_index],
        bool(digest[24] & 1),
    )


def tree_tint(seed, row, col, palette):
    """Deterministically select a tree tint color from palette for cell (row, col)."""
    seed_bytes = str(seed if seed is not None else "default").encode("utf-8")
    digest = hashlib.sha256(
        seed_bytes + f":tree:{row}:{col}".encode("utf-8")
    ).digest()
    return palette[int.from_bytes(digest[:8], "big") % len(palette)]


def tree_scale_for_cell(seed, row, col):
    """Deterministically compute a scale multiplier for a tree at (row, col)."""
    seed_bytes = str(seed if seed is not None else "default").encode("utf-8")
    digest = hashlib.sha256(
        seed_bytes + f":tree:scale:{row}:{col}".encode("utf-8")
    ).digest()
    unit_value = int.from_bytes(digest[:8], "big") / ((1 << 64) - 1)
    min_scale, max_scale = TREE_SCALE
    return min_scale + unit_value * (max_scale - min_scale)


def generate_iso(
    land,
    houses_by_cell=None,
    sprites=None,
    tile_w=32,
    tile_h=16,
    scale=1.0,
    population_map=None,
    seed=None,
    tree_map=None,
    tree_palette=None,
    output_path="landscape_iso.png",
):
    base_tile_w = tile_w
    base_tile_h = tile_h
    tile_w = int(tile_w * scale)
    tile_h = int(tile_h * scale)
    scaled_sidewalk_height = int(SIDEWALK_DETAILS["edge"]["height"] * scale)
    scaled_plaza_height = int(PLAZA_DETAILS["tiles"]["height"] * scale)

    styles = {
        "O": {"color": VECTOR_COLORS_HEX["lot"], "elev": 0},
        ".": {"color": VECTOR_COLORS_HEX["road"], "elev": 0},
        "P": {"color": VECTOR_COLORS_HEX["road_padding"], "elev": 0},
        "_": {"color": VECTOR_COLORS_HEX["sidewalk"], "elev": scaled_sidewalk_height},
        "|": {"color": VECTOR_COLORS_HEX["sidewalk"], "elev": scaled_sidewalk_height},
        "U": {"color": VECTOR_COLORS_HEX["plaza"], "elev": scaled_plaza_height},
        "S": {"color": VECTOR_COLORS_HEX["crosswalk"], "elev": 0, "streetcolor": VECTOR_COLORS_HEX["road_padding"]},
        "H": {"color": VECTOR_COLORS_HEX["crosswalk"], "elev": 0, "streetcolor": VECTOR_COLORS_HEX["road_padding"]},
        "=": {"color": VECTOR_COLORS_HEX["crosswalk"], "elev": 0, "streetcolor": VECTOR_COLORS_HEX["road_padding"]},
        "B": {"color": VECTOR_COLORS_HEX["sidewalk_inner"], "elev": scaled_sidewalk_height},
    }
    block_elevation = styles["B"]["elev"]
    rows = len(land)
    cols = len(land[0]) if rows > 0 else 0
    house_cells = set(houses_by_cell.keys()) if houses_by_cell else set()
    if population_map is not None and (
        len(population_map) != rows
        or any(len(row) != cols for row in population_map)
    ):
        raise ValueError("population_map must have the same dimensions as land")
    if tree_map is None:
        tree_map = generate_tree_map(land, seed=seed)
    elif (
        len(tree_map) != rows
        or any(len(row) != cols for row in tree_map)
    ):
        raise ValueError("tree_map must have the same dimensions as land")
    if (
        not isinstance(TREE_SCALE, (tuple, list))
        or len(TREE_SCALE) != 2
        or any(not isinstance(value, (int, float)) for value in TREE_SCALE)
        or TREE_SCALE[0] <= 0
        or TREE_SCALE[1] < TREE_SCALE[0]
    ):
        raise ValueError("TREE_SCALE must be a positive (min, max) range")

    if tree_palette is None:
        tree_palette = TREE_PALETTE

    tree_palettes = {
        "buildings": PALETTE_ROLES["houses"],
        "people": PERSON_PALETTE_ROLES["people"],
    }
    if tree_palette not in tree_palettes:
        raise ValueError("tree_palette must be 'buildings' or 'people'")
    selected_tree_palette = tree_palettes[tree_palette]

    half_w = tile_w // 2
    half_h = tile_h // 2
    max_elev = max(cfg["elev"] for cfg in styles.values())

    # Se non sono stati passati gli sprite, proviamo a caricarli
    if sprites is None:
        sprites = load_house_sprites(tile_w)

    max_sprite_h = max((s["image"].height for s in sprites.values()), default=0)
    sidewalk_mask = generate_sidewalks_mask(land)
    plaza_mask = generate_region_mask(
        land,
        target_symbols=("U",),
        road_symbols=None,
        crosswalk_symbols=(),
        codes=("11", "12", "13", "14", "15", "16", "17", "18", "19"),
    )
    sprite_palette = generate_palette(PALETTE_BASE)
    sidewalk_sprites = generate_sidewalk_sprites(
        scale=scale,
        seed=seed,
        tile_w=base_tile_w,
        tile_h=base_tile_h,
        palette=sprite_palette,
    )
    plaza_sprites = generate_plaza_sprites(
        scale=scale,
        seed=seed,
        tile_w=base_tile_w,
        tile_h=base_tile_h,
        palette=sprite_palette,
    )
    tree_sprites = load_tree_sprites(tile_h)
    max_sprite_h = max(
        max_sprite_h,
        max(sprite["image"].height for sprite in sidewalk_sprites.values()),
        max(sprite["image"].height for sprite in plaza_sprites.values()),
        max(
            round(sprite["image"].height * TREE_SCALE[1])
            for sprite in tree_sprites.values()
        ),
    )
    person_sprites = load_person_sprites(tile_h) if population_map is not None else None
    if person_sprites:
        max_sprite_h = max(
            max_sprite_h,
            max(sprite["image"].height for sprite in person_sprites.values()),
        )

    min_x = -rows * half_w
    max_x = cols * half_w
    min_y = -max_elev - max_sprite_h  # Margine extra in alto per evitare di tagliare i tetti
    max_y = (cols + rows) * half_h + max_elev

    width = max_x - min_x + tile_w * 2
    height = max_y - min_y + tile_h * 2

    offset_x = -min_x + half_w
    offset_y = -min_y + half_h

    img = Image.new("RGBA", (width, height), (255, 255, 255, 0))
    draw = ImageDraw.Draw(img)

    def cell_elev(r, c):
        if r < 0 or r >= rows or c < 0 or c >= cols:
            return 0
        if (r, c) in house_cells:
            return block_elevation
        if (
            land[r][c] == "U"
            and plaza_mask[r][c] in PLAZA_TYPE_EDGES
            and plaza_mask[r][c] != "19"
        ):
            return int(PLAZA_DETAILS["edge"]["height"] * scale)
        return styles.get(land[r][c], {"elev": 0})["elev"]

    # 1. DISEGNO TERRENO E STRADE (da nord a sud)
    for r in range(rows):
        for c in range(cols):
            sx = (c - r) * half_w + offset_x
            sy = (c + r) * half_h + offset_y
            ch = land[r][c]
            cfg = styles.get(ch, styles["."])
            sidewalk_code = None
            if ch in ("_", "|"):
                sidewalk_code = sidewalk_mask[r][c]
            elif ch in ("B") or (r, c) in house_cells:
                sidewalk_code = "B"
            sidewalk_sprite = sidewalk_sprites.get(sidewalk_code)
            plaza_sprite = (
                plaza_sprites.get(plaza_mask[r][c])
                if ch == "U"
                else None
            )

            if ch in ("S", "H", "="):
                street_hex = cfg.get("streetcolor", styles["."]["color"])
                stripe_hex = cfg["color"]
                draw_crosswalk(draw, land, r, c, sx, sy, half_w, half_h, street_hex=street_hex, stripe_hex=stripe_hex)
            elif plaza_sprite is not None:
                sprite_image = plaza_sprite["image"]
                anchor_x, anchor_y = plaza_sprite["anchor"]
                img.paste(
                    sprite_image,
                    (round(sx - anchor_x), round(sy - anchor_y)),
                    sprite_image,
                )
            elif sidewalk_sprite is not None:
                sprite_image = sidewalk_sprite["image"]
                anchor_x, anchor_y = sidewalk_sprite["anchor"]
                img.paste(
                    sprite_image,
                    (round(sx - anchor_x), round(sy - anchor_y)),
                    sprite_image,
                )
            elif ch == ".":
                draw.polygon(
                    diamond_coords(sx, sy, half_w, half_h, 0),
                    fill=hex_to_rgba(styles["."]["color"]),
                )
            elif (r, c) in house_cells:
                # Disegna il marciapiede/basamento sotto la casa
                elev = block_elevation
                show_left = elev > cell_elev(r + 1, c)
                show_right = elev > cell_elev(r, c + 1)
                color = styles["_"]["color"] if sprites else cfg["color"]
                if house_cells == None:
                    color = styles["."]["color"]
                draw_raised_tile(draw, sx, sy, half_w, half_h, elev, color, show_left, show_right)
            else:
                elev = cfg["elev"]
                show_left = elev > cell_elev(r + 1, c)
                show_right = elev > cell_elev(r, c + 1)
                draw_raised_tile(draw, sx, sy, half_w, half_h, elev, cfg["color"], show_left, show_right)

    # 2. PREPARA GLI SPRITE PER L'ORDINAMENTO DI PROFONDITA
    paint_items = []
    house_tints = {}
    if sprites and houses_by_cell:
        unique_houses = list(
            {
                (house.r0, house.c0, house.h, house.w): house
                for house in houses_by_cell.values()
            }.values()
        )
        paint_items.extend(
            {"kind": "house", "value": house}
            for house in unique_houses
        )

    for r in range(rows):
        for c in range(cols):
            asset_name = tree_map[r][c]
            if asset_name == ".":
                continue
            if asset_name not in tree_sprites:
                raise ValueError(f"Unknown tree sprite in tree map: {asset_name}")
            paint_items.append(
                {
                    "kind": "tree",
                    "value": (r, c),
                    "asset_name": asset_name,
                }
            )

    if person_sprites is not None:
        for r in range(rows):
            for c in range(cols):
                asset_name = population_map[r][c]
                if asset_name != ".":
                    if asset_name == "P":
                        asset_name = next(iter(person_sprites), None)
                    if asset_name not in person_sprites:
                        raise ValueError(f"Unknown person sprite in population map: {asset_name}")
                    paint_items.append(
                        {
                            "kind": "person",
                            "value": (r, c),
                            "asset_name": asset_name,
                        }
                    )

    ordered_paint_items = order_sprites_for_painting(paint_items)

    tree_variants = {}
    person_variants = {}
    person_coordinates = []
    for item in ordered_paint_items:
        if item["kind"] == "house":
            house = item["value"]
            preset_info = sprites.get(house.preset_name)
            if preset_info is None:
                continue
            paste_house_sprite(
                canvas=img,
                preset_info=preset_info,
                house=house,
                tile_w=tile_w,
                tile_h=tile_h,
                offset_x=offset_x,
                offset_y=offset_y,
                elevation=block_elevation,
                house_tints=house_tints,
            )
        elif item["kind"] == "tree":
            r, c = item["value"]
            asset_name = item["asset_name"]
            tree_sprite = tree_sprites[asset_name]
            tint = tree_tint(seed, r, c, selected_tree_palette)
            scale_factor = tree_scale_for_cell(seed, r, c)
            variant_key = (asset_name, tint, scale_factor)
            if variant_key not in tree_variants:
                scaled_image = tree_sprite["image"].resize(
                    (
                        max(1, round(tree_sprite["image"].width * scale_factor)),
                        max(1, round(tree_sprite["image"].height * scale_factor)),
                    ),
                    Image.Resampling.LANCZOS,
                )
                tree_variants[variant_key] = {
                    "image": tint_sprite(scaled_image, tint),
                    "anchor_x": round(tree_sprite["anchor_x"] * scale_factor),
                    "anchor_y": round(tree_sprite["anchor_y"] * scale_factor),
                }
            tree_variant = tree_variants[variant_key]
            tree_image = tree_variant["image"]
            ground_x = (c - r) * half_w + offset_x
            ground_y = (c + r) * half_h + offset_y
            elevation = cell_elev(r, c)
            paste_x = round(ground_x - tree_variant["anchor_x"])
            paste_y = round(
                ground_y - elevation - tree_variant["anchor_y"]
            )
            img.paste(tree_image, (paste_x, paste_y), tree_image)
        else:
            r, c = item["value"]
            asset_name = item["asset_name"]
            person_sprite = person_sprites[asset_name]
            ground_x = (c - r) * half_w + offset_x
            ground_y = (c + r) * half_h + offset_y
            jitter_x, jitter_y, tint, mirrored = person_tile_style(
                seed,
                r,
                c,
                half_w,
                half_h,
            )
            elevation = cell_elev(r, c)
            paste_y = round(
                ground_y + jitter_y - elevation - person_sprite["anchor_y"]
            )
            variant_key = (asset_name, tint, mirrored)
            if variant_key not in person_variants:
                person_image = tint_sprite(
                    person_sprite["image"],
                    tint,
                    white_tint=PERSON_WHITE_TINT,
                )
                if mirrored:
                    person_image = ImageOps.mirror(person_image)
                person_variants[variant_key] = person_image
            person_image = person_variants[variant_key]
            anchor_x = person_sprite["anchor_x"]
            if mirrored:
                anchor_x = person_image.width - 1 - anchor_x
            paste_x = round(ground_x + jitter_x - anchor_x)
            img.paste(person_image, (paste_x, paste_y), person_image)

            visible_bbox = person_image.getchannel("A").getbbox()
            if visible_bbox is None:
                raise ValueError(
                    f"Person sprite {asset_name!r} is fully transparent"
                )
            left = min(img.width, max(0, paste_x + visible_bbox[0]))
            top = min(img.height, max(0, paste_y + visible_bbox[1]))
            right = max(0, min(img.width, paste_x + visible_bbox[2]))
            bottom = max(0, min(img.height, paste_y + visible_bbox[3]))
            person_coordinates.append(
                {
                    "id": f"person-{r}-{c}",
                    "character": asset_name,
                    "event": "positive" if asset_name == "g1" else "negative",
                    "grid": {"row": r, "column": c},
                    "anchor": {
                        "x": paste_x + anchor_x,
                        "y": paste_y + person_sprite["anchor_y"],
                    },
                    "bounds": {
                        "x": left,
                        "y": top,
                        "width": max(0, right - left),
                        "height": max(0, bottom - top),
                    },
                }
            )

    img.save(output_path)
    return {
        "width": img.width,
        "height": img.height,
        "people": person_coordinates,
    }


if __name__ == "__main__":
    chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    random_string = "".join(random.choices(chars, k=10))
    random_string = None
    print(f"Seed: {random_string}")
    land, houses_by_cell = generate_landscape(
        30,
        30,
        seed=random_string,
        return_houses=True,
    )
    tree_map = generate_tree_map(
        land,
        seed=random_string,
    )
    occlusion = generate_occlusion_map(
        land,
        padding=OCCLUSION_PADDING,
        tree_map=tree_map,
        houses_by_cell=houses_by_cell,
    )
    population = generate_population_map(
        land,
        seed=random_string,
        density=0.9,
        padding=PEOPLE_OCCLUSION_PADDING,
        tree_map=tree_map,
        houses_by_cell=houses_by_cell,
    )
    generate_iso(
        land,
        tile_w=32*1,
        tile_h=16*1,
        houses_by_cell=houses_by_cell,
        scale=6.0,
        population_map=population,
        seed=random_string,
        tree_map=tree_map,
        tree_palette=TREE_PALETTE,
    )

    print_landscape(land)
    print("\nOCCLUSION MAP:")
    print_occlusion(occlusion)
    print("\nPOPULATION MAP:")
    print_population(population)
