import hashlib

from calcolo import PERSON_ANCHORS
from TreeMap import generate_tree_occlusion_map


WALKABLE_TILES = {
    ".",
    "P",
    "_",
    "1",
    "2",
    "3",
    "4",
    "|",
    "B",
    "S",
    "H",
    "=",
    "U",
}
SPECIAL_PERSON_ASSET = "g1"
PEOPLE_OCCLUSION_PADDING = 2
PEOPLE_2X2_PADDING = 2
SPECIAL_OCCLUSION_PADDING = 4
SPECIAL_2X2_PADDING = 4
OCCLUSION_PADDING = SPECIAL_OCCLUSION_PADDING
HOUSE_2X2_PADDING = SPECIAL_2X2_PADDING
PERSON_ASSETS = tuple(
    name for name in sorted(PERSON_ANCHORS)
    if name != SPECIAL_PERSON_ASSET
)


def _is_2x2_house(house):
    """Return True if the given house object represents a 2x2 footprint."""
    if house is None:
        return False
    preset = getattr(house, "preset_name", None)
    h = getattr(house, "h", None)
    w = getattr(house, "w", None)
    return preset == "2x2" or (h == 2 and w == 2)


def _walkable_cells_from_occlusion(land, occlusion):
    """Return a list of (row, col) coordinates that are walkable and not occluded."""
    rows = len(land)
    cols = len(land[0]) if rows else 0
    return [
        (r, c)
        for r in range(rows)
        for c in range(cols)
        if land[r][c] in WALKABLE_TILES and occlusion[r][c] != "J"
    ]


def generate_occlusion_map(
    land,
    padding=OCCLUSION_PADDING,
    tree_map=None,
    houses_by_cell=None,
    house_2x2_padding=None,
):
    """Build an occlusion grid ('J') behind houses and trees."""
    if padding < 0:
        raise ValueError("padding must be non-negative")
    if house_2x2_padding is None:
        house_2x2_padding = (
            HOUSE_2X2_PADDING
            if padding == OCCLUSION_PADDING
            else padding + 1
        )
    if house_2x2_padding < 0:
        raise ValueError("house_2x2_padding must be non-negative")

    rows = len(land)
    cols = len(land[0]) if rows else 0
    occlusion = [["." for _ in range(cols)] for _ in range(rows)]
    directions = ((-1, 0), (0, -1), (-1, -1))

    for r in range(rows):
        for c in range(cols):
            if land[r][c] != "O":
                continue

            house = houses_by_cell.get((r, c)) if houses_by_cell else None
            active_padding = (
                house_2x2_padding if _is_2x2_house(house) else padding
            )

            for dr, dc in directions:
                for distance in range(1, active_padding + 1):
                    nr = r + dr * distance
                    nc = c + dc * distance
                    if 0 <= nr < rows and 0 <= nc < cols:
                        occlusion[nr][nc] = "J"

    if tree_map is not None:
        if (
            len(tree_map) != rows
            or any(len(row) != cols for row in tree_map)
        ):
            raise ValueError("tree_map must have the same dimensions as land")
        tree_occlusion = generate_tree_occlusion_map(tree_map)
        for r in range(rows):
            for c in range(cols):
                if tree_occlusion[r][c]:
                    occlusion[r][c] = "J"

    return occlusion


def generate_population_map(
    land,
    seed=None,
    density=0.08,
    padding=PEOPLE_OCCLUSION_PADDING,
    tree_map=None,
    houses_by_cell=None,
    people_2x2_padding=PEOPLE_2X2_PADDING,
    special_padding=SPECIAL_OCCLUSION_PADDING,
    special_2x2_padding=SPECIAL_2X2_PADDING,
):
    """Deterministically place people sprites and one special character ('g1') on walkable cells."""
    if not 0 <= density <= 1:
        raise ValueError("density must be between 0 and 1")
    if SPECIAL_PERSON_ASSET not in PERSON_ANCHORS:
        raise ValueError(f"Required person sprite not found: {SPECIAL_PERSON_ASSET}")

    seed_bytes = str(seed if seed is not None else "default").encode("utf-8")

    rows = len(land)
    cols = len(land[0]) if rows else 0
    tree_occlusion = (
        generate_tree_occlusion_map(tree_map)
        if tree_map is not None
        else None
    )
    people_occlusion = generate_occlusion_map(
        land,
        padding=padding,
        tree_map=None,
        houses_by_cell=houses_by_cell,
        house_2x2_padding=people_2x2_padding,
    )
    special_occlusion = generate_occlusion_map(
        land,
        padding=special_padding,
        tree_map=None,
        houses_by_cell=houses_by_cell,
        house_2x2_padding=special_2x2_padding,
    )
    if tree_occlusion is not None:
        for r in range(rows):
            for c in range(cols):
                if tree_occlusion[r][c]:
                    people_occlusion[r][c] = "J"
                    special_occlusion[r][c] = "J"
    people_walkable_cells = _walkable_cells_from_occlusion(
        land, people_occlusion
    )
    special_walkable_cells = _walkable_cells_from_occlusion(
        land, special_occlusion
    )
    if not special_walkable_cells:
        raise ValueError(
            "Cannot spawn g1: the map has no valid walkable cells under special occlusion"
        )

    population = [
        ["." for _ in range(cols)]
        for _ in range(rows)
    ]

    for r, c in people_walkable_cells:
        cell_seed = seed_bytes + f":population:{r}:{c}".encode("utf-8")
        digest = hashlib.sha256(cell_seed).digest()
        probability = int.from_bytes(digest, "big") / ((1 << 256) - 1)

        if PERSON_ASSETS and probability < density:
            asset_index = int.from_bytes(digest[:8], "big") % len(PERSON_ASSETS)
            population[r][c] = PERSON_ASSETS[asset_index]

    special_seed = hashlib.sha256(
        seed_bytes + f":population:{SPECIAL_PERSON_ASSET}".encode("utf-8")
    ).digest()
    special_index = (
        int.from_bytes(special_seed, "big") % len(special_walkable_cells)
    )
    special_row, special_col = special_walkable_cells[special_index]
    population[special_row][special_col] = SPECIAL_PERSON_ASSET

    return population


def print_population(population):
    """Print the population grid to stdout."""
    for row in population:
        print(" ".join(row))


def print_occlusion(occlusion):
    """Print the occlusion grid to stdout."""
    for row in occlusion:
        print(" ".join(row))
