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


def _next_hash_int(seed_bytes):
    digest = hashlib.sha256(seed_bytes).hexdigest()
    return int(digest, 16), digest.encode("utf-8")


def print_landscape(landscape):
    for row in landscape:
        print(" ".join(row))


def generate_landscape(cols, rows, seed=None, return_houses=False):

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
    """Compatibilita con i vecchi script: la generazione completa delle case e gia inclusa."""
    if return_houses:
        return landscape, {}
    return landscape