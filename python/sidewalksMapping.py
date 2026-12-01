
from landscape import generate_landscape, print_landscape


# ============================================================
# SIMBOLI
# ============================================================

SIDEWALK = ("_", "|")
CROSSWALK = ("S", "H")
ROAD = ("P", ".")
ROAD_FOR_CLASSIFICATION = ("P", ".", "S", "H")
DIRECTIONS = ("N", "E", "S", "W")
CORNER_CANDIDATE = "L"


# ============================================================
# VICINATO
# ============================================================

def get_neighborhood(matrix, r, c):
    """Return the 4-connected neighbors (N, S, E, W) of cell (r, c)."""
    rows = len(matrix)
    cols = len(matrix[0]) if rows else 0

    return {
        "N": matrix[r - 1][c] if r > 0 else None,
        "S": matrix[r + 1][c] if r < rows - 1 else None,
        "E": matrix[r][c + 1] if c < cols - 1 else None,
        "W": matrix[r][c - 1] if c > 0 else None,
    }


# ============================================================
# CLASSIFICAZIONE
# ============================================================

def classify_sidewalk(neighborhood):
    """Classify a sidewalk cell into a border/corner/inner code based on adjacent road tiles."""
    border_codes = {"N": "5", "E": "6", "S": "7", "W": "8"}
    road_directions = {
        direction
        for direction in DIRECTIONS
        if neighborhood[direction] in ROAD_FOR_CLASSIFICATION
    }

    consecutive_sides = (
        ("N", "E"),
        ("E", "S"),
        ("S", "W"),
        ("W", "N"),
    )
    if any(
        first in road_directions and second in road_directions
        for first, second in consecutive_sides
    ):
        return CORNER_CANDIDATE

    for direction in DIRECTIONS:
        if direction in road_directions:
            return border_codes[direction]

    return "9"


# ============================================================
# GENERAZIONE MASK
# ============================================================

def generate_region_mask(
    landscape,
    target_symbols,
    road_symbols=ROAD_FOR_CLASSIFICATION,
    crosswalk_symbols=CROSSWALK,
    codes=("1", "2", "3", "4", "5", "6", "7", "8", "9"),
):
    """Classify a region; None treats every non-target neighbor as a border."""
    if len(codes) != 9:
        raise ValueError("codes must contain 9 region mask symbols")

    c_nw, c_ne, c_sw, c_se, b_n, b_e, b_s, b_w, inner_code = codes
    rows = len(landscape)
    cols = len(landscape[0]) if rows else 0
    mask = [["." for _ in range(cols)] for _ in range(rows)]
    border_codes = {"N": b_n, "E": b_e, "S": b_s, "W": b_w}
    consecutive_sides = (("N", "E"), ("E", "S"), ("S", "W"), ("W", "N"))
    region_corner_codes = {
        frozenset(("N", "E")): c_nw,
        frozenset(("N", "W")): c_ne,
        frozenset(("E", "S")): c_sw,
        frozenset(("S", "W")): c_se,
    }

    for r in range(rows):
        for c in range(cols):
            if landscape[r][c] not in target_symbols:
                continue

            neighborhood = get_neighborhood(landscape, r, c)
            if road_symbols is None:
                road_directions = {
                    direction
                    for direction in DIRECTIONS
                    if neighborhood[direction] not in target_symbols
                }
            else:
                road_directions = {
                    direction
                    for direction in DIRECTIONS
                    if neighborhood[direction] in road_symbols
                }

            corner = next(
                (
                    region_corner_codes[frozenset((first, second))]
                    for first, second in consecutive_sides
                    if first in road_directions and second in road_directions
                ),
                None,
            )
            if corner is not None:
                mask[r][c] = (
                    corner if road_symbols is None else CORNER_CANDIDATE
                )
            else:
                for direction in DIRECTIONS:
                    if direction in road_directions:
                        mask[r][c] = border_codes[direction]
                        break
                else:
                    mask[r][c] = inner_code

    corner_updates = []
    patterns = (
        ((0, -1, b_n), (1, 0, b_e), c_nw),
        ((0, 1, b_n), (1, 0, b_w), c_ne),
        ((0, -1, b_s), (-1, 0, b_e), c_sw),
        ((0, 1, b_s), (-1, 0, b_w), c_se),
    )
    for r in range(rows):
        for c in range(cols):
            if mask[r][c] != CORNER_CANDIDATE:
                continue

            corner_code = "."
            for first, second, code in patterns:
                first_r, first_c = r + first[0], c + first[1]
                second_r, second_c = r + second[0], c + second[1]
                if not (
                    0 <= first_r < rows
                    and 0 <= first_c < cols
                    and 0 <= second_r < rows
                    and 0 <= second_c < cols
                ):
                    continue

                if (
                    mask[first_r][first_c] == first[2]
                    and mask[second_r][second_c] == second[2]
                ):
                    corner_code = code
                    break

            corner_updates.append((r, c, corner_code))

    for r, c, code in corner_updates:
        mask[r][c] = code

    if crosswalk_symbols:
        for r in range(rows):
            for c in range(cols):
                if landscape[r][c] not in crosswalk_symbols:
                    continue

                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nr = r + dr
                    nc = c + dc
                    if (
                        0 <= nr < rows
                        and 0 <= nc < cols
                        and landscape[nr][nc] in target_symbols
                    ):
                        mask[nr][nc] = inner_code

    return mask


def generate_sidewalks_mask(landscape):
    """Generate a 9-code orientation mask for sidewalk tiles."""
    return generate_region_mask(
        landscape,
        target_symbols=SIDEWALK,
        road_symbols=ROAD_FOR_CLASSIFICATION,
        crosswalk_symbols=CROSSWALK,
    )


# ============================================================
# CONVERSIONE MATRICE IN STRINGA
# ============================================================

def matrix_to_string(matrix):
    """Convert a 2D character matrix into a newline-separated string."""
    return "\n".join("".join(row) for row in matrix)


# ============================================================
# TEST
# ============================================================

if __name__ == "__main__":

    landscape = generate_landscape(20, 20, seed="test")

    sidewalks_mask = generate_sidewalks_mask(landscape)

    print("LANDSCAPE:")
    print_landscape(landscape)

    print("\nSIDEWALKS MASK:")
    print(matrix_to_string(sidewalks_mask))
