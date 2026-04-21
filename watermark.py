"""CLI to add tiled diagonal text watermarks to PDF files."""

from __future__ import annotations

import math
import tempfile
from pathlib import Path
from typing import List, Optional

import fitz  # PyMuPDF
import typer
from typing_extensions import Annotated

app = typer.Typer(
    name="pdf-watermark",
    help="Add tiled diagonal text watermarks to PDF files.",
    add_completion=False,
)

_COLORS = [
    (0.0, 0.0, 0.0),  # black
    (1.0, 0.0, 0.0),  # red
    (0.0, 0.0, 1.0),  # blue
]

_FONTSIZE  = 22
_OPACITY   = 0.28
_ANGLE     = 45
_WAVE_AMP  = _FONTSIZE * 0.45   # vertical oscillation amplitude (points)
_WAVE_FREQ = 0.018              # radians per point (horizontal)


_RENDER_SCALE = 2  # résolution du raster (2x = bon compromis qualité/poids)


def _draw_text_rows(page: fitz.Page, text: str) -> None:
    rect = page.rect
    font = fitz.Font("helv")
    unit_text = f"{text}   "
    unit_w = font.text_length(unit_text, fontsize=_FONTSIZE)
    step_y = _FONTSIZE * 5.3

    center = fitz.Point((rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2)
    rotation = fitz.Matrix(_ANGLE)

    margin = math.hypot(rect.width, rect.height) + unit_w + _WAVE_AMP + (_FONTSIZE * 2)
    line_span = (math.hypot(rect.width, rect.height) * 2) + (margin * 2)
    repeat_count = max(3, math.ceil(line_span / max(unit_w, 1.0)) + 2)
    repeated_text = unit_text * repeat_count

    ci = 0
    y_base = -margin
    while y_base < rect.height + margin:
        color = _COLORS[ci % len(_COLORS)]
        row_shift = 0.0 if (ci % 2 == 0) else -(unit_w * 0.5)
        wave_y = y_base + math.sin(y_base * _WAVE_FREQ) * (_WAVE_AMP * 0.6)
        origin = fitz.Point(-margin + row_shift, wave_y)
        page.insert_text(
            origin,
            repeated_text,
            fontname="helv",
            fontsize=_FONTSIZE,
            color=color,
            fill_opacity=_OPACITY,
            morph=(center, rotation),
        )
        ci += 1
        y_base += step_y


def _add_tiled_watermark(page: fitz.Page, text: str) -> None:
    """Rasterise le filigrane en image PNG transparente → non sélectionnable."""
    rect = page.rect

    # On dessine le texte sur une page temporaire vierge.
    # alpha=True → le fond reste transparent, les pixels du texte gardent leur opacité.
    tmp = fitz.open()
    tmp_page = tmp.new_page(width=rect.width, height=rect.height)
    _draw_text_rows(tmp_page, text)
    pix = tmp_page.get_pixmap(
        matrix=fitz.Matrix(_RENDER_SCALE, _RENDER_SCALE),
        alpha=True,
    )
    tmp.close()

    page.insert_image(rect, stream=pix.tobytes("png"), keep_proportion=False)


def _watermark_file(in_path: Path, out_path: Path, text: str) -> None:
    doc = fitz.open(str(in_path))
    for page in doc:
        _add_tiled_watermark(page, text)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    doc.close()


def _collect_pdfs(paths: List[str]) -> List[Path]:
    result: List[Path] = []
    for p in paths:
        path = Path(p)
        if not path.exists():
            typer.echo(f"[ERROR] not found: {p}", err=True)
            raise typer.Exit(1)
        if path.is_dir():
            result.extend(sorted(path.glob("*.pdf")))
        elif path.suffix.lower() == ".pdf":
            result.append(path)
        else:
            typer.echo(f"[ERROR] not a PDF: {p}", err=True)
            raise typer.Exit(1)
    return result


def _resolve_output(
    in_file: Path,
    dir_map: dict[Path, Path],
    suffix: str,
    output: Optional[str],
) -> Path:
    abs_in = in_file.resolve()
    for src_dir, out_dir in dir_map.items():
        if abs_in.is_relative_to(src_dir):
            return out_dir / abs_in.relative_to(src_dir)
    if output:
        return Path(output) / in_file.name
    return in_file.parent / f"{in_file.stem}_{suffix}{in_file.suffix}"


@app.command()
def apply(
    paths: Annotated[List[str], typer.Argument(help="PDF files or directories")],
    text: Annotated[str, typer.Option("--text", "-t", help="Watermark text")] = "CONFIDENTIAL",
    suffix: Annotated[str, typer.Option("--suffix", "-s", help="Suffix appended to output directories")] = "watermark",
    merge: Annotated[bool, typer.Option("--merge", "-f", help="Merge all PDFs into a single output file")] = False,
    output: Annotated[Optional[str], typer.Option("--output", "-o", help="Output file or directory")] = None,
) -> None:
    """Apply a tiled diagonal watermark to PDF files."""
    pdfs = _collect_pdfs(paths)
    if not pdfs:
        typer.echo("[ERROR] no PDF files found", err=True)
        raise typer.Exit(1)

    typer.echo(f'Watermark : "{text}"')
    typer.echo(f"Files     : {len(pdfs)}\n")

    if merge:
        _apply_and_merge(pdfs, text, output, suffix)
    else:
        _apply_each(pdfs, text, paths, suffix, output)


def _apply_each(
    pdfs: List[Path],
    text: str,
    args: List[str],
    suffix: str,
    output: Optional[str],
) -> None:
    dir_map: dict[Path, Path] = {}
    for arg in args:
        p = Path(arg)
        if p.is_dir():
            abs_dir = p.resolve()
            dir_map[abs_dir] = (
                Path(output) if output else Path(str(abs_dir) + "_" + suffix)
            )

    ok = ko = 0
    for in_file in pdfs:
        out_file = _resolve_output(in_file, dir_map, suffix, output)
        try:
            _watermark_file(in_file, out_file, text)
            typer.echo(f"  [OK] {in_file} → {out_file}")
            ok += 1
        except Exception as e:
            typer.echo(f"  [ERROR] {in_file}: {e}", err=True)
            ko += 1

    typer.echo(f"\nDone: {ok} succeeded, {ko} failed")
    if ko:
        raise typer.Exit(1)


def _apply_and_merge(
    pdfs: List[Path],
    text: str,
    output: Optional[str],
    suffix: str,
) -> None:
    out_file = Path(output) if output else Path(f"merged_{suffix}.pdf")

    with tempfile.TemporaryDirectory(prefix="pdf-watermark-") as tmp:
        tmp_path = Path(tmp)
        watermarked: List[Path] = []
        for i, in_file in enumerate(pdfs):
            tmp_out = tmp_path / f"{i:04d}_{in_file.name}"
            _watermark_file(in_file, tmp_out, text)
            typer.echo(f"  [OK] {in_file}")
            watermarked.append(tmp_out)

        out_file.parent.mkdir(parents=True, exist_ok=True)
        merged = fitz.open()
        for wf in watermarked:
            merged.insert_pdf(fitz.open(str(wf)))
        merged.save(str(out_file))
        merged.close()

    typer.echo(f"\nMerged: {out_file} ({len(pdfs)} PDFs)")


@app.command("import-images")
def import_images(
    images: Annotated[List[str], typer.Argument(help="Image files (JPG, PNG, …)")],
    output: Annotated[str, typer.Option("--output", "-o", help="Output PDF file")] = "output.pdf",
) -> None:
    """Convert images into a single PDF, one image per page."""
    doc = fitz.open()
    for img_path in images:
        img_doc = fitz.open(img_path)
        pdf_bytes = img_doc.convert_to_pdf()
        img_pdf = fitz.open("pdf", pdf_bytes)
        doc.insert_pdf(img_pdf)
        img_doc.close()
        img_pdf.close()
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    doc.save(output)
    doc.close()
    typer.echo(f"[OK] {len(images)} image(s) → {output}")


if __name__ == "__main__":
    app()
