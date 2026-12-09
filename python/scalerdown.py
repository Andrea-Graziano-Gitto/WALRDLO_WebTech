from pathlib import Path
from PIL import Image


def downscale_image(
    input_path: str | Path,
    scale: float,
    output_path: str | Path | None = None,
) -> Path:
    """Rimpicciolisce un'immagine applicando un fattore di scala compreso tra 0 (escluso) e 1."""
    if not (0 < scale < 1):
        raise ValueError("Il fattore di scala per rimpicciolire deve essere maggiore di 0 e minore di 1 (es. 0.5).")

    src = Path(input_path)
    if not src.exists():
        raise FileNotFoundError(f"File non trovato: {src}")

    if output_path is None:
        dst = src.with_name(f"{src.stem}_x{scale}{src.suffix}")
    else:
        dst = Path(output_path)

    dst.parent.mkdir(parents=True, exist_ok=True)

    with Image.open(src) as img:
        new_width = max(1, round(img.width * scale))
        new_height = max(1, round(img.height * scale))
        resized = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        resized.save(dst)

    return dst


if __name__ == "__main__":
    percorso_immagine = "C:\\Users\\ggd3v\\Desktop\\uni 2027\\web tech\\WALRDLO_WebTech\\assets\\Levels\\10.png"
    fattore_scala = 0.2  # 0.2 = 20% della larghezza e altezza originali

    salvata_in = downscale_image(percorso_immagine, fattore_scala)
    print(f"Immagine salvata in: {salvata_in}")