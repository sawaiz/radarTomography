"""Turn the raw 64 x 32 Blender render into a labelled concept poster.

Run with the project virtual environment:
  .venv/bin/python blender/caption_fullbody.py <raw.png> <output.png>
"""
from pathlib import Path
import sys
import textwrap

from PIL import Image, ImageDraw, ImageFont


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default(size=size)


def wrapped(draw, text, face, width):
    words, lines, current = text.split(), [], ""
    for word in words:
        trial = f"{current} {word}".strip()
        if draw.textlength(trial, font=face) <= width:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    raw = Image.open(src).convert("RGB")
    width, height = raw.size
    header = int(width * 0.215)
    footer = int(width * 0.175)
    ink = (5, 11, 18)
    canvas = Image.new("RGB", (width, height + header + footer), ink)
    canvas.paste(raw, (0, header))
    draw = ImageDraw.Draw(canvas)

    white = (244, 250, 252)
    mist = (186, 211, 220)
    amber = (255, 154, 74)
    dim = (150, 174, 185)
    margin = int(width * 0.05)
    title_font = font("/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf", int(width * 0.060))
    label_font = font("/System/Library/Fonts/Supplemental/Arial.ttf", int(width * 0.0225))
    note_font = font("/System/Library/Fonts/Supplemental/Arial Bold.ttf", int(width * 0.0225))
    small_font = font("/System/Library/Fonts/Supplemental/Arial.ttf", int(width * 0.0175))
    detail_font = font("/System/Library/Fonts/Supplemental/Arial.ttf", int(width * 0.016))

    # Header: accent, title, subtitle, and right-aligned array fact sheet.
    draw.rectangle((margin, int(width * 0.032), margin + int(width * 0.12), int(width * 0.032) + 7), fill=amber)
    draw.text((margin, int(width * 0.043)), "SAWAIZ 64 × 32", font=title_font, fill=white)
    draw.text((margin, int(width * 0.128)),
              "Full-body ring-array concept", font=label_font, fill=mist)
    draw.text((margin, int(width * 0.158)),
              "2.4 / 5.8 GHz tomography  ·  no EM run and no reconstruction at this scale",
              font=small_font, fill=dim)
    right = width - margin
    for i, (text, face, color) in enumerate([
        ("2,048 nodes", label_font, amber),
        ("64 per ring  ×  32 rings", small_font, white),
        ("1.37 m outer Ø  ·  1.80 m tall", small_font, mist),
    ]):
        box = draw.textbbox((0, 0), text, font=face)
        draw.text((right - (box[2] - box[0]), int(width * 0.045) + i * int(width * 0.038)), text,
                  font=face, fill=color)

    # Footer: explicit model qualification and the geometry basis.
    y = header + height + int(width * 0.036)
    draw.text((margin, y),
              "Illustrative geometry concept — not a simulated or reconstructed scan",
              font=note_font, fill=white)
    y += int(width * 0.048)
    note = ("Each node is a simplified 64 mm hex housing carrying an A16-style 42/22 mm ring and a "
            "13 mm patch; detailed PCB, second passive ring, switches and electronics are not modelled. "
            "A front sector is cut away for visibility only. Geometry uses the current 64.4 mm pitch and "
            "16.37 mm inward reach.")
    for line in wrapped(draw, note, detail_font, width - 2 * margin):
        draw.text((margin, y), line, font=detail_font, fill=dim)
        y += int(width * 0.024)

    dst.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dst, optimize=True)
    print("wrote", dst, canvas.size)


if __name__ == "__main__":
    main()
