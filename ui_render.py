"""Rendering antialiased delle barre e delle scrollbar.

Le forme sono disegnate con Pillow a 4x e ridotte con LANCZOS: i bordi
arrotondati e i gradienti risultano puliti, senza scalettature.
"""

import math

from PIL import Image, ImageDraw

SCALE = 4


def _vertical_gradient(size, top, bottom):
    width, height = size
    image = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(image)
    last = max(1, height - 1)
    for y in range(height):
        ratio = y / last
        color = tuple(
            int(top[index] + (bottom[index] - top[index]) * ratio)
            for index in range(3))
        draw.line([(0, y), (width, y)], fill=color)
    return image


def _rounded_mask(size, radius):
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size[0] - 1, size[1] - 1), radius=max(0, radius), fill=255)
    return mask


def _blend(first, second, ratio):
    ratio = max(0.0, min(1.0, ratio))
    return tuple(
        int(first[index] + (second[index] - first[index]) * ratio)
        for index in range(3))


def pill_thumb(width, height, hover=False):
    """Thumb arrotondato della scrollbar, con gradiente verticale."""
    width = max(2, int(width))
    height = max(2, int(height))
    big = (width * SCALE, height * SCALE)
    top = (176, 176, 176) if hover else (142, 142, 142)
    bottom = (118, 118, 118) if hover else (92, 92, 92)
    gradient = _vertical_gradient(big, top, bottom)
    mask = _rounded_mask(big, big[0] // 2)
    image = Image.new("RGBA", big, (0, 0, 0, 0))
    image.paste(gradient, (0, 0), mask)

    # Sottile riflesso superiore per dare volume. Con thumb molto sottili o
    # corti il rettangolo sarebbe invertito e Pillow solleverebbe ValueError.
    if big[0] - SCALE - 1 >= SCALE and big[1] // 2 >= SCALE:
        highlight = Image.new("L", big, 0)
        ImageDraw.Draw(highlight).rounded_rectangle(
            (SCALE, SCALE, big[0] - SCALE - 1, big[1] // 2),
            radius=max(1, (big[0] - SCALE) // 2), fill=46)
        image.paste(Image.new("RGBA", big, (255, 255, 255, 255)), (0, 0),
                    Image.composite(highlight, Image.new("L", big, 0), mask))
    return image.resize((width, height), Image.LANCZOS)


def _hex_rgba(value):
    value = str(value).lstrip("#")
    return tuple(int(value[index:index + 2], 16)
                 for index in (0, 2, 4)) + (255,)


def rounded_box(width, height, fill, border=None, border_width=1, radius=None):
    """Rettangolo arrotondato antialiased (RGBA) con bordo opzionale.

    Senza ``radius`` le estremità sono semicerchi (forma a pillola). Il canale
    alfa permette di appoggiarlo su qualsiasi sfondo senza angoli scuri.
    """
    width = max(4, int(width))
    height = max(4, int(height))
    corner_px = height / 2 if radius is None else min(height / 2, max(0, radius))
    edge = int(math.ceil(corner_px)) + int(math.ceil(border_width)) + 1
    tile = (2 * edge + 1, 2 * edge + 1 if height > 2 * edge + 1 else height)
    if width > tile[0] * 2:
        # Solo gli angoli richiedono il supersampling: si disegna un riquadro
        # piccolo e si allungano i tratti dritti (molto più veloce).
        small = _rounded_box(tile[0], tile[1], fill, border, border_width, corner_px)
        return _stretch(small, width, height, edge)
    return _rounded_box(width, height, fill, border, border_width, corner_px)


def _stretch(small, width, height, edge):
    """Ingrandisce un riquadro arrotondato lasciando intatti gli angoli."""
    def spans(size, target):
        if size == target:
            return [((0, size), (0, target))]
        return [((0, edge), (0, edge)),
                ((edge, size - edge), (edge, target - edge)),
                ((size - edge, size), (target - edge, target))]

    image = Image.new("RGBA", (width, height))
    for (sx0, sx1), (x0, x1) in spans(small.width, width):
        for (sy0, sy1), (y0, y1) in spans(small.height, height):
            part = small.crop((sx0, sy0, sx1, sy1))
            if part.size != (x1 - x0, y1 - y0):
                part = part.resize((x1 - x0, y1 - y0), Image.NEAREST)
            image.paste(part, (x0, y0))
    return image


def _rounded_box(width, height, fill, border, border_width, corner_px):
    big = (width * SCALE, height * SCALE)
    corner = corner_px * SCALE
    image = Image.new("RGBA", big, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    if border:
        draw.rounded_rectangle((0, 0, big[0] - 1, big[1] - 1), radius=corner,
                               fill=_hex_rgba(border))
        inset = max(1, int(border_width * SCALE))
        if big[0] - 1 - inset > inset and big[1] - 1 - inset > inset:
            draw.rounded_rectangle((inset, inset, big[0] - 1 - inset, big[1] - 1 - inset),
                                   radius=max(0, corner - inset), fill=_hex_rgba(fill))
    else:
        draw.rounded_rectangle((0, 0, big[0] - 1, big[1] - 1), radius=corner,
                               fill=_hex_rgba(fill))
    return image.resize((width, height), Image.LANCZOS)


def shine_band(width, height):
    """Riflesso che scorre sulle barre attive (RGBA, da sovrapporre)."""
    width = max(2, int(width))
    height = max(2, int(height))
    alpha = Image.new("L", (width, 1), 0)
    for x in range(width):
        sine = max(0.0, math.sin(math.pi * x / max(1, width - 1)))
        alpha.putpixel((x, 0), int(96 * (sine ** 1.4)))
    band = Image.new("RGBA", (width, height), (255, 255, 255, 0))
    band.putalpha(alpha.resize((width, height), Image.NEAREST))
    return band


def progress_bar(width, height, percent, mode="downloading", phase=0.0,
                 background=None, band=True):
    """Barra di avanzamento: traccia grigio chiaro + riempimento rosso.

    Se ``background`` è indicato (colore esadecimale), l'immagine viene
    composta su quello sfondo: i bordi arrotondati non mostrano più gli
    angoli scuri del canvas, soprattutto sulle righe selezionate.
    """
    width = max(4, int(width))
    height = max(4, int(height))
    big = (width * SCALE, height * SCALE)
    image = Image.new("RGBA", big, (0, 0, 0, 0))
    radius = big[1] // 2

    def finish():
        if background is None:
            return image.resize((width, height), Image.LANCZOS)
        base = Image.new("RGBA", big, _hex_rgba(background))
        base.alpha_composite(image)
        return base.convert("RGB").resize((width, height), Image.LANCZOS)

    # Traccia grigio chiaro con bordo tenue.
    track = _vertical_gradient(big, (238, 238, 238), (205, 205, 205))
    track_mask = _rounded_mask(big, radius)
    image.paste(track, (0, 0), track_mask)
    border = Image.new("L", big, 0)
    ImageDraw.Draw(border).rounded_rectangle(
        (0, 0, big[0] - 1, big[1] - 1), radius=radius,
        outline=255, width=max(1, SCALE // 2))
    image.paste(Image.new("RGBA", big, (120, 120, 120, 70)), (0, 0), border)

    percent = max(0.0, min(100.0, float(percent)))
    if percent <= 0:
        return finish()

    relative = percent / 100.0
    fill_width = max(1, int(round(big[0] * relative)))
    fill_width = min(fill_width, big[0])
    fill_radius = min(radius, fill_width // 2)

    if mode == "completed":
        top, bottom = (233, 38, 32), (166, 0, 0)
    elif mode == "paused":
        top, bottom = (148, 44, 38), (102, 10, 10)
    elif mode == "downloading":
        pulse = 0.5 + 0.5 * math.sin(phase)
        top = _blend((196, 20, 12), (255, 92, 66), pulse)
        bottom = _blend((124, 0, 0), (188, 0, 0), pulse)
    else:
        top, bottom = (206, 28, 20), (148, 0, 0)

    fill = _vertical_gradient((fill_width, big[1]), top, bottom)
    fill_mask = _rounded_mask((fill_width, big[1]), fill_radius)
    image.paste(fill, (0, 0), fill_mask)

    # Riflesso interno sul bordo superiore del riempimento.
    if fill_width > 2 * SCALE and big[1] // 2 > SCALE:
        gloss = Image.new("L", (fill_width, big[1]), 0)
        ImageDraw.Draw(gloss).rounded_rectangle(
            (SCALE, SCALE, fill_width - SCALE - 1, big[1] // 2),
            radius=max(1, fill_radius - SCALE), fill=52)
        image.paste(Image.new("RGBA", (fill_width, big[1]), (255, 255, 255, 255)),
                    (0, 0), Image.composite(gloss, Image.new("L", (fill_width, big[1]), 0),
                                            fill_mask))

    # Banda chiara in movimento, visibile solo durante il download.
    if band and mode == "downloading" and fill_width > 24 * SCALE and percent < 100:
        band_width = min(30 * SCALE, fill_width - 2 * SCALE)
        band = Image.new("L", (band_width, big[1]), 0)
        band_draw = ImageDraw.Draw(band)
        for x in range(band_width):
            sine = max(0.0, math.sin(math.pi * x / max(1, band_width - 1)))
            alpha = int(96 * (sine ** 1.4))
            band_draw.line([(x, 0), (x, big[1])], fill=alpha)
        span = max(1, fill_width - band_width)
        position = 0.5 + 0.5 * math.sin(phase * 0.9)
        offset = int(span * position)
        layer = Image.new("L", big, 0)
        layer.paste(band, (offset, 0))
        layer = Image.composite(layer, Image.new("L", big, 0), track_mask)
        image.paste(Image.new("RGBA", big, (255, 255, 255, 255)), (0, 0), layer)

    return finish()


def availability_bar(width, height, levels, background):
    """Barra di disponibilità delle parti.

    ``levels`` ha un valore per ogni colonna di pixel: il numero di peer che
    possiede le parti di quel tratto (0 = nessuno).
    """
    width = max(4, int(width))
    height = max(4, int(height))
    strip = Image.new("RGBA", (width, 1), (58, 58, 58, 255))
    for x, level in enumerate(levels[:width]):
        if level > 0:
            ratio = min(1.0, (level - 1) / 3.0)
            strip.putpixel((x, 0), _blend((150, 14, 8), (255, 92, 66), ratio) + (255,))
    big = (width * SCALE, height * SCALE)
    image = Image.new("RGBA", big, _hex_rgba(background))
    image.paste(strip.resize(big, Image.NEAREST), (0, 0),
                _rounded_mask(big, big[1] // 2))
    return image.convert("RGB").resize((width, height), Image.LANCZOS)
