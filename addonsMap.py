
# addonsMap.py


# ============================================================
# BORDI E MARCIAPIEDI INTORNO AGLI ISOLATI
# ============================================================

def fill_sidewalks_angles(landscape):
    rows = len(landscape)
    cols = len(landscape[0]) if rows else 0
    corner_cells = set()

    for r in range(rows):
        for c in range(cols):
            if landscape[r][c] not in ("O", "B"):
                continue

            for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
                nr = r + dr
                nc = c + dc
                if not (0 <= nr < rows and 0 <= nc < cols):
                    continue
                if landscape[nr][c] != "_" or landscape[r][nc] != "_":
                    continue
                if landscape[nr][nc] in (".", "P"):
                    corner_cells.add((nr, nc))

    for r, c in corner_cells:
        landscape[r][c] = "_"

    return landscape


def _fill_cluster_borders(landscape, placed_clusters=None):
    """
    Crea i marciapiedi intorno agli isolati.

    Le celle O rappresentano gli isolati.
    Le celle _ rappresentano i marciapiedi.
    """

    rows = len(landscape)
    cols = len(landscape[0]) if rows else 0

    border_cells = set()

    for r in range(rows):
        for c in range(cols):

            if landscape[r][c] != "O":
                continue

            for dr, dc in [
                (-1, 0),
                (1, 0),
                (0, -1),
                (0, 1),
            ]:
                nr = r + dr
                nc = c + dc

                if not (0 <= nr < rows and 0 <= nc < cols):
                    continue

                if landscape[nr][nc] in (".","S","H"):
                    border_cells.add((nr, nc))

    for r, c in border_cells:
        landscape[r][c] = "_"

    fill_sidewalks_angles(landscape)
    return landscape


# ============================================================
# FUNZIONI DI SUPPORTO PER LE PIAZZE
# ============================================================

def _rect_coords(r, c, height, width):
    """
    Restituisce le coordinate di un rettangolo.
    """

    return [
        (r + dr, c + dc)
        for dr in range(height)
        for dc in range(width)
    ]


def _collect_square_empty_clusters(landscape):
    """
    Individua il quadrato vuoto massimo che parte da ogni cella.
    """

    rows = len(landscape)
    cols = len(landscape[0]) if rows else 0
    if not rows or not cols:
        return []

    largest = [[0] * cols for _ in range(rows)]
    for r in range(rows - 1, -1, -1):
        for c in range(cols - 1, -1, -1):
            if landscape[r][c] != ".":
                continue
            largest[r][c] = 1
            if r + 1 < rows and c + 1 < cols:
                largest[r][c] += min(
                    largest[r + 1][c],
                    largest[r][c + 1],
                    largest[r + 1][c + 1],
                )

    empty_clusters = []
    for r in range(rows):
        for c in range(cols):
            size = largest[r][c]
            if size:
                empty_clusters.append((r, c, size))
    return empty_clusters


def _inner_square_coords(r, c, size, margin=2):
    """
    Restituisce le coordinate interne di un quadrato,
    lasciando un margine.
    """

    inner_size = size - margin * 2

    if inner_size <= 0:
        return []

    return _rect_coords(
        r + margin,
        c + margin,
        inner_size,
        inner_size,
    )


# ============================================================
# INSERIMENTO DELLE PIAZZE
# ============================================================

def _insert_plazas(landscape, max_plazas=None):
    """
    Inserisce piazze U nelle aree quadrate libere.

    Le piazze hanno un'area interna da 2x2 a 4x4 e un bordo libero
    di due celle, così restano separate dalla viabilità circostante.
    """

    empty_clusters = _collect_square_empty_clusters(landscape)
    reserved_cells = set()
    inserted = 0
    padding = 2

    for target_inner_size in range(4, 1, -1):
        required_size = target_inner_size + padding * 2
        candidates = [
            cluster
            for cluster in empty_clusters
            if cluster[2] >= required_size
        ]
        candidates.sort(key=lambda cluster: (-cluster[2], cluster[0], cluster[1]))

        for r, c, size in candidates:
            if max_plazas is not None and inserted >= max_plazas:
                return landscape

            if size > required_size:
                offset = (size - required_size) // 2
                r += offset
                c += offset
                size = required_size

            used_box = _rect_coords(r, c, size, size)
            if any(cell in reserved_cells for cell in used_box):
                continue
            if not all(landscape[row][col] == "." for row, col in used_box):
                continue

            inner_coords = _inner_square_coords(r, c, size, margin=padding)
            for row, col in inner_coords:
                landscape[row][col] = "U"

            reserved_cells.update(used_box)
            inserted += 1

    return landscape


# ============================================================
# ATTRAVERSAMENTI PEDONALI
# ============================================================

def _insert_crosswalks(
    landscape,
    crosswalk_width=1,
    placed_clusters=None,
    exact_gap=5,
    width=None,
):
    """
    Inserisce attraversamenti solo nei corridoi tra isolati allineati.

    ``S`` identifica un attraversamento verticale e ``H`` uno orizzontale,
    così i renderer possono scegliere la direzione delle strisce.
    """

    if width is not None:
        crosswalk_width = width

    rows = len(landscape)
    cols = len(landscape[0]) if rows else 0

    if rows == 0 or cols == 0 or not placed_clusters:
        return landscape

    clusters_by_bottom = {}
    clusters_by_left = {}
    for cluster in placed_clusters:
        r0, c0, r1, c1 = cluster
        clusters_by_bottom.setdefault(r1, []).append(cluster)
        clusters_by_left.setdefault(c0, []).append(cluster)

    def paint_vertical(top, bottom):
        r0, c0, _, c1 = top
        _, pc0, pr1, pc1 = bottom
        overlap_start = max(c0, pc0)
        overlap_end = min(c1, pc1)
        if overlap_end - overlap_start + 1 < crosswalk_width:
            return
        center = (overlap_start + overlap_end) // 2
        first_col = center - (crosswalk_width - 1) // 2
        for col in range(first_col, first_col + crosswalk_width):
            if not 0 <= col < cols:
                continue
            for row in range(pr1 + 1, r0):
                if 0 <= row < rows and landscape[row][col] in (".", "_", "|"):
                    landscape[row][col] = "S"

    def paint_horizontal(right, left):
        r0, _, r1, c1 = right
        _, pc0, _, _ = left
        overlap_start = max(r0, left[0])
        overlap_end = min(r1, left[2])
        if overlap_end - overlap_start + 1 < crosswalk_width:
            return
        center = (overlap_start + overlap_end) // 2
        first_row = center - (crosswalk_width - 1) // 2
        for row in range(first_row, first_row + crosswalk_width):
            if not 0 <= row < rows:
                continue
            for col in range(c1 + 1, pc0):
                if 0 <= col < cols and landscape[row][col] in (".", "_", "|"):
                    landscape[row][col] = "H"

    for cluster in placed_clusters:
        r0, c0, r1, c1 = cluster
        for other in clusters_by_bottom.get(r0 - exact_gap - 1, []):
            paint_vertical(cluster, other)
        for other in clusters_by_left.get(c1 + exact_gap + 1, []):
            paint_horizontal(cluster, other)

    return landscape

# ============================================================
# FUNZIONE PUBBLICA: APPLICAZIONE DEGLI ADDON
# ============================================================

def apply_map_addons(
    landscape,
    crosswalk_width=1,
    max_plazas=None,
    placed_clusters=None,
):
    """
    Applica tutti gli elementi aggiuntivi alla mappa.

    Ordine:
    1. Bordi e marciapiedi degli isolati.
    2. Piazze.
    3. Attraversamenti pedonali.
    """
    landscape = _insert_crosswalks(
            landscape,
            crosswalk_width=crosswalk_width,
            placed_clusters=placed_clusters,
        )
    
    landscape = _fill_cluster_borders(landscape)

    landscape = _insert_plazas(
        landscape,
        max_plazas=max_plazas,
    )

    return landscape
