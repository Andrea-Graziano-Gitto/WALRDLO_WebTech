from collections import defaultdict
import os
import xml.etree.ElementTree as ET
import cairo
from PIL import Image


def png_to_svg(png_path, svg_path=None, alpha_threshold=128):
    """
    Converte un PNG con colori piatti/pixel-art in un SVG vettoriale ottimizzato.
    Mantiene esattamente le dimensioni (width, height, viewBox) del PNG originale.
    """
    if svg_path is None:
        base, _ = os.path.splitext(png_path)
        svg_path = f"{base}.svg"

    img = Image.open(png_path).convert("RGBA")
    width, height = img.size
    pixels = img.load()

    # Raggruppa segmenti orizzontali contigui (run-length encoding) per colore HEX
    runs_by_color = defaultdict(list)

    for y in range(height):
        x = 0
        while x < width:
            r, g, b, a = pixels[x, y]
            if a < alpha_threshold:
                x += 1
                continue

            color_hex = f"#{r:02x}{g:02x}{b:02x}"
            start_x = x
            x += 1
            while x < width:
                nr, ng, nb, na = pixels[x, y]
                if na < alpha_threshold or (nr, ng, nb) != (r, g, b):
                    break
                x += 1

            runs_by_color[color_hex].append((start_x, y, x - start_x))

    # Costruisce l'SVG con un <path> per ogni colore (leggero e veloce)
    svg_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'shape-rendering="crispEdges">',
    ]

    for color_hex, runs in runs_by_color.items():
        d_parts = [f"M{rx} {ry}h{rw}v1h-{rw}Z" for rx, ry, rw in runs]
        d_attr = "".join(d_parts)
        svg_lines.append(f'  <path fill="{color_hex}" d="{d_attr}"/>')

    svg_lines.append("</svg>")

    with open(svg_path, "w", encoding="utf-8") as f:
        f.write("\n".join(svg_lines))

    return svg_path


def _hex_to_rgb01(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def _tint_rgb01(rgb01, tint_rgb255, white_threshold=0.86):
    """
    Replica la logica di tint_sprite in spazio vettoriale:
    mantiene luminanza/ombre e applica il colore tinta della palette.
    """
    if tint_rgb255 is None:
        return rgb01

    r, g, b = rgb01
    lum = 0.299 * r + 0.587 * g + 0.114 * b

    # Mantiene chiari i dettagli quasi bianchi (es. finestre/riflessi)
    if lum >= white_threshold:
        return rgb01

    tr, tg, tb = (c / 255.0 for c in tint_rgb255)
    shadow_factor = 0.65
    sr, sg, sb = tr * shadow_factor, tg * shadow_factor, tb * shadow_factor

    return (
        sr + (tr - sr) * lum,
        sg + (tg - sg) * lum,
        sb + (tb - sb) * lum,
    )


def _execute_svg_path_on_cairo(ctx, d_attr):
    """Interpreta i comandi M, h, v, Z generati da png_to_svg sul contesto Cairo."""
    tokens = []
    buf = ""
    for ch in d_attr:
        if ch in "MhvZ":
            if buf:
                tokens.append(float(buf))
                buf = ""
            tokens.append(ch)
        elif ch in " ,":
            if buf:
                tokens.append(float(buf))
                buf = ""
        else:
            buf += ch
    if buf:
        tokens.append(float(buf))

    i = 0
    while i < len(tokens):
        cmd = tokens[i]
        if cmd == "M":
            ctx.move_to(tokens[i + 1], tokens[i + 2])
            i += 3
        elif cmd == "h":
            ctx.rel_line_to(tokens[i + 1], 0)
            i += 2
        elif cmd == "v":
            ctx.rel_line_to(0, tokens[i + 1])
            i += 2
        elif cmd == "Z":
            ctx.close_path()
            i += 1
        else:
            i += 1


def draw_svg_on_cairo_ctx(
    ctx,
    svg_path,
    dst_x,
    dst_y,
    scale_x=1.0,
    scale_y=1.0,
    tint_rgb=None,
    seam_stroke=0.15,
):
    """
    Carica l'SVG creato da png_to_svg e lo disegna su un contesto Pycairo
    alle coordinate (dst_x, dst_y), con scala e tinta opzionali.
    """
    tree = ET.parse(svg_path)
    root = tree.getroot()

    ctx.save()
    ctx.translate(dst_x, dst_y)
    ctx.scale(scale_x, scale_y)

    for elem in root.iter():
        if not elem.tag.endswith("path"):
            continue
        fill = elem.attrib.get("fill")
        d_attr = elem.attrib.get("d")
        if not fill or not d_attr:
            continue

        rgb = _tint_rgb01(_hex_to_rgb01(fill), tint_rgb)
        ctx.set_source_rgb(*rgb)
        _execute_svg_path_on_cairo(ctx, d_attr)

        if seam_stroke > 0:
            ctx.fill_preserve()
            ctx.set_line_width(seam_stroke)
            ctx.stroke()
        else:
            ctx.fill()

    ctx.restore()


# ==========================================
# ESEMPIO D'USO
# ==========================================
if __name__ == "__main__":
    input_png = "houses/1x3.png"
    generated_svg = "SVGhouses/1x3.svg"

    # 1. Converte il PNG in SVG
    png_to_svg(input_png, generated_svg)
    print(f"Creato: {generated_svg}")

   

    # Disegno originale (scala 1x)
    draw_svg_on_cairo_ctx(
        ctx=ctx,
        svg_path=generated_svg,
        dst_x=50,
        dst_y=40,
        scale_x=1.0,
        scale_y=1.0,
    )


    surface.finish()
    print(f"Renderizzato con Pycairo in: {out_canvas}")