from isolati import generate_clusters, roadpadding
from addonsMap import (
    _insert_crosswalks,
    _fill_cluster_borders,
    _insert_plazas,
)
from fillHouses import (
    _populate_clusters_with_houses,
    removeNoneHouses,
)

import hashlib
from datetime import datetime, timezone
from utils import next_hash_int as _next_hash_int


def print_landscape(landscape):
    """Print the 2D landscape grid to stdout."""
    for row in landscape:
        print(" ".join(row))


def generate_landscape(cols, rows, seed=None, return_houses=False):
    """Generate the full 2D city grid with clusters, crosswalks, plazas, roads, and houses."""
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


def insert_houses_clusters(landscape, seed=None, return_houses=False):
    """Compatibility wrapper for older scripts: full house generation is already included."""
    if return_houses:
        return landscape, {}
    return landscape