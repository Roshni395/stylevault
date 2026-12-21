"""Draws synthetic sample garments and builds the README sample board. No personal photos are used."""
from pathlib import Path

from PIL import Image, ImageDraw

from stylevault.board import build_board

OUT = Path(__file__).resolve().parent.parent / "docs" / "assets"
SIZE = 400


def canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    return image, ImageDraw.Draw(image)


def kurta(colour: str) -> Image.Image:
    image, d = canvas()
    d.polygon([(130, 40), (270, 40), (330, 120), (300, 150), (270, 110), (285, 360), (115, 360), (130, 110), (100, 150), (70, 120)], fill=colour)
    d.line([(200, 40), (200, 120)], fill="#ffffff80", width=4)
    return image


def palazzo(colour: str) -> Image.Image:
    image, d = canvas()
    d.polygon([(120, 40), (280, 40), (340, 370), (215, 370), (200, 150), (185, 370), (60, 370)], fill=colour)
    return image


def jhumka(colour: str) -> Image.Image:
    image, d = canvas()
    for x in (130, 270):
        d.ellipse((x - 14, 60, x + 14, 88), fill=colour)
        d.polygon([(x - 40, 110), (x + 40, 110), (x + 20, 220), (x - 20, 220)], fill=colour)
        d.ellipse((x - 8, 220, x + 8, 236), fill=colour)
    return image


def juttis(colour: str) -> Image.Image:
    image, d = canvas()
    for x in (110, 290):
        d.ellipse((x - 70, 180, x + 70, 300), fill=colour)
        d.polygon([(x - 70, 240), (x - 40, 150), (x + 20, 170), (x + 70, 240)], fill=colour)
    return image


def clutch(colour: str) -> Image.Image:
    image, d = canvas()
    d.rounded_rectangle((60, 130, 340, 290), radius=28, fill=colour)
    d.ellipse((185, 195, 215, 225), fill="#f5e6b8")
    return image


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    tiles = [("Teal kurta", kurta("#00897b")), ("White palazzo", palazzo("#f1ede6")), ("Beige juttis", juttis("#d9c7a7")),
             ("Gold jhumkas", jhumka("#c9a227")), ("Gold clutch", clutch("#c9a227"))]
    swatches = [("lipstick", "#a3283d"), ("kajal", "#1c1714"), ("blush", "#e8837a")]
    board = build_board("Teal kurta look", "sangeet · evening · outdoors (sample items)", tiles, swatches)
    board.save(OUT / "sample-board.png")


if __name__ == "__main__":
    main()
