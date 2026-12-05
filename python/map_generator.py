import random
import importlib
from datetime import datetime, timezone

from landscape import generate_landscape
from population import (
    generate_population_map,
    PEOPLE_OCCLUSION_PADDING,
)
from TreeMap import generate_tree_map

# Import module whose filename starts with a number
renderer = importlib.import_module("2dImage")

MAP_CONFIG = {
    "map_width": 15,
    "map_height": 15,
    "population_density": 0.9,

    # None uses today's UTC date; "random" generates a random seed.
    # Any other value is used as a fixed seed.
    "seed": "random",

    "tile_w": 32,
    "tile_h": 16,
    "render_scale": 2.0,

    "output_path": "landscape_iso.png",
}


def generate_map(
    config=None,
    return_seed=False,
    return_population=False,
):
    """Orchestrate terrain, tree, and population generation and render the isometric PNG."""
    if config is None:
        config = MAP_CONFIG

    width = config["map_width"]
    height = config["map_height"]
    density = config["population_density"]

    if width <= 0 or height <= 0:
        raise ValueError("Map dimensions must be positive.")

    if not 0 <= density <= 1:
        raise ValueError("Population density must be between 0 and 1.")

    seed = config["seed"]
    if seed is None:
        seed = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    elif seed == "random":
        chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        seed = "".join(random.choices(chars, k=10))
    else:
        seed = str(seed)

    print(f"Seed: {seed}")

    # Generate terrain and houses
    land, houses_by_cell = generate_landscape(
        width,
        height,
        seed=seed,
        return_houses=True,
    )

    # Generate trees
    tree_map = generate_tree_map(
        land,
        seed=seed,
    )

    # Generate population
    population = generate_population_map(
        land,
        seed=seed,
        density=density,
        padding=PEOPLE_OCCLUSION_PADDING,
        tree_map=tree_map,
        houses_by_cell=houses_by_cell,
    )

    # Render and save the PNG
    renderer.generate_iso(
        land,
        houses_by_cell,
        tile_w=config["tile_w"],
        tile_h=config["tile_h"],
        scale=config["render_scale"],
        population_map=population,
        seed=seed,
        tree_map=tree_map,
        tree_palette=renderer.TREE_PALETTE,
        output_path=config["output_path"],
    )

    # Return only the requested data
    result = {
        "output_path": config["output_path"],
    }

    if return_seed:
        result["seed"] = seed

    if return_population:
        result["population"] = population

    return result


if __name__ == "__main__":
    generate_map()