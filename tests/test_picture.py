import pytest
from PIL import Image

from picture import COLOURS, TRACK, encode, render
from usage import NOT_UPDATED, Bar, View

BLACK = (0, 0, 0)
SESSION_BAR, WEEK_BAR = 60, 180  # a row of pixels inside each bar


def bar(percent=50, colour="green", label="18:20"):
    return Bar(percent, colour, label, 0)


def widest_gap(image, top, bottom):
    """Width in pixels of the widest empty strip between two texts on the same line."""
    strip = image.crop((8, top, 232, bottom))
    empty = [strip.crop((x, 0, x + 1, strip.height)).getbbox() is None for x in range(strip.width)]
    runs = "".join("." if e else "#" for e in empty).strip(".").split("#")
    return max(map(len, runs))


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
    assert image.getpixel((60, SESSION_BAR)) == COLOURS[colour]
    assert image.getpixel((200, SESSION_BAR)) == TRACK


def test_empty_bar_has_no_fill():
    assert render(View("", bar(0), bar(0))).getpixel((8, SESSION_BAR)) == TRACK


def test_overfull_bar_stays_inside_the_margins():
    image = render(View("", bar(130, "red"), None))
    assert image.getpixel((232, SESSION_BAR)) == COLOURS["red"]
    assert image.getpixel((233, SESSION_BAR)) == BLACK


def test_missing_week_draws_no_bar():
    assert render(View("", bar(), None)).getpixel((60, WEEK_BAR)) == BLACK


@pytest.mark.parametrize("percent", [2, 69, 100, 130])
def test_name_and_percentage_do_not_touch(percent):
    assert widest_gap(render(View("3h", bar(percent), bar())), 0, 50) >= 8


@pytest.mark.parametrize("corner", ["4h", "<1h", NOT_UPDATED])
def test_reset_time_and_corner_do_not_touch(corner):
    image = render(View(corner, bar(), bar()))
    assert image != render(View("", bar(), bar()))
    assert widest_gap(image, 77, 112) >= 8


def test_longest_week_label_fits():
    image = render(View("", bar(), bar(label="Wed 20:00")))
    assert image.crop((233, 0, 240, 240)).getbbox() is None
