from datetime import datetime, timezone
import hashlib
import random
from PIL import Image, ImageDraw
from colorPalette import generate_palette, palette_roles

# Palette originale
PALETTE_BASE = "#5b75a5"
PALETTE = generate_palette(PALETTE_BASE)
PALETTE_ROLES = palette_roles(PALETTE)

BASE_HEIGHT = 1.8  # Altezza di base per le sub-tile (unità di depth)

SIDEWALK_COLOR = "#{:02x}{:02x}{:02x}".format(
    *PALETTE_ROLES["sidewalk"]
)
SIDEWALK_INNER_COLOR = "#{:02x}{:02x}{:02x}".format(
    *PALETTE_ROLES["sidewalk_inner"]
)

GRID_SIZE = 5
SS_FACTOR = 2  # Fattore di supersampling per l'anti-aliasing (2 = 2x2)

SIDEWALK_DETAILS = {
    "edge": {
        "north": False,
        "east": False,
        "south": True,
        "west": True,
        "palette_index": 2,
        "height": 3,
    },
    "tiles": {
        # Altezza (in unità di depth) delle piastrelle rispetto al piano base (1.0)
        "height": 2.2,
        # Dimensione del blocco piastrella: 2 verso Sud (r) e 1 verso Ovest (c)
        "south_span": 3,
        "west_span": 1,
        # Alternanza: True = ogni blocco è seguito da un blocco ad altezza marciapiede
        "alternate_with_base": True,
        # Unica lista di indici di PALETTE da cui campionare (es. [1, 3, 4] oppure [1] per un solo colore)
        "palette_indices": [3,4],
        # Frazione deterministica delle piastrelle (blocchi) da colorare con la lista sopra
        "color_ratio": 0.70,
    },
}

SIDEWALK_TYPE_EDGES = {
    "2": {"north": True, "east": False, "south": False, "west": True},
    "1": {"north": True, "east": True, "south": False, "west": False},
    "3": {"north": False, "east": True, "south": True, "west": False},
    "4": {"north": False, "east": False, "south": True, "west": True},
    "5": {"north": True, "east": False, "south": False, "west": False},
    "6": {"north": False, "east": True, "south": False, "west": False},
    "7": {"north": False, "east": False, "south": True, "west": False},
    "8": {"north": False, "east": False, "south": False, "west": True},
    "9": {"north": False, "east": False, "south": False, "west": False},
    "B": {"north": False, "east": False, "south": False, "west": False},
}

PLAZA_TYPE_EDGES = {
    "12": {"north": True, "east": False, "south": False, "west": True},
    "11": {"north": True, "east": True, "south": False, "west": False},
    "13": {"north": False, "east": True, "south": True, "west": False},
    "14": {"north": False, "east": False, "south": True, "west": True},
    "15": {"north": True, "east": False, "south": False, "west": False},
    "16": {"north": False, "east": True, "south": False, "west": False},
    "17": {"north": False, "east": False, "south": True, "west": False},
    "18": {"north": False, "east": False, "south": False, "west": True},
    "19": {"north": False, "east": False, "south": False, "west": False},
}

PLAZA_DETAILS = {
    "edge": {
        "north": False,
        "east": False,
        "south": True,
        "west": True,
        "palette_index": 2,
        "height": 2,
    },
    "tiles": {
        "base_height": 2.4,
        "height": 3.0,
        "south_span": 2,
        "west_span": 2,
        "alternate_with_base": True,
        "palette_indices": [3,4],
        "color_ratio": 0.70,
    },
}


def _next_hash_int(seed_bytes):
    """Compute the SHA-256 digest of seed_bytes and return (int_value, hex_bytes)."""
    digest = hashlib.sha256(seed_bytes).hexdigest()
    return int(digest, 16), digest.encode("utf-8")


def _normalize_seed(seed=None):
    """Normalize a seed value into an integer for deterministic RNG."""
    effective_seed = seed if seed is not None else datetime.now(timezone.utc).strftime("%Y-%m-%d")
    state_bytes = _next_hash_int(str(effective_seed).encode("utf-8"))[1]
    return random.Random(state_bytes)


def get_palette_color(index, palette=PALETTE):
    """Return the hex color at the requested palette index."""
    if not isinstance(index, int) or not 0 <= index < len(palette):
        raise ValueError(f"palette index must be between 0 and {len(palette) - 1}")

    red, green, blue = palette[index]
    return f"#{red:02x}{green:02x}{blue:02x}"


def lerp_color(hex_color, factor):
    """Lighten or darken a hex color by factor."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))

    return (
        max(0, min(255, int(r * factor))),
        max(0, min(255, int(g * factor))),
        max(0, min(255, int(b * factor))),
        255,
    )


def _get_edge_config(details, palette=PALETTE):
    """Return the edge configuration (depth, color, width) for a tile."""
    edge_cfg = details.get("edge") or {}
    sides = {
        "north": bool(edge_cfg.get("north", False)),
        "east": bool(edge_cfg.get("east", False)),
        "south": bool(edge_cfg.get("south", True)),
        "west": bool(edge_cfg.get("west", False)),
    }
    height = edge_cfg.get("height", 0)
    if not isinstance(height, int) or height < 0:
        raise ValueError("edge height must be a non-negative integer")
    palette_index = edge_cfg.get("palette_index")
    color = get_palette_color(palette_index, palette) if palette_index is not None else None
    any_enabled = any(sides.values())
    return sides, any_enabled, height, color


def _is_edge_cell(r, c, grid_size, sides):
    """Return True if subtile (r, c) lies on any of the specified border sides."""
    return (
        (sides["north"] and r == 0)
        or (sides["south"] and r == grid_size - 1)
        or (sides["east"] and c == grid_size - 1)
        or (sides["west"] and c == 0)
    )


def build_tile_grid_plan(grid_size, tiles_cfg, base_hex, rng, sides, palette=PALETTE):
    """
    Costruisce il piano deterministico (depth, hex_color) per ogni cella (r, c) non di cornice.
    Raggruppa le celle rialzate per piastrella (block_r, block_w), seleziona la frazione
    configurata delle piastrelle in modo deterministico dal seed e assegna un solo colore uniforme.
    """
    tile_height = float(tiles_cfg["height"])
    base_height = float(tiles_cfg.get("base_height", BASE_HEIGHT))
    south_span = max(1, int(tiles_cfg.get("south_span", 2)))
    west_span = max(1, int(tiles_cfg.get("west_span", 1)))
    alternate = bool(tiles_cfg.get("alternate_with_base", True))
    color_ratio = max(0.0, min(1.0, float(tiles_cfg.get("color_ratio", 0.40))))
    palette_indices = list(tiles_cfg.get("palette_indices") or [])

    blocks_to_cells = {}
    plan = {}

    for r in range(grid_size):
        for c in range(grid_size):
            if _is_edge_cell(r, c, grid_size, sides):
                continue

            west_offset = (grid_size - 1) - c
            block_r = r // south_span
            block_w = west_offset // west_span
            block_key = (block_r, block_w)

            is_raised = (((block_r + block_w) % 2) == 0) if alternate else True
            if is_raised:
                plan[(r, c)] = (tile_height, base_hex)
                blocks_to_cells.setdefault(block_key, []).append((r, c))
            else:
                plan[(r, c)] = (base_height, base_hex)

    raised_block_keys = sorted(blocks_to_cells.keys())
    if palette_indices and color_ratio > 0.0 and raised_block_keys:
        num_blocks_to_color = int(round(len(raised_block_keys) * color_ratio))
        num_blocks_to_color = min(len(raised_block_keys), max(0, num_blocks_to_color))
        selected_blocks = rng.sample(raised_block_keys, k=num_blocks_to_color)

        for block_key in selected_blocks:
            chosen_idx = rng.choice(palette_indices)
            tile_hex = get_palette_color(chosen_idx, palette)
            for cell in blocks_to_cells[block_key]:
                plan[cell] = (tile_height, tile_hex)

    return plan


def subtile_diamond_coords(sx, sy, half_w, half_h, r, c, grid_size=GRID_SIZE, elev=0.0):
    """
    Calcola i 4 vertici del rombo per la sub-tile (r, c) all'interno del tile isometrico.
    r cresce verso il lato basso-sinistra (Sud), c cresce verso il lato basso-destra (Est).
    """
    u0 = c / grid_size
    u1 = (c + 1) / grid_size
    v0 = r / grid_size
    v1 = (r + 1) / grid_size

    def pt(u, v):
        # (u=0, v=0) -> Top; (u=1, v=0) -> Right; (u=0, v=1) -> Left; (u=1, v=1) -> Bottom
        x = sx + (u - v) * half_w
        y = sy + (u + v - 1.0) * half_h - elev
        return (x, y)

    return [
        pt(u0, v0),  # Top della sub-tile
        pt(u1, v0),  # Right della sub-tile
        pt(u1, v1),  # Bottom della sub-tile
        pt(u0, v1),  # Left della sub-tile
    ]


def draw_subtile(draw, sx, sy, half_w, half_h, r, c, depth, base_hex, scale, grid_size=GRID_SIZE):
    """Draw a single sub-tile with its own depth and side faces."""
    elev = depth * scale
    top_color = lerp_color(base_hex, 1.08)
    right_color = lerp_color(base_hex, 0.90)
    left_color = lerp_color(base_hex, 0.72)

    top_poly = subtile_diamond_coords(sx, sy, half_w, half_h, r, c, grid_size, elev=elev)
    base_poly = subtile_diamond_coords(sx, sy, half_w, half_h, r, c, grid_size, elev=0.0)

    # Vertici del rombo superiore: [0]=Top, [1]=Right, [2]=Bottom, [3]=Left
    t_right, t_bottom, t_left = top_poly[1], top_poly[2], top_poly[3]
    b_right, b_bottom, b_left = base_poly[1], base_poly[2], base_poly[3]

    if elev > 0:
        # Faccia sinistra (basso-sinistra: da Left a Bottom)
        left_face = [t_left, t_bottom, b_bottom, b_left]
        draw.polygon(left_face, fill=left_color)

        # Faccia destra (basso-destra: da Bottom a Right)
        right_face = [t_bottom, t_right, b_right, b_bottom]
        draw.polygon(right_face, fill=right_color)

    # Superficie superiore della sub-tile
    draw.polygon(top_poly, fill=top_color)


def draw_tile_subdivided(
    draw,
    sx,
    sy,
    half_w,
    half_h,
    base_hex,
    scale,
    details,
    grid_size=GRID_SIZE,
    seed=None,
    palette=PALETTE,
):
    """
    Disegna il tile suddiviso in sub-tile, applica i lati attivi della cornice e le piastrelle rialzate.
    """
    sides, _, edge_height, edge_color = _get_edge_config(details, palette)
    resolved_edge_color = edge_color if edge_color is not None else base_hex

    tiles_cfg = details.get("tiles", {})
    rng = _normalize_seed(seed)
    grid_plan = build_tile_grid_plan(
        grid_size=grid_size,
        tiles_cfg=tiles_cfg,
        base_hex=base_hex,
        rng=rng,
        sides=sides,
        palette=palette,
    )

    # Ordiniamo dal fondo verso il primo piano (r + c crescente) per una corretta sovrapposizione isometrica
    cells = [(r, c) for r in range(grid_size) for c in range(grid_size)]
    cells.sort(key=lambda rc: rc[0] + rc[1])

    for r, c in cells:
        if _is_edge_cell(r, c, grid_size, sides):
            depth = float(edge_height)
            cell_hex = resolved_edge_color
        else:
            depth, cell_hex = grid_plan[(r, c)]

        draw_subtile(
            draw=draw,
            sx=sx,
            sy=sy,
            half_w=half_w,
            half_h=half_h,
            r=r,
            c=c,
            depth=depth,
            base_hex=cell_hex,
            scale=scale,
            grid_size=grid_size,
        )


def _render_sidewalk(
    scale,
    ss_factor,
    seed,
    details,
    tile_w=32,
    tile_h=16,
    base_hex=SIDEWALK_COLOR,
    palette=PALETTE,
):
    if not isinstance(ss_factor, int) or ss_factor < 1:
        raise ValueError("ss_factor must be an integer >= 1")

    effective_scale = scale * ss_factor

    tile_w = int(tile_w * effective_scale)
    tile_h = int(tile_h * effective_scale)

    half_w = tile_w // 2
    half_h = tile_h // 2

    _, any_edge_enabled, edge_height, _ = _get_edge_config(details, palette)
    active_edge_h = float(edge_height) if any_edge_enabled else BASE_HEIGHT

    tiles_height = float(details.get("tiles", {}).get("height", BASE_HEIGHT))
    max_depth = max(BASE_HEIGHT, active_edge_h, tiles_height)
    max_elev = int(max_depth * effective_scale)

    # Margini generosi per contenere le sub-tile con l'altezza configurata.
    margin = max_elev + 4 * ss_factor

    width = tile_w + margin * 2
    height = tile_h + max_elev + margin * 2

    img = Image.new(
        "RGBA",
        (width, height),
        (255, 255, 255, 0),
    )

    draw = ImageDraw.Draw(img)

    sx = width // 2
    sy = margin + half_h + max_elev

    draw_tile_subdivided(
        draw=draw,
        sx=sx,
        sy=sy,
        half_w=half_w,
        half_h=half_h,
        base_hex=base_hex,
        scale=effective_scale,
        details=details,
        grid_size=GRID_SIZE,
        seed=seed,
        palette=palette,
    )

    if ss_factor > 1:
        final_w = max(1, width // ss_factor)
        final_h = max(1, height // ss_factor)
        img = img.resize((final_w, final_h), resample=Image.Resampling.LANCZOS)

    anchor = (
        round(sx * img.width / width),
        round(sy * img.height / height),
    )
    return img, anchor


def generate_sidewalk_sprites(
    scale=12,
    ss_factor=SS_FACTOR,
    seed=None,
    tile_w=32,
    tile_h=16,
    palette=None,
):
    palette = PALETTE if palette is None else palette
    palette_roles_for_sidewalk = palette_roles(palette)
    sidewalk_color = "#{:02x}{:02x}{:02x}".format(
        *palette_roles_for_sidewalk["sidewalk"]
    )
    sidewalk_inner_color = "#{:02x}{:02x}{:02x}".format(
        *palette_roles_for_sidewalk["sidewalk_inner"]
    )

    sprites = {}
    for code, edge_sides in SIDEWALK_TYPE_EDGES.items():
        details = dict(SIDEWALK_DETAILS)
        details["edge"] = {
            **SIDEWALK_DETAILS["edge"],
            **edge_sides,
        }
        base_hex = sidewalk_color
        if code == "B":
            base_hex = sidewalk_inner_color
            sidewalk_height = float(SIDEWALK_DETAILS["edge"]["height"])
            details["tiles"] = {
                **SIDEWALK_DETAILS["tiles"],
                "height": sidewalk_height,
                "base_height": max(0.0, sidewalk_height - 0.25),
                "palette_indices": [2],
            }

        image, anchor = _render_sidewalk(
            scale=scale,
            ss_factor=ss_factor,
            seed=seed,
            details=details,
            tile_w=tile_w,
            tile_h=tile_h,
            base_hex=base_hex,
            palette=palette,
        )
        sprites[code] = {"image": image, "anchor": anchor}

    return sprites


def generate_plaza_sprites(
    scale=12,
    ss_factor=SS_FACTOR,
    seed=None,
    tile_w=32,
    tile_h=16,
    palette=None,
):
    palette = PALETTE if palette is None else palette
    roles = palette_roles(palette)
    plaza_base_hex = "#{:02x}{:02x}{:02x}".format(*roles["plaza"])

    sprites = {}
    for code, edge_sides in PLAZA_TYPE_EDGES.items():
        details = {
            **PLAZA_DETAILS,
            "edge": {**PLAZA_DETAILS["edge"], **edge_sides},
            "tiles": dict(PLAZA_DETAILS["tiles"]),
        }
        image, anchor = _render_sidewalk(
            scale=scale,
            ss_factor=ss_factor,
            seed=seed,
            details=details,
            tile_w=tile_w,
            tile_h=tile_h,
            base_hex=plaza_base_hex,
            palette=palette,
        )
        sprites[code] = {"image": image, "anchor": anchor}

    return sprites


def generate_sidewalk(scale=12, ss_factor=SS_FACTOR, seed=None):
    """Render a standalone sidewalk sprite and return the resulting PIL Image."""
    img, _ = _render_sidewalk(
        scale=scale,
        ss_factor=ss_factor,
        seed=seed,
        details=SIDEWALK_DETAILS,
    )

    img.save("marciapiede.png")

    print(
        f"Tile generato: marciapiede.png "
        f"({img.width}x{img.height} px, supersampling {ss_factor}x)"
    )


if __name__ == "__main__":
    generate_sidewalk(scale=12)