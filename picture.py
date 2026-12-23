"""Draws a View as the 240x240 picture the keyboard shows."""

from PIL import Image, ImageDraw, ImageFont

from usage import NOT_UPDATED, Bar, View

SIZE = 240
LEFT, RIGHT = 8, 232
WHITE, TRACK = (255, 255, 255), (95, 95, 95)
COLOURS = {
    "green": (0, 255, 90),
    "yellow": (255, 230, 0),
    "orange": (255, 140, 0),
    "red": (255, 40, 40),
}


def _text(draw: ImageDraw.ImageDraw, x: int, baseline: int, text: str, size: int) -> None:
    font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", size, index=1)  # bold
    draw.text((x, baseline), text, font=font, fill=WHITE, anchor="ls" if x == LEFT else "rs")


def _draw_bar(draw: ImageDraw.ImageDraw, top: int, name: str, bar: Bar | None, corner: str = "") -> None:
    percent = f"{bar.percent}%" if bar else "-"
    _text(draw, LEFT, top + 34, name, 29)
    _text(draw, RIGHT, top + 34, percent, 46 if len(percent) < 4 else 38)
    if bar is None:
        return
    draw.rectangle((LEFT, top + 43, RIGHT, top + 67), fill=TRACK)
    if bar.percent > 0:
        end = LEFT + round((RIGHT - LEFT) * min(bar.percent, 100) / 100)
        draw.rectangle((LEFT, top + 43, end, top + 67), fill=COLOURS[bar.colour])
    _text(draw, LEFT, top + 97, bar.reset_label, 29)
    _text(draw, RIGHT, top + 97, corner, 22 if corner == NOT_UPDATED else 29)


def render(view: View) -> Image.Image:
    image = Image.new("RGB", (SIZE, SIZE), "black")
    draw = ImageDraw.Draw(image)
    _draw_bar(draw, 8, "Session", view.session, view.corner)
    _draw_bar(draw, 128, "Week", view.week)
    return image


def encode(image: Image.Image) -> bytes:
    """RGB565, high byte first, column by column: the order the keyboard expects."""
    out = bytearray()
    pixels = image.load()
    for x in range(image.width):
        for y in range(image.height):
            r, g, b = pixels[x, y]
            out += ((r >> 3) << 11 | (g >> 2) << 5 | b >> 3).to_bytes(2, "big")
    return bytes(out)
