#!/usr/bin/env python3
"""
Slide Deck Preparer for demo-video-creator (v1.3).
Converts uploaded presentation slides (.pptx, .md, .pdf, .png/.jpg/.webp)
into a normalized slides.json manifest for assets/slide_player.html.
Uses Python 3 stdlib only (no LibreOffice/PowerPoint required).
"""

from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path
from typing import Any, Dict, List
from xml.etree import ElementTree as ET


def _natural_num(name: str) -> int:
    m = re.search(r"(\d+)", name)
    return int(m.group(1)) if m else 0


def parse_pptx(pptx_path: Path, assets_dir: Path, default_duration_ms: int) -> List[Dict[str, Any]]:
    slides: List[Dict[str, Any]] = []
    media_out = assets_dir / "pptx_media"
    media_out.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(pptx_path, "r") as zf:
        slide_names = sorted(
            [n for n in zf.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)],
            key=_natural_num,
        )
        # Extract any embedded images so slide_player can reference them if desired
        for member in zf.namelist():
            if member.startswith("ppt/media/") and not member.endswith("/"):
                target = media_out / Path(member).name
                target.write_bytes(zf.read(member))

        for idx, sname in enumerate(slide_names, 1):
            xml_bytes = zf.read(sname)
            root = ET.fromstring(xml_bytes)
            paragraphs: List[str] = []
            for p_el in root.iter():
                if p_el.tag.endswith("}p"):
                    texts = [t.text for t in p_el.iter() if t.tag.endswith("}t") and t.text]
                    joined = "".join(texts).strip()
                    if joined:
                        paragraphs.append(joined)

            title = paragraphs[0] if paragraphs else f"Slide {idx}"
            bullets = paragraphs[1:8] if len(paragraphs) > 1 else []

            notes_name = f"ppt/notesSlides/notesSlide{idx}.xml"
            notes = ""
            if notes_name in zf.namelist():
                n_root = ET.fromstring(zf.read(notes_name))
                n_texts = [t.text.strip() for t in n_root.iter() if t.tag.endswith("}t") and t.text and t.text.strip()]
                notes = " ".join(n_texts)

            slides.append({
                "index": idx,
                "kind": "structured",
                "title": title,
                "bullets": bullets,
                "notes": notes,
                "durationMs": default_duration_ms,
            })
    return slides


def parse_markdown_slides(md_path: Path, default_duration_ms: int) -> List[Dict[str, Any]]:
    raw = md_path.read_text(encoding="utf-8", errors="ignore")
    # Strip optional YAML frontmatter
    raw = re.sub(r"^---\s*\n.*?\n---\s*\n", "", raw, flags=re.DOTALL)
    chunks = [c.strip() for c in re.split(r"\n---\s*\n", raw) if c.strip()]
    slides: List[Dict[str, Any]] = []
    for idx, chunk in enumerate(chunks, 1):
        lines = [ln.strip() for ln in chunk.splitlines() if ln.strip()]
        title = re.sub(r"^#+\s*", "", lines[0]) if lines else f"Slide {idx}"
        bullets = [re.sub(r"^[-*+]\s+", "", ln) for ln in lines[1:8]]
        slides.append({
            "index": idx,
            "kind": "structured",
            "title": title,
            "bullets": bullets,
            "notes": title,
            "durationMs": default_duration_ms,
        })
    return slides


def prepare_slides(input_paths: List[Path], output_path: Path, default_duration_ms: int = 4000) -> Dict[str, Any]:
    all_slides: List[Dict[str, Any]] = []
    assets_dir = output_path.parent / "slide_assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    for p in input_paths:
        if not p.exists():
            raise FileNotFoundError(f"Slide file not found: {p}")
        ext = p.suffix.lower()
        if ext == ".pptx":
            all_slides.extend(parse_pptx(p, assets_dir, default_duration_ms))
        elif ext in (".md", ".markdown"):
            all_slides.extend(parse_markdown_slides(p, default_duration_ms))
        elif ext == ".pdf":
            all_slides.append({
                "index": len(all_slides) + 1,
                "kind": "pdf",
                "title": p.stem,
                "fileUrl": p.resolve().as_uri(),
                "notes": f"Presentation PDF: {p.name}",
                "durationMs": default_duration_ms + 2000,
            })
        elif ext in (".png", ".jpg", ".jpeg", ".webp"):
            all_slides.append({
                "index": len(all_slides) + 1,
                "kind": "image",
                "title": p.stem,
                "imageUrl": p.resolve().as_uri(),
                "notes": p.stem,
                "durationMs": default_duration_ms,
            })
        else:
            raise ValueError(f"Unsupported slide format '{ext}'. Use .pptx, .pdf, .md, or image files.")

    # Re-index sequentially
    for i, s in enumerate(all_slides, 1):
        s["index"] = i

    manifest = {
        "sources": [str(p) for p in input_paths],
        "slideCount": len(all_slides),
        "slides": all_slides,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare uploaded product slides (.pptx, .pdf, .md, images) for demo recording.")
    parser.add_argument("--input", nargs="+", required=True, help="One or more slide files (.pptx, .pdf, .md, .png, .jpg)")
    parser.add_argument("--output", required=True, help="Output slides.json manifest path")
    parser.add_argument("--duration-ms", type=int, default=4000, help="Default display duration per slide in ms")
    args = parser.parse_args()

    manifest = prepare_slides([Path(x) for x in args.input], Path(args.output), default_duration_ms=args.duration_ms)
    print(f"Prepared {manifest['slideCount']} slide(s). Written to: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
