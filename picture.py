"""Draws a View as the 240x240 picture the keyboard shows."""

from PIL import Image, ImageDraw, ImageFont

from usage import Bar, View

SIZE = 240
LEFT, RIGHT = 14, 226
WHITE, NEAR_WHITE, TRACK, BRAND = (255, 255, 255), (225, 225, 225), (50, 50, 50), (222, 120, 85)
COLOURS = {
    "green": (90, 200, 120),
    "yellow": (240, 200, 60),
    "orange": (240, 140, 40),
    "red": (230, 70, 60),
}


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", size, index=1 if bold else 0)


def _draw_bar(draw: ImageDraw.ImageDraw, top: int, name: str, bar: Bar | None) -> None:
    draw.text((LEFT, top), name, font=_font(23), fill=WHITE)
    draw.text((RIGHT, top), f"{bar.percent}%" if bar else "-", font=_font(25, True), fill=WHITE, anchor="ra")
    if bar is None:
        return
    draw.rectangle((LEFT, top + 31, RIGHT, top + 45), fill=TRACK)
    if bar.percent > 0:
        end = LEFT + round((RIGHT - LEFT) * min(bar.percent, 100) / 100)
        draw.rectangle((LEFT, top + 31, end, top + 45), fill=COLOURS[bar.colour])
    draw.text((LEFT, top + 51), bar.reset_label, font=_font(22), fill=NEAR_WHITE)


def render(view: View) -> Image.Image:
    image = Image.new("RGB", (SIZE, SIZE), "black")
    draw = ImageDraw.Draw(image)
    draw.text((LEFT, 14), "CLAUDE", font=_font(22, True), fill=BRAND)
    if len(view.corner) > 3:  # a message rather than hours
        draw.text((RIGHT, 18), view.corner, font=_font(16, True), fill=WHITE, anchor="ra")
    else:
        draw.text((RIGHT, 12), view.corner, font=_font(24, True), fill=WHITE, anchor="ra")
    _draw_bar(draw, 56, "Session", view.session)
    _draw_bar(draw, 150, "Week", view.week)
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
