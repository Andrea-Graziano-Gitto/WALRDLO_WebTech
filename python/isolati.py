
import hashlib
from utils import next_hash_int as _next_hash_int


# ============================================================
# CONFIGURAZIONE ISOLATI
# ============================================================

DIRECTIONS = [
    (-1, 0),  # north (up)
    (0, 1),   # east (right)
    (1, 0),   # south (down)
    (0, -1),  # west (left)
]

CLUSTER_SHAPES = [
    # Piccoli e compatti
    (1, 1), (1, 2), (2, 1),
    (2, 2), (2, 3), (3, 2),

    # Rettangolari medi - orizzontali
    (2, 4), (3, 4), (3, 5),
    (4, 5),

    # Rettangolari medi - verticali
    (4, 2), (4, 3), (5, 3),
    (5, 4),

    # Quadrati grandi
    (3, 3), (4, 4), (5, 5),

    # Allungati orizzontali
    (2, 5), (2, 6), (3, 6),

    # Allungati verticali
    (5, 2), (6, 2), (6, 3),

    # Forme particolari
    (3, 7), (7, 3),
    (4, 6), (6, 4),
]

CLUSTER_CONSTRAINTS = {
    "tile_size": 50,
    "placement_attempts": 500,
    "min_gap": 5,
    "max_gap": 8,
}


# ============================================================
# HASH DETERMINISTICO
# ============================================================




def _deterministic_shuffle(items, state_bytes, tag):
    """Deterministically shuffle a list using SHA-256 hashing."""
    arr = list(items)

    for i in range(len(arr) - 1, 0, -1):
        h_int, state_bytes = _next_hash_int(
            state_bytes + f":{tag}:{i}".encode("utf-8")
        )

        j = h_int % (i + 1)
        arr[i], arr[j] = arr[j], arr[i]

    return arr, state_bytes


# ============================================================
# CONTROLLO POSIZIONAMENTO
# ============================================================

def _can_place(
    placed_clusters,
    r0,
    c0,
    h,
    w,
    min_gap=4,
    rows=None,
    cols=None,
):
    """Check whether a cluster of size (h, w) at (r0, c0) fits within bounds and min_gap."""
    r1 = r0 + h - 1
    c1 = c0 + w - 1

    if rows is not None and cols is not None:
        if r0 < 0 or c0 < 0 or r1 >= rows or c1 >= cols:
            return False

    for pr0, pc0, pr1, pc1 in placed_clusters:

        gap_r = max(
            0,
            pr0 - r1 - 1,
            r0 - pr1 - 1,
        )

        gap_c = max(
            0,
            pc0 - c1 - 1,
            c0 - pc1 - 1,
        )

        if gap_r < min_gap and gap_c < min_gap:
            return False

    return True


def _allowed_clusters_for_map(clusters, rows, cols):
    """Filter cluster shapes that fit within 70% of the map dimensions."""
    max_h = max(2, int(rows * 0.7))
    max_w = max(2, int(cols * 0.7))

    filtered = [
        (h, w)
        for (h, w) in clusters
        if h <= max_h and w <= max_w
    ]

    if filtered:
        return filtered

    fallback = [
        (h, w)
        for (h, w) in clusters
        if h <= rows and w <= cols
    ]

    return fallback if fallback else [(1, 1)]


def _get_placement_gap(rows, cols):
    """Return the configured (min_gap, max_gap) for cluster placement."""
    del rows, cols

    return (
        CLUSTER_CONSTRAINTS["min_gap"],
        CLUSTER_CONSTRAINTS["max_gap"],
    )


# ============================================================
# DISEGNO ISOLATI SULLA GRIGLIA
# ============================================================

def _stamp_cluster(landscape, r0, c0, h, w, char="O"):
    """Stamp a rectangular cluster of characters onto the landscape grid."""
    rows = len(landscape)
    cols = len(landscape[0])

    r_start = max(0, r0)
    r_end = min(rows, r0 + h)

    c_start = max(0, c0)
    c_end = min(cols, c0 + w)

    for r in range(r_start, r_end):
        row = landscape[r]

        for c in range(c_start, c_end):
            row[c] = char


# ============================================================
# GENERAZIONE ISOLATI
# ============================================================

def generate_clusters(landscape, seed=None):
    """Deterministically place city block clusters ('O') on the landscape grid."""
    min_gap = CLUSTER_CONSTRAINTS["min_gap"]
    max_gap = CLUSTER_CONSTRAINTS["max_gap"]

    exact_gap = max_gap if min_gap == max_gap else min_gap

    rows = len(landscape)
    cols = len(landscape[0]) if rows else 0

    if rows == 0 or cols == 0:
        return landscape, []

    if seed is None:
        effective_seed = __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc
        ).strftime("%Y-%m-%d")
    else:
        effective_seed = str(seed)

    tile_size = CLUSTER_CONSTRAINTS["tile_size"]

    num_tiles_r = (rows + tile_size - 1) // tile_size
    num_tiles_c = (cols + tile_size - 1) // tile_size

    placed = []
    placed_by_tile = {}

    for tile_r in range(num_tiles_r):
        for tile_c in range(num_tiles_c):

            r_start = tile_r * tile_size
            r_end = min(rows, r_start + tile_size)

            c_start = tile_c * tile_size
            c_end = min(cols, c_start + tile_size)

            tile_h = r_end - r_start
            tile_w = c_end - c_start

            nearby_placed = []

            for nr in range(
                max(0, tile_r - 1),
                min(num_tiles_r, tile_r + 2),
            ):
                for nc in range(
                    max(0, tile_c - 1),
                    min(num_tiles_c, tile_c + 2),
                ):
                    nearby_placed.extend(
                        placed_by_tile.get((nr, nc), [])
                    )

            local_placed = []

            tile_seed = (
                f"{effective_seed}:tile:{tile_r}:{tile_c}"
                .encode("utf-8")
            )

            hash_int, state_bytes = _next_hash_int(tile_seed)

            tile_clusters = _allowed_clusters_for_map(
                CLUSTER_SHAPES,
                tile_h,
                tile_w,
            )

            start_row = r_start + (hash_int % tile_h)

            hash_int, state_bytes = _next_hash_int(
                state_bytes + b":col"
            )

            start_col = c_start + (hash_int % tile_w)

            h, w = tile_clusters[
                hash_int % len(tile_clusters)
            ]

            # ------------------------------------------------
            # Primo tentativo di posizionamento
            # ------------------------------------------------

            if (
                start_row + h <= r_end
                and start_col + w <= c_end
                and _can_place(
                    nearby_placed,
                    start_row,
                    start_col,
                    h,
                    w,
                    min_gap=min_gap,
                    rows=rows,
                    cols=cols,
                )
            ):

                cluster = (
                    start_row,
                    start_col,
                    start_row + h - 1,
                    start_col + w - 1,
                )

                _stamp_cluster(
                    landscape,
                    *cluster[:2],
                    h,
                    w,
                    "O",
                )

                placed.append(cluster)
                local_placed.append(cluster)
                nearby_placed.append(cluster)

            # ------------------------------------------------
            # Tentativi di posizionamento direzionale
            # ------------------------------------------------

            for attempt in range(
                CLUSTER_CONSTRAINTS["placement_attempts"]
            ):

                hash_int, state_bytes = _next_hash_int(
                    state_bytes + f":dir:{attempt}".encode("utf-8")
                )

                dr, dc = DIRECTIONS[
                    hash_int % len(DIRECTIONS)
                ]

                hash_int, state_bytes = _next_hash_int(
                    state_bytes + f":size:{attempt}".encode("utf-8")
                )

                h, w = tile_clusters[
                    hash_int % len(tile_clusters)
                ]

                hash_int, state_bytes = _next_hash_int(
                    state_bytes + f":jitter:{attempt}".encode("utf-8")
                )

                jitter = (hash_int % 3) - 1

                if local_placed:

                    hash_int, state_bytes = _next_hash_int(
                        state_bytes + f":ref:{attempt}".encode("utf-8")
                    )

                    ref_r0, ref_c0, ref_r1, ref_c1 = (
                        local_placed[
                            hash_int % len(local_placed)
                        ]
                    )

                    if dr == -1:
                        r0 = ref_r0 - exact_gap - h
                        c0 = ref_c0 + jitter

                    elif dr == 1:
                        r0 = ref_r1 + exact_gap + 1
                        c0 = ref_c0 + jitter

                    elif dc == 1:
                        r0 = ref_r0 + jitter
                        c0 = ref_c1 + exact_gap + 1

                    else:
                        r0 = ref_r0 + jitter
                        c0 = ref_c0 - exact_gap - w

                else:

                    r0 = r_start + (hash_int % tile_h)

                    hash_int, state_bytes = _next_hash_int(
                        state_bytes + f":c0:{attempt}".encode("utf-8")
                    )

                    c0 = c_start + (hash_int % tile_w)

                if (
                    r0 < r_start
                    or c0 < c_start
                    or r0 + h > r_end
                    or c0 + w > c_end
                ):
                    continue

                if _can_place(
                    nearby_placed,
                    r0,
                    c0,
                    h,
                    w,
                    min_gap=min_gap,
                    rows=rows,
                    cols=cols,
                ):

                    cluster = (
                        r0,
                        c0,
                        r0 + h - 1,
                        c0 + w - 1,
                    )

                    _stamp_cluster(
                        landscape,
                        r0,
                        c0,
                        h,
                        w,
                        "O",
                    )

                    placed.append(cluster)
                    local_placed.append(cluster)
                    nearby_placed.append(cluster)

            # ------------------------------------------------
            # Riempimento deterministico degli spazi disponibili
            # ------------------------------------------------

            row_order, state_bytes = _deterministic_shuffle(
                range(r_start, r_end),
                state_bytes,
                "rows",
            )

            col_order, state_bytes = _deterministic_shuffle(
                range(c_start, c_end),
                state_bytes,
                "cols",
            )

            size_order, state_bytes = _deterministic_shuffle(
                tile_clusters,
                state_bytes,
                "sizes",
            )

            for r0 in row_order:
                for c0 in col_order:
                    for h, w in size_order:

                        if (
                            r0 + h > r_end
                            or c0 + w > c_end
                        ):
                            continue

                        if _can_place(
                            nearby_placed,
                            r0,
                            c0,
                            h,
                            w,
                            min_gap=min_gap,
                            rows=rows,
                            cols=cols,
                        ):

                            cluster = (
                                r0,
                                c0,
                                r0 + h - 1,
                                c0 + w - 1,
                            )

                            _stamp_cluster(
                                landscape,
                                r0,
                                c0,
                                h,
                                w,
                                "O",
                            )

                            placed.append(cluster)
                            local_placed.append(cluster)
                            nearby_placed.append(cluster)

                            break

            placed_by_tile[(tile_r, tile_c)] = local_placed


    return landscape, placed


def roadpadding(landscape):
    """Add a road padding border ('P') around urban elements."""
    rows = len(landscape)
    cols = len(landscape[0]) if rows else 0
    padding_cells = set()

    for r in range(rows):
        for c in range(cols):
            if landscape[r][c] in ("_", "1", "2", "3", "4", "P", "U", "S","H"):
                for dr, dc in [
                    (-1, 0),
                    (1, 0),
                    (0, -1),
                    (0, 1),
                    (-1, -1),
                    (-1, 1),
                    (1, -1),
                    (1, 1),
                ]:
                    nr = r + dr
                    nc = c + dc

                    if not (0 <= nr < rows and 0 <= nc < cols):
                        continue

                    if landscape[nr][nc] == ".":
                        padding_cells.add((nr, nc))

    for r, c in padding_cells:
        landscape[r][c] = "P"

    return landscape
