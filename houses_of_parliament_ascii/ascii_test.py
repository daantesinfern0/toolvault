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

# from PIL import Image

# IMAGE_PATH = r"monet2.jpg"
# WIDTH = 150
# NUMBER_RAMP = "1723546908"

# def convert_to_ascii(image_path, width):
#     img = Image.open(image_path).convert("RGB")

#     orig_w, orig_h = img.size
#     aspect_ratio = orig_h / orig_w
#     new_height = int(width * aspect_ratio * 0.5)

#     img = img.resize((width, new_height), Image.Resampling.LANCZOS)
#     pixels = img.load()

#     for y in range(new_height):
#         line = []
#         for x in range(width):
#             r, g, b = pixels[x, y]

#             brightness = (0.29 * r + 0.587 * g + 0.114 * b) / 255.0
#             digit = NUMBER_RAMP[int(brightness * (len(NUMBER_RAMP) - 1))]

#             line.append(f"\033[1;38;2;{r};{g};{b}m{digit}")

#         print("".join(line) + "\033[0m")

# convert_to_ascii(IMAGE_PATH, WIDTH)


import tkinter as tk
from PIL import Image, ImageDraw, ImageFont, ImageTk

# ==========================================
# 1. SETTINGS
# ==========================================
IMAGE_PATH = r"monet1.jpg"
BG_HEX = "#0f0f10"          # Deep charcoal background
BG_RGB = (15, 15, 16)       # Exact RGB equivalent of #0f0f10
COLUMNS = 300               # High resolution for crisp detail
FONT_SIZE = 100               # Clean, readable digit size
NUMBER_RAMP = "23576908"    # Thin/dim digits to thick/bright digits
BRIGHTNESS_COMPENSATION = 1.45  # Restores brightness lost to dark gaps between digits

def render_ascii_image(image_path, columns, font_size):
    img = Image.open(image_path).convert("RGB")

    # Load bold Consolas or Courier New
    try:
        font = ImageFont.truetype("consolab.ttf", font_size)
    except IOError:
        try:
            font = ImageFont.truetype("courbd.ttf", font_size)
        except IOError:
            font = ImageFont.load_default()

    # Measure tight bounding box so digits align cleanly without dark grid lines
    bbox = font.getbbox("8")
    char_w = bbox[2] - bbox[0]
    char_h = bbox[3] - bbox[1] + 1

    # Resize source painting to preserve exact original proportions
    orig_w, orig_h = img.size
    aspect_ratio = orig_h / orig_w
    rows = int(columns * aspect_ratio * (char_w / char_h))
    img = img.resize((columns, rows), Image.Resampling.LANCZOS)
    pixels = img.load()

    # Create #0f0f10 canvas
    canvas_w = columns * char_w
    canvas_h = rows * char_h
    ascii_canvas = Image.new("RGB", (canvas_w, canvas_h), color=BG_RGB)
    draw = ImageDraw.Draw(ascii_canvas)

    for y in range(rows):
        for x in range(columns):
            r, g, b = pixels[x, y]

            # Pick digit based on original luminance
            brightness = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
            digit = NUMBER_RAMP[int(brightness * (len(NUMBER_RAMP) - 1))]

            # Hue-preserving brightness scaling so colors match the original painting
            max_channel = max(r, g, b)
            if max_channel > 0:
                scale = min(BRIGHTNESS_COMPENSATION, 255.0 / max_channel)
                disp_r = int(r * scale)
                disp_g = int(g * scale)
                disp_b = int(b * scale)
            else:
                disp_r, disp_g, disp_b = BG_RGB

            draw.text(
                (x * char_w - bbox[0], y * char_h - bbox[1]),
                digit,
                fill=(disp_r, disp_g, disp_b),
                font=font
            )

    return ascii_canvas

def show_in_window():
    print("Rendering colored ASCII painting on #0f0f10...")
    ascii_img = render_ascii_image(IMAGE_PATH, COLUMNS, FONT_SIZE)

    root = tk.Tk()
    root.title("Monet Colored ASCII Viewer")
    root.configure(bg=BG_HEX)

    # Fit cleanly to screen
    screen_w = root.winfo_screenwidth() - 80
    screen_h = root.winfo_screenheight() - 100
    img_w, img_h = ascii_img.size

    if img_w > screen_w or img_h > screen_h:
        scale = min(screen_w / img_w, screen_h / img_h)
        ascii_img = ascii_img.resize((int(img_w * scale), int(img_h * scale)), Image.Resampling.LANCZOS)

    tk_img = ImageTk.PhotoImage(ascii_img)
    label = tk.Label(root, image=tk_img, bg=BG_HEX, borderwidth=0)
    label.pack(padx=10, pady=10)

    root.mainloop()

if __name__ == "__main__":
    show_in_window()
