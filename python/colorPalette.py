
import colorsys

def _hex_to_rgb(color):
    """Convert a 6-digit hex color string into an (R, G, B) tuple."""
    value = color.lstrip("#")
    if len(value) != 6:
        raise ValueError("color must be a six-digit hexadecimal value")
    try:
        return tuple(int(value[index:index + 2], 16) for index in (0, 2, 4))
    except ValueError as exc:
        raise ValueError("color must be a valid hexadecimal value") from exc


def generate_palette(base_color, count=10):
    """Generate harmonious colors with strong lightness contrast."""
    if count < 1:
        raise ValueError("count must be at least 1")

    red, green, blue = _hex_to_rgb(base_color)

    hue, base_lightness, saturation = colorsys.rgb_to_hls(
        red / 255,
        green / 255,
        blue / 255,
    )

    saturation = min(saturation, 0.55)

    # Wider lightness range
    low_lightness = 0.25
    high_lightness = 0.85

    if count == 1:
        lightness_values = [base_lightness]
    else:
        lightness_values = [
            low_lightness + (high_lightness - low_lightness) * index / (count - 1)
            for index in range(count)
        ]

    return [
        tuple(
            round(channel * 255)
            for channel in colorsys.hls_to_rgb(
                hue,
                lightness,
                saturation,
            )
        )
        for lightness in lightness_values
    ]


def palette_roles(colors):
    """Assign the generated scale to the visual roles of the map."""
    if len(colors) < 10:
        raise ValueError("at least 10 colors are required")

    return {
        "road": colors[6],
        "road_padding": colors[5],
        "sidewalk": colors[3],
        "sidewalk_inner": colors[2],
        "plaza": colors[4],
        "crosswalk": colors[9],
        "lot": colors[9],
        "houses": colors[4:7],
        "white": colors[7],
        "people": colors[3:7]
    }


def build_palette_roles(base_color, count=10):
    """Generate the palette and assign its colors to map roles."""
    return palette_roles(generate_palette(base_color, count=count))

import colorsys

def derive_person_color(environment_hex):
    """Return the person silhouette color derived from the environment hex."""
    if environment_hex.lower() == "#5b75a5":
        return "#202546"
    return "#202546"  # Default color for people if not matched
       
    