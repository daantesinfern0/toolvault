# ASCII TEST

# def art_box(width: int, height: int, border: str = "#", fill: str = " ") -> str:
#     top_bottom = border * width
#     middle = border + (fill * max(0, width - 2)) + border
#     lines = [top_bottom] + [middle for _ in range(max(0, height - 2))]
#     if height > 1:
#         lines.append(top_bottom)
#     return "\n".join(lines)

# print(art_box(18, 5, border="*", fill="."))


#   IMAGE TO ASCII WITH PILLOW

from PIL import Image


IMAGE_PATH = r"monet.jpg"
WIDTH = 150
NUMBER_RAMP = "1723546908"

def convert_to_ascii(image_path, width):
    img = Image.open(image_path).convert("RGB")

    orig_w, orig_h = img.size
    aspect_ratio = orig_h / orig_w
    new_height = int(width * aspect_ratio * 0.5)

    img = img.resize((width, new_height), Image.Resampling.LANCZOS)
    pixels = img.load()

    for y in range(new_height):
        line = []
        for x in range(width):
            r, g, b = pixels[x, y]

            brightness = (0.29 * r + 0.587 * g + 0.114 * b) / 255.0
            digit = NUMBER_RAMP[int(brightness * (len(NUMBER_RAMP) - 1))]

            line.append(f"\033[38;2;{r};{g};{b}m{digit}")

        print("".join(line) + "\033[0m")

convert_to_ascii(IMAGE_PATH, WIDTH)