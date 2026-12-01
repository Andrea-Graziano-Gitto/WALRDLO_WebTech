import random
from landscape import generate_landscape, print_landscape
from population import generate_population_map, print_population


if __name__ == "__main__":
    chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    random_string = "".join(random.choices(chars, k=10))
    print(f"Seed: {random_string}")
    land, houses_by_cell = generate_landscape(
        20,
        20,
        seed=random_string,
        return_houses=True,
    )
    print_landscape(land)

    population = generate_population_map(
        land,
        seed=random_string,
        density=0.08,
        houses_by_cell=houses_by_cell,
    )
    print("\nPOPULATION MAP:")
    print_population(population)