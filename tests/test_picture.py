import pytest

from picture import COLOURS, encode, render
from PIL import Image
from usage import Bar, View


def bar(percent=50, colour="green"):
    return Bar(percent, colour, "resets 18:20", 0)


def test_encodes_columns_of_big_endian_rgb565():
    image = Image.new("RGB", (2, 2))
    image.putdata([(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255)])
    assert encode(image).hex() == "f800001f07e0ffff"


def test_picture_fills_the_screen():
    image = render(View("4h", bar(), bar()))
    assert (image.mode, image.size) == ("RGB", (240, 240))
    assert len(encode(image)) == 115200


@pytest.mark.parametrize("colour", ["green", "yellow", "orange", "red"])
def test_bar_is_drawn_in_its_colour(colour):
    image = render(View("", bar(50, colour), bar(0)))
    assert image.getpixel((60, 94)) == COLOURS[colour]
    assert image.getpixel((200, 94)) == (50, 50, 50)


def test_empty_bar_has_no_fill():
    assert render(View("", bar(0), bar(0))).getpixel((14, 94)) == (50, 50, 50)


def test_overfull_bar_stays_inside_the_margins():
    image = render(View("", bar(130, "red"), None))
    assert image.getpixel((226, 94)) == COLOURS["red"]
    assert image.getpixel((227, 94)) == (0, 0, 0)


def test_missing_week_draws_no_bar():
    image = render(View("", bar(), None))
    assert image.getpixel((60, 188)) == (0, 0, 0)


def test_corner_text_is_drawn():
    assert render(View("4h", bar(), bar())) != render(View("", bar(), bar()))
    assert render(View("not updated", bar(), bar())) != render(View("", bar(), bar()))
