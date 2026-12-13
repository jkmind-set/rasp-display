"""Generate 3 scenic placeholder 960x640 photos for local Windows preview."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

OUT_DIR = Path(__file__).resolve().parent.parent / "sample_photos"


def make_gradient_scene(
    path: Path,
    top_rgb: tuple[int, int, int],
    bottom_rgb: tuple[int, int, int],
    sun_center: tuple[int, int],
    sun_color: tuple[int, int, int],
    hill_colors: list[tuple[int, int, int]],
    seed_offset: float,
) -> None:
    w, h = 960, 640
    img = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)

    # Sky gradient
    for y in range(h):
        t = y / (h - 1)
        r = int(top_rgb[0] + (bottom_rgb[0] - top_rgb[0]) * t)
        g = int(top_rgb[1] + (bottom_rgb[1] - top_rgb[1]) * t)
        b = int(top_rgb[2] + (bottom_rgb[2] - top_rgb[2]) * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    # Glowing sun/moon disc
    cx, cy = sun_center
    for radius, alpha_mix in [(110, 0.18), (82, 0.35), (56, 0.92)]:
        col = tuple(
            int(bottom_rgb[i] * (1 - alpha_mix) + sun_color[i] * alpha_mix)
            for i in range(3)
        )
        draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=col)

    # Layered silhouetted hills
    for layer_idx, col in enumerate(hill_colors):
        base_y = int(h * (0.58 + layer_idx * 0.12))
        amp = 48 - layer_idx * 10
        freq = 0.0055 + layer_idx * 0.0022
        pts = [(0, h)]
        for x in range(0, w + 16, 16):
            y = base_y + int(
                math.sin(x * freq + seed_offset + layer_idx * 1.7) * amp
                + math.cos(x * freq * 1.9 + layer_idx) * (amp * 0.4)
            )
            pts.append((x, y))
        pts.append((w, h))
        draw.polygon(pts, fill=col)

    img.save(path, format="JPEG", quality=90)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    make_gradient_scene(
        OUT_DIR / "01_golden_horizon.jpg",
        top_rgb=(24, 38, 76),
        bottom_rgb=(238, 132, 74),
        sun_center=(690, 250),
        sun_color=(255, 226, 150),
        hill_colors=[(64, 48, 84), (36, 30, 56), (18, 17, 32)],
        seed_offset=0.4,
    )
    make_gradient_scene(
        OUT_DIR / "02_alpine_aurora.jpg",
        top_rgb=(10, 24, 44),
        bottom_rgb=(28, 148, 142),
        sun_center=(280, 170),
        sun_color=(210, 250, 245),
        hill_colors=[(22, 68, 82), (14, 42, 58), (8, 22, 34)],
        seed_offset=2.1,
    )
    make_gradient_scene(
        OUT_DIR / "03_twilight_coast.jpg",
        top_rgb=(44, 22, 68),
        bottom_rgb=(214, 88, 128),
        sun_center=(480, 270),
        sun_color=(255, 198, 164),
        hill_colors=[(72, 32, 76), (42, 20, 52), (20, 12, 30)],
        seed_offset=4.2,
    )
    print(f"Generated 3 sample photos in {OUT_DIR}")


if __name__ == "__main__":
    main()
