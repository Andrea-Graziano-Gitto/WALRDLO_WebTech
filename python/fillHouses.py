
# fillHouses.py

from dataclasses import dataclass
from collections import defaultdict
import random
from utils import rect_coords as _rect_coords


# ============================================================
# CONFIGURAZIONE CASE
# ============================================================

HOUSE_PRESETS = [
    {"name": "1x1", "h": 1, "w": 1, "dz": 1.35, "color": "#b5e7fa"},
    {"name": "1x2", "h": 2, "w": 1, "dz": 2.15, "color": "#5cb8dc"},
    {"name": "2x1", "h": 1, "w": 2, "dz": 2.65, "color": "#398eb2"},
    {"name": "1x3", "h": 3, "w": 1, "dz": 1.80, "color": "#84d0ee"},
    {"name": "3x1", "h": 1, "w": 3, "dz": 3.10, "color": "#276b8a"},
    {"name": "2x2", "h": 2, "w": 2, "dz": 2.45, "color": "#a2dcf2"},
]

PRESETS_BY_NAME = {
    preset["name"]: preset
    for preset in HOUSE_PRESETS
}


@dataclass
class House:
    r0: int
    c0: int
    h: int
    w: int
    dz: float
    color: str
    preset_name: str


HOUSE_CONSTRAINTS = {
    "min_houses_per_cluster": 1,
    "house_area_coverage": 0.70,
    "max_houses_per_type": {
        "1x1": 1,
        "1x2": 1,
        "2x1": 2,
        "1x3": 3,
        "3x1": 3,
        "2x2": 3,
    },
}


# ============================================================
# FUNZIONI DI SUPPORTO
# ============================================================




def _ensure_min_three_house_types(house_types):
    """
    Ensure at least three house types are present when at least three presets exist.
    """

    available_types = list(PRESETS_BY_NAME.keys())

    if len(available_types) < 3:
        return house_types

    for house_type in available_types:
        if len(house_types) >= 3:
            break

        if house_type not in house_types:
            house_types.append(house_type)

    return house_types


# ============================================================
# POPOLAMENTO DEGLI ISOLATI
# ============================================================

def _populate_clusters_with_houses(
    landscape,
    placed_clusters,
    seed=None,
    return_houses=False,
):
    """
    Place houses inside city block clusters.

    placed_clusters contains the cluster bounding boxes returned by generate_clusters().
    House coordinates are returned separately from the landscape grid.
    """

    seed_bytes = str(seed if seed is not None else "default").encode("utf-8")
    houses_by_cell = {}
    rows = len(landscape)
    cols = len(landscape[0]) if rows else 0
    max_per_type = HOUSE_CONSTRAINTS["max_houses_per_type"]
    coverage = HOUSE_CONSTRAINTS["house_area_coverage"]

    for cluster_index, cluster in enumerate(placed_clusters):
        r0, c0, r1, c1 = cluster
        r0, c0 = max(0, r0), max(0, c0)
        r1, c1 = min(rows - 1, r1), min(cols - 1, c1)
        if r0 > r1 or c0 > c1:
            continue

        block_h = r1 - r0 + 1
        block_w = c1 - c0 + 1
        target_area = max(1, int(block_h * block_w * coverage + 0.999999))
        occupied = set()
        house_counts = defaultdict(int)
        used = set()

        positions = [(r, c) for r in range(r0, r1 + 1) for c in range(c0, c1 + 1)]
        random.Random(f"{seed_bytes!r}:house-position:{cluster_index}").shuffle(positions)

        occupied_area = 0
        cluster_houses = []
        for rr, cc in positions:
            if occupied_area >= target_area:
                break
            remaining = target_area - occupied_area
            fitting = []
            for preset in HOUSE_PRESETS:
                ph, pw = preset["h"], preset["w"]
                if ph * pw <= remaining and house_counts[preset["name"]] < max_per_type.get(preset["name"], 0):
                    if rr + ph <= r1 + 1 and cc + pw <= c1 + 1:
                        coords = {(r, c) for r in range(rr, rr + ph) for c in range(cc, cc + pw)}
                        if coords.isdisjoint(occupied) and all(
                            landscape[r][c] == "O" for r, c in coords
                        ):
                            fitting.append((preset, coords))
            if not fitting:
                continue
            preset, coords = random.Random(
                f"{seed_bytes!r}:preset:{cluster_index}:{rr}:{cc}"
            ).choice(fitting)
            house = House(
                r0=rr,
                c0=cc,
                h=preset["h"],
                w=preset["w"],
                dz=preset["dz"],
                color=preset["color"],
                preset_name=preset["name"],
            )
            cluster_houses.append(house)
            used.add(preset["name"])
            house_counts[preset["name"]] += 1
            occupied.update(coords)
            occupied_area += preset["h"] * preset["w"]
            for r, c in coords:
                houses_by_cell[(r, c)] = house

    if return_houses:
        return landscape, houses_by_cell
    return landscape


# ============================================================
# RIMOZIONE CELLE O SENZA CASA
# ============================================================

def removeNoneHouses(landscape, houses):
    """
    Convert unoccupied 'O' cells into inner sidewalk ('B') cells.

    Cells occupied by houses remain 'O'.
    """

    rows = len(landscape)
    cols = len(landscape[0]) if rows else 0

    occupied = set()

    if isinstance(houses, dict):
        occupied = set(houses.keys())
    else:
        for house in houses:
            occupied.update(
                _rect_coords(house.r0, house.c0, house.h, house.w)
            )

    for r in range(rows):
        for c in range(cols):

            if landscape[r][c] != "O":
                continue

            if (r, c) not in occupied:
                landscape[r][c] = "B"

    return landscape


# ============================================================
# FUNZIONE PUBBLICA
# ============================================================

def fill_houses(
    landscape,
    placed_clusters,
    seed=None,
    return_houses=True,
):
    """
    Populate clusters with houses and convert unoccupied cluster cells to sidewalks.
    """

    landscape, houses = _populate_clusters_with_houses(
        landscape,
        placed_clusters,
        seed=seed,
        return_houses=True,
    )

    landscape = removeNoneHouses(
        landscape,
        houses,
    )

    if return_houses:
        return landscape, houses

    return landscape
