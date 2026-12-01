
import os
from PIL import Image
import numpy as np


from utils import HOUSES_DIR, PEOPLE_DIR

HOUSE_DIR = HOUSES_DIR
PEOPLE_DIR = PEOPLE_DIR

HOUSE_ANCHORS = {}
PERSON_ANCHORS = {}


def _calculate_bottom_center_anchor(image_path, alpha_threshold=10):
    """Compute the bottom-center non-transparent anchor point of an RGBA image."""
    image = Image.open(image_path).convert("RGBA")
    data = np.array(image)

    alpha = data[:, :, 3]
    ys, xs = np.where(alpha > alpha_threshold)

    if len(xs) == 0:
        raise ValueError(f"Empty image: {image_path}")

    bottom_y = ys.max()
    bottom_xs = xs[ys == bottom_y]

    anchor_x = int(round((bottom_xs.min() + bottom_xs.max()) / 2))
    anchor_y = int(bottom_y)

    return anchor_x, anchor_y


def calculate_house_anchor(image_path, alpha_threshold=10):
    """Compute the south vertex of a house's isometric base."""
    return _calculate_bottom_center_anchor(image_path, alpha_threshold)


def calculate_person_anchor(image_path, alpha_threshold=10):
    """Compute the foot contact anchor point of a person sprite."""
    return _calculate_bottom_center_anchor(image_path, alpha_threshold)


def calculate_anchors(directory, anchor_function, verbose=False):
    """
    Scan a directory of PNGs and compute anchor points using the given function.
    """
    anchors = {}

    if not os.path.isdir(directory):
        if verbose:
            print(f"Directory non trovata: {directory}")
        return anchors

    for filename in sorted(os.listdir(directory)):

        if not filename.lower().endswith(".png"):
            continue

        name = os.path.splitext(filename)[0]
        image_path = os.path.join(directory, filename)

        anchor = anchor_function(image_path)
        anchors[name] = anchor

        if verbose:
            print(f'"{name}": {anchor},')

    return anchors


HOUSE_ANCHORS = calculate_anchors(
    HOUSE_DIR,
    calculate_house_anchor,
)

PERSON_ANCHORS = calculate_anchors(
    PEOPLE_DIR,
    calculate_person_anchor,
)


if __name__ == "__main__":
    print("\nHOUSE ANCHORS:")
    calculate_anchors(HOUSE_DIR, calculate_house_anchor, verbose=True)
    print("\nPERSON ANCHORS:")
    calculate_anchors(PEOPLE_DIR, calculate_person_anchor, verbose=True)
    print("\nHOUSE_ANCHORS =", HOUSE_ANCHORS)
    print("\nPERSON_ANCHORS =", PERSON_ANCHORS)
