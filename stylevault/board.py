"""Outfit board: real item photos arranged in a grid, with makeup shades as swatches."""
from PIL import Image, ImageDraw, ImageFont

from .colors import hex_to_rgb
from .rules import primary_color

WIDTH, MARGIN, GAP, COLUMNS = 1400, 60, 30, 4
TILE = (WIDTH - 2 * MARGIN - (COLUMNS - 1) * GAP) // COLUMNS
BACKGROUND, CARD, INK, MUTED = (246, 241, 234), (255, 255, 255), (42, 33, 26), (122, 109, 96)


def load_font(size: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default(size)


def _fit(image: Image.Image, box: int) -> Image.Image:
    fitted = image.convert("RGBA")
    fitted.thumbnail((box, box), Image.LANCZOS)
    return fitted


def _centered_text(draw: ImageDraw.ImageDraw, centre_x: int, y: int, text: str, font, fill) -> None:
    while draw.textlength(text, font=font) > TILE and len(text) > 4:
        text = text[:-2].rstrip() + "…"
    draw.text((centre_x - draw.textlength(text, font=font) / 2, y), text, font=font, fill=fill)


def build_board(title: str, subtitle: str, tiles: list[tuple[str, Image.Image]], swatches: list[tuple[str, str]]) -> Image.Image:
    rows = max(1, -(-len(tiles) // COLUMNS))
    row_height = TILE + 60
    header, swatch_band = 150, (170 if swatches else 0)
    height = header + rows * row_height + swatch_band + MARGIN
    board = Image.new("RGB", (WIDTH, height), BACKGROUND)
    draw = ImageDraw.Draw(board)
    draw.text((MARGIN, 50), title, font=load_font(54), fill=INK)
    draw.text((MARGIN, 112), subtitle, font=load_font(26), fill=MUTED)
    label_font = load_font(22)

    for index, (label, photo) in enumerate(tiles):
        col, row = index % COLUMNS, index // COLUMNS
        x, y = MARGIN + col * (TILE + GAP), header + row * row_height
        draw.rounded_rectangle((x, y, x + TILE, y + TILE), radius=22, fill=CARD)
        fitted = _fit(photo, TILE - 30)
        board.paste(fitted, (x + (TILE - fitted.width) // 2, y + (TILE - fitted.height) // 2), fitted)
        _centered_text(draw, x + TILE // 2, y + TILE + 14, label, label_font, INK)

    if swatches:
        y = header + rows * row_height + 10
        draw.text((MARGIN, y), "Makeup", font=load_font(30), fill=INK)
        for index, (label, hex_value) in enumerate(swatches):
            cx = MARGIN + 60 + index * 170
            draw.ellipse((cx - 38, y + 52, cx + 38, y + 128), fill=hex_to_rgb(hex_value), outline=(255, 255, 255), width=4)
            _centered_text(draw, cx, y + 136, label, load_font(20), MUTED)
    return board


def swatch_for(item: dict) -> tuple[str, str] | None:
    colour = primary_color(item)
    return (item["category"], colour["hex"]) if colour else None
