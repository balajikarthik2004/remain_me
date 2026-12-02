"""Pip, a procedural desktop robot drawn with Pillow."""

import math

from PIL import Image, ImageDraw


ROBOT_ACTIONS = {
    "Hop": 25,
    "Spin": 29,
    "Squish": 24,
    "Nod": 28,
    "Dance": 64,
    "Sleep": 115,
}

ROBOT_FINISHES = {
    "Lagoon": ("#217F86", "#56C4C3", "#ACF5DB", "#FFAAC4"),
    "Ember": ("#A53733", "#F47757", "#FFDFAB", "#FFF078"),
    "Orchid": ("#5D438E", "#AF86E7", "#F1D8FE", "#7CE8E6"),
    "Glacier": ("#34669C", "#74ADD9", "#DEF3FF", "#FFBA93"),
    "Moss": ("#506E39", "#8CA854", "#E0F3A8", "#FFCF7F"),
    "Graphite": ("#3C435B", "#747D95", "#DFE9FC", "#F690BC"),
}
DEFAULT_FINISH = "Lagoon"


def _spring(age, damping, frequency):
    return math.exp(-damping * age) * math.sin(frequency * age)


def render_pip(size, *, frame=0, age=0, pose="idle", tilt=0, moving=False,
               active=False, animate=True, finish=DEFAULT_FINISH):
    """Return a transparent frame with a separate hover shadow."""
    scale = 3
    dark, shell, light, signal = ROBOT_FINISHES[finish]
    bob, angle, squash, turn = 0.0, 0.0, 1.0, 1.0
    front = True
    if animate:
        bob = math.sin(frame * 0.16) * (4.0 if moving else 2.0)
        angle = tilt * 0.55 + math.sin(frame * 0.11) * 2.5
        if pose in ("Hop", "happy"):
            bob -= 11 * _spring(age, 0.115, 0.43)
        elif pose == "Spin":
            progress = min(age / 20, 1)
            eased = progress * progress * (3 - 2 * progress)
            orientation = math.cos(math.tau * eased)
            turn = max(0.14, abs(orientation))
            front = orientation >= 0
            angle += 14 * _spring(age, 0.07, 0.39)
        elif pose == "Squish":
            squash -= 0.34 * _spring(age, 0.11, 0.52)
        elif pose == "Nod":
            angle += 21 * _spring(age, 0.10, 0.55)
            bob += 4 * _spring(age, 0.10, 0.55)
        elif pose == "Dance":
            envelope = min(age / 5, max(0, 64 - age) / 10, 1)
            bob -= 7 * envelope * abs(math.sin(age * 0.32))
            angle += 16 * envelope * math.sin(age * 0.32)
        elif pose == "Sleep":
            bob = 4 + math.sin(age * 0.12) * 1.4
            angle = -7

    def box(x1, y1, x2, y2):
        return tuple(round(value * scale) for value in (x1, y1, x2, y2))

    sprite = Image.new("RGBA", (100 * scale, 100 * scale))
    draw = ImageDraw.Draw(sprite)
    draw.line(box(64, 34, 72, 21), fill=dark, width=4 * scale)
    draw.line(box(72, 21, 79, 21), fill=dark, width=4 * scale)
    draw.ellipse(box(75, 16, 85, 26), fill=dark)
    draw.ellipse(box(77, 17, 84, 24), fill=signal if active or pose != "Sleep" else shell)
    draw.ellipse(box(78, 18, 80, 20), fill="#FFFFFF")

    draw.rounded_rectangle(box(15, 45, 28, 62), 4 * scale, fill=dark)
    draw.rounded_rectangle(box(73, 42, 85, 59), 4 * scale, fill=dark)
    draw.line(box(19, 49, 19, 57), fill=light, width=2 * scale)
    draw.line(box(81, 46, 81, 54), fill=light, width=2 * scale)
    draw.rounded_rectangle(box(21, 32, 79, 75), 14 * scale, fill=dark, outline="#172A3A", width=scale)
    draw.rounded_rectangle(box(23, 33, 77, 70), 12 * scale, fill=shell)
    draw.line(box(36, 36, 63, 36), fill=light, width=scale)
    if front:
        draw.rounded_rectangle(box(28, 40, 72, 63), 8 * scale, fill="#142439", outline="#0B1826", width=scale)
        draw.line(box(34, 43, 65, 43), fill="#2E4860", width=scale)
        for x in (47, 50, 53):
            draw.ellipse(box(x, 66, x + 1, 67), fill=dark)

        for x in (40, 60):
            if pose in ("Sleep", "focus") or (animate and pose == "idle" and frame % 93 in (89, 90)):
                draw.rounded_rectangle(box(x - 5, 51, x + 5, 53), scale, fill=light)
            elif pose in ("happy", "Hop", "Dance"):
                draw.arc(box(x - 6, 47, x + 6, 58), 196, 344, fill=light, width=3 * scale)
            elif pose in ("Spin", "Squish"):
                draw.ellipse(box(x - 5, 47, x + 5, 57), outline=light, width=2 * scale)
            else:
                shift = 2 if tilt < -4 else -2 if tilt > 4 else 0
                draw.rounded_rectangle(box(x - 3 + shift, 46, x + 3 + shift, 57), 2 * scale, fill=light)
    else:
        draw.rounded_rectangle(box(37, 40, 63, 63), 6 * scale, fill=dark)
        for y in (46, 51, 56):
            draw.rounded_rectangle(box(43, y, 57, y + 2), scale, fill="#142439")

    # Rescale and rotate around the body so the hover shadow stays on the floor.
    body = sprite.crop(box(12, 13, 88, 78))
    if not front:
        body = body.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if turn != 1 or squash != 1:
        body = body.resize((round(body.width * turn / max(squash, 0.85)), round(body.height * squash)),
                           Image.Resampling.BICUBIC)
    if angle:
        body = body.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    result = Image.new("RGBA", sprite.size)
    shadow = 13 + bob * 0.25
    ImageDraw.Draw(result).ellipse(box(50 - shadow, 83, 50 + shadow, 88), fill=(30, 45, 60, 105))
    result.alpha_composite(body, ((result.width - body.width) // 2, round((46 + bob) * scale) - body.height // 2))
    return result.resize(size, Image.Resampling.LANCZOS)
