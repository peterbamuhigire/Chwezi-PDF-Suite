"""Page geometry shared by the PDF overlay and the desktop A4 preview."""

from math import cos, radians, sin

from reportlab.lib.pagesizes import A4

A4_WIDTH, A4_HEIGHT = A4


def fit_signature(page_width, page_height, width, height, rotation):
    """Return image size and rotated bounds, scaling down only if necessary."""
    angle = radians(rotation)
    c, s = abs(cos(angle)), abs(sin(angle))
    box_width = width * c + height * s
    box_height = width * s + height * c
    factor = min(1, page_width / box_width, page_height / box_height)
    return width * factor, height * factor, box_width * factor, box_height * factor


def from_corner(position, max_x, max_y, x_offset, y_offset):
    """Map edge distances to a lower-left PDF point within the available travel."""
    x = min(x_offset, max_x)
    y = min(y_offset, max_y)
    return (
        max_x - x if position.endswith("right") else x,
        max_y - y if position.startswith("top") else y,
    )
