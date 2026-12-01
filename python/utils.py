import hashlib
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(PROJECT_ROOT, "assets")
HOUSES_DIR = os.path.join(ASSETS_DIR, "houses")
PEOPLE_DIR = os.path.join(ASSETS_DIR, "people")
URBAN_OBJECT_DIR = os.path.join(ASSETS_DIR, "urbanObject")


def next_hash_int(seed_bytes):
    """Compute the SHA-256 digest of seed_bytes and return (int_value, hex_bytes)."""
    digest = hashlib.sha256(seed_bytes).hexdigest()
    return int(digest, 16), digest.encode("utf-8")


def lerp_color(hex_color, factor):
    """Lighten (factor > 1) or darken (factor < 1) a hex color."""
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    r = max(0, min(255, int(r * factor)))
    g = max(0, min(255, int(g * factor)))
    b = max(0, min(255, int(b * factor)))
    return f"#{r:02x}{g:02x}{b:02x}"


def rect_coords(r, c, height, width):
    """Return all (row, col) coordinates inside a rectangle."""
    return [
        (r + dr, c + dc)
        for dr in range(height)
        for dc in range(width)
    ]
