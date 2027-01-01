import sys
import colorsys
import math
from PIL import Image

FALLBACK = (34, 211, 238)


def accent_from_image(img):
    # Quantize visible pixels only; transparent RGB channels are not accents.
    img = img.convert("RGBA")
    img.thumbnail((100, 100))
    visible = [(r, g, b) for r, g, b, a in img.getdata() if a >= 128]
    if not visible:
        return FALLBACK

    palette_img = Image.new("RGB", (len(visible), 1))
    palette_img.putdata(visible)
    palette_img = palette_img.convert("P", palette=Image.ADAPTIVE, colors=8).convert("RGB")
    colors = palette_img.getcolors(10000)
    minimum_count = max(1, math.ceil(len(visible) * 0.02))

    vibrant = []
    neutral = []
    for count, rgb in colors:
        if count < minimum_count:
            continue
        _, s, v = colorsys.rgb_to_hsv(*(channel / 255.0 for channel in rgb))
        if v > 0.4:
            neutral.append((count * v, count, rgb))
            if s > 0.3:
                # Prefer a visible, chromatic region rather than an isolated
                # saturated pixel or tiny decorative highlight.
                vibrant.append((count * (2.0 * s + v), count, rgb))

    if vibrant:
        return max(vibrant)[2]
    if neutral:
        return max(neutral)[2]
    return FALLBACK


def main():
    try:
        with Image.open(sys.argv[1]) as img:
            best_color = accent_from_image(img)
    except Exception:
        best_color = FALLBACK
    print("{:02X}{:02X}{:02X}".format(*best_color))


if __name__ == "__main__":
    main()
