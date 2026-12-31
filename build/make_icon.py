"""Generate PulseWatch PNG and ICO application icons."""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw


def _render_icon() -> Image.Image:
    scale = 4
    size = 256 * scale
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(
        (16 * scale, 16 * scale, 240 * scale, 240 * scale),
        radius=48 * scale,
        fill="#19243b",
    )
    pulse_points = [
        (43, 132),
        (81, 132),
        (101, 99),
        (123, 167),
        (147, 80),
        (168, 132),
        (213, 132),
    ]
    draw.line(
        [(x * scale, y * scale) for x, y in pulse_points],
        fill="#76e3ad",
        width=12 * scale,
        joint="curve",
    )
    return image.resize((256, 256), Image.Resampling.LANCZOS)


def generate_icons(output_root: Path) -> tuple[Path, Path]:
    """Write the Windows ICO and Linux PNG under the given build directory."""
    windows_dir = output_root / "windows"
    linux_dir = output_root / "linux"
    windows_dir.mkdir(parents=True, exist_ok=True)
    linux_dir.mkdir(parents=True, exist_ok=True)

    icon = _render_icon()
    png_path = linux_dir / "pulsewatch.png"
    ico_path = windows_dir / "pulsewatch.ico"
    icon.save(png_path, format="PNG", optimize=True)
    icon.save(ico_path, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
    return ico_path, png_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="Build directory containing the windows/ and linux/ output folders",
    )
    arguments = parser.parse_args()
    ico_path, png_path = generate_icons(arguments.output_root)
    print(f"Generated {ico_path} and {png_path}")


if __name__ == "__main__":
    main()