import hashlib
import math
import random
from datetime import datetime, timezone

from addonsMap import (
    _fill_cluster_borders,
    _insert_crosswalks,
    _insert_plazas,
)
from fillHouses import (
    _populate_clusters_with_houses,
    removeNoneHouses,
)
from isolati import generate_clusters, roadpadding


from utils import next_hash_int as _next_hash_int

TREE_CONFIG = {
    "A": {
        "image": "assets/urbanObject/A.png",
        "weight": 0.45,
    },
    "B": {
        "image": "assets/urbanObject/B.png",
        "weight": 0.5,
    },
    "D": {
        "image": "assets/urbanObject/D.png",
        "weight": 0.05,
    }
}

SATURATION = 0.3  # saturation of the tree map on sidewalks
PLAZA_SATURATION = 0.4  # saturation of the tree map on plazas

VIABLE_TILES = ["U", "_", "|"]  # tiles that can have trees: sidewalks and squares not in occlusion map

OCCLUSION_PADDING = 3
OCCLUDER_TILE = "O"
OCCLUSION_MARKER = "J"
EMPTY_TILE = "."





def generate_landscape(cols, rows, seed=None, return_houses=False):
    """Generate the 2D city grid for standalone tree-map testing."""
    landscape = [["." for _ in range(cols)] for _ in range(rows)]

    landscape, placed = generate_clusters(landscape, seed)

    exact_gap = 5  # Da ricavare dalla configurazione degli isolati

    _insert_crosswalks(
        landscape,
        placed_clusters=placed,
        exact_gap=exact_gap,
    )
    _fill_cluster_borders(landscape, placed)

    effective_seed = seed if seed is not None else datetime.now(timezone.utc).strftime("%Y-%m-%d")
    state_bytes = _next_hash_int(str(effective_seed).encode("utf-8"))[1]

    landscape = _insert_plazas(landscape)
    roadpadding(landscape)

    landscape, houses_by_cell = _populate_clusters_with_houses(
        landscape,
        placed,
        seed=state_bytes,
        return_houses=True,
    )

    removeNoneHouses(landscape, houses_by_cell)

    if return_houses:
        return landscape, houses_by_cell

    return landscape


def _compute_occlusion(land, padding=OCCLUSION_PADDING):
    """Compute a boolean occlusion mask behind house ('O') tiles."""
    if padding < 0:
        raise ValueError("padding must be non-negative")

    rows = len(land)
    cols = len(land[0]) if rows else 0
    occluded = [[False for _ in range(cols)] for _ in range(rows)]
    directions = ((-1, 0), (0, -1), (-1, -1))

    for r in range(rows):
        for c in range(cols):
            if land[r][c] != OCCLUDER_TILE:
                continue

            for dr, dc in directions:
                for distance in range(1, padding + 1):
                    nr = r + dr * distance
                    nc = c + dc * distance
                    if 0 <= nr < rows and 0 <= nc < cols:
                        occluded[nr][nc] = True

    return occluded


def generate_tree_occlusion_map(tree_map):
    """Build a boolean occlusion mask covering trees and their 4-connected neighbors."""
    rows = len(tree_map)
    cols = len(tree_map[0]) if rows else 0
    if any(len(row) != cols for row in tree_map):
        raise ValueError("tree_map must be rectangular")

    occluded = [[False for _ in range(cols)] for _ in range(rows)]
    blocked_offsets = ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1))
    tree_types = set(TREE_CONFIG)

    for r in range(rows):
        for c in range(cols):
            if tree_map[r][c] not in tree_types:
                continue
            for dr, dc in blocked_offsets:
                nr = r + dr
                nc = c + dc
                if 0 <= nr < rows and 0 <= nc < cols:
                    occluded[nr][nc] = True

    return occluded


def _cell_probability(seed_bytes: bytes, tag: str, r: int, c: int) -> float:
    """Return a deterministic pseudo-random float in [0, 1] for a grid cell."""
    cell_seed = seed_bytes + f":{tag}:{r}:{c}".encode("utf-8")
    digest = hashlib.sha256(cell_seed).digest()
    return int.from_bytes(digest, "big") / ((1 << 256) - 1)


def _normalize_tree_weights():
    """Validate TREE_CONFIG weights and return normalized (tree_type, probability) pairs."""
    if not TREE_CONFIG:
        raise ValueError("TREE_CONFIG must contain at least one tree type")

    weights = []
    for tree_type, settings in TREE_CONFIG.items():
        if not isinstance(tree_type, str) or not tree_type or tree_type == EMPTY_TILE:
            raise ValueError("Tree identifiers must be non-empty strings other than '.'")
        if not isinstance(settings, dict):
            raise ValueError(f"Configuration for tree {tree_type!r} must be a dictionary")

        weight = settings.get("weight")
        if (
            not isinstance(weight, (int, float))
            or not math.isfinite(weight)
            or weight < 0
        ):
            raise ValueError(f"Weight for tree {tree_type!r} must be a finite non-negative number")
        weights.append((tree_type, weight))

    total = sum(weight for _, weight in weights)
    if not math.isfinite(total) or total <= 0:
        raise ValueError("TREE_CONFIG weights must sum to a finite positive value")

    return [(tree_type, weight / total) for tree_type, weight in weights]


def generate_tree_map(
    land,
    seed=None,
    saturation: float = SATURATION,
    padding: int = OCCLUSION_PADDING,
    viable_tiles=VIABLE_TILES,
    plaza_saturation: float = PLAZA_SATURATION,
):
    """Deterministically place weighted tree types on unoccluded viable tiles."""
    if not 0 <= saturation <= 1:
        raise ValueError("saturation must be between 0 and 1")
    if not 0 <= plaza_saturation <= 1:
        raise ValueError("plaza_saturation must be between 0 and 1")

    tree_weights = _normalize_tree_weights()
    viable_set = set(viable_tiles)

    rows = len(land)
    cols = len(land[0]) if rows else 0
    occluded = _compute_occlusion(land, padding=padding)

    tree_map = [[EMPTY_TILE for _ in range(cols)] for _ in range(rows)]
    if rows == 0 or cols == 0:
        return tree_map

    seed_bytes = str(seed if seed is not None else "default").encode("utf-8")

    for r in range(rows):
        for c in range(cols):
            if land[r][c] not in viable_set or occluded[r][c]:
                continue

            spawn_roll = _cell_probability(seed_bytes, "trees:spawn", r, c)
            cell_saturation = (
                plaza_saturation if land[r][c] == "U"
                else saturation
            )
            if spawn_roll < cell_saturation:
                kind_roll = _cell_probability(seed_bytes, "trees:kind", r, c)
                cumulative_weight = 0.0
                for tree_type, weight in tree_weights:
                    cumulative_weight += weight
                    if kind_roll < cumulative_weight:
                        tree_map[r][c] = tree_type
                        break
                else:
                    tree_map[r][c] = tree_weights[-1][0]

    return tree_map


def print_tree_map(tree_map):
    """Print the tree map grid to stdout."""
    for row in tree_map:
        print(" ".join(row))


if __name__ == "__main__":
    chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    random_string = "".join(random.choices(chars, k=10))
    random_string = None
    print(f"Seed: {random_string}")

    land, houses_by_cell = generate_landscape(
        25,
        25,
        seed=random_string,
        return_houses=True,
    )
    tree_map = generate_tree_map(
        land,
        seed=random_string,
        saturation=SATURATION,
        plaza_saturation=PLAZA_SATURATION,
        padding=OCCLUSION_PADDING,
    )

    print("\nTREE MAP:")
    print_tree_map(tree_map)