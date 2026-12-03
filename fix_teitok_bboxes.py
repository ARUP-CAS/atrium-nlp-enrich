#!/usr/bin/env python3
"""fix_teitok_bboxes.py -- retroactively shift/scale the coordinates of existing TEITOK files.

Rewrites every ``bbox="x1 y1 x2 y2"`` and every ``<surface lrx/lry>`` extent in place,
using the same regex primitives as ``POST /rescale`` (``api_util/bbox_scale.py``), so
it never parses the document with an XML library and therefore also works on legacy
exports that close ``<name>`` with ``</n>`` (repaired on the way through).

Each coordinate becomes ``round((c + dx) * sx)`` -- ``--dx/--dy`` are added *before*
scaling, so ``--dx -297`` removes a 297-unit left margin. With ``--dpi`` the scale is
derived from the ALTO ``MeasurementUnit`` (``--unit``) instead of ``--sx/--sy``.

Page by page (issue #38, C; ``api_util/page_boxes.py``): every ``<surface>`` gets *its own*
extent scaled (they all used to get the first page's), and every box is clamped to the
page it is on. A coordinate within one unit of the page (the rounding of the scale) is snapped onto
it and counted; a shift that would push a box farther below 0 or past the page edge refuses the
file (D13): it is left as it was, with no CreateAction, and the run exits 5. It used to be clamped
to the edge, which moved the box. A ``<change type="rescaled">`` in ``<revisionDesc>`` records what
was done.

Next to each file it rewrites, ``<doc_id>.create-action.json`` is the run's provenance, the same
CreateAction ``POST /rescale`` answers with (``service/rescale.transform_action``): the file read
and written, each by SHA-512 (``atr/teitok-xml``), and the shift and scale as its settings. Coordinates
snapped onto their page are box geometry, not text: they are counted on stdout and in the ``<change>``.

Exit codes: 0 every file rewritten · 1 at least one file could not be read or written, or the path
is missing · 5 otherwise, at least one file has a box that would lie off its page (not rewritten).
"""

import argparse
import json
import sys
from pathlib import Path

from api_util.bbox_scale import dpi_scale, fix_name_close_tags, scale_bbox_coords
from api_util.page_boxes import (
    BoxOffPage,
    add_change,
    clamp_box,
    rewrite_page_boxes,
    set_surface_sizes,
)
from atrium_document import canonical_doc_id
from service.rescale import TEITOK_DISTRIBUTION, transform_action


def process_teitok_file(file_path, args, sx, sy):
    """Rewrite one file in place, and write its CreateAction next to it. Returns the number of
    bbox values rewritten."""
    read = Path(file_path).read_bytes()
    with open(file_path, "r", encoding="utf-8") as f:
        xml_text = f.read()

    xml_text, name_repairs = fix_name_close_tags(xml_text)

    boxes = 0

    def transform(bbox_str, surface):
        nonlocal boxes
        if len(bbox_str.split()) != 4:
            return bbox_str, 0
        boxes += 1
        # scale_bbox_coords subtracts dx; the CLI contract is "add --dx", hence the sign flip.
        scaled = scale_bbox_coords(bbox_str, sx, sy, dx=-args.dx, dy=-args.dy)
        if surface is not None and surface.width and surface.height:
            return clamp_box(scaled, round(surface.width * sx), round(surface.height * sy))
        return clamp_box(scaled, None, None)

    xml_text, clamped = rewrite_page_boxes(xml_text, transform)
    xml_text = set_surface_sizes(xml_text, lambda s: (round(s.width * sx), round(s.height * sy)))
    shift = f", shifted by {args.dx:g},{args.dy:g}" if args.dx or args.dy else ""
    xml_text = add_change(
        xml_text,
        "rescaled",
        f"coordinates scaled by {sx:g},{sy:g}{shift} (fix_teitok_bboxes.py)"
        + (f"; {clamped} coordinate(s) snapped onto the page" if clamped else ""),
    )

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(xml_text)

    action = transform_action(
        "fix_teitok_bboxes",
        {"dx": args.dx, "dy": args.dy, "sx": sx, "sy": sy},
        [(TEITOK_DISTRIBUTION, read, "application/xml")],
        Path(file_path).read_bytes(),
    )
    paradata = Path(file_path).with_name(f"{canonical_doc_id(file_path)}.create-action.json")
    paradata.write_text(json.dumps(action, ensure_ascii=False, indent=2), encoding="utf-8")

    repaired = f", {name_repairs} </n> close tag(s) repaired" if name_repairs else ""
    clamp_note = f", {clamped} coordinate(s) snapped onto the page" if clamped else ""
    print(f"[OK] {file_path}: {boxes} bbox value(s) rewritten{repaired}{clamp_note}")
    return boxes


def build_parser():
    parser = argparse.ArgumentParser(
        description="Retroactively adjust bounding box displacements in generated TEITOK XML files."
    )
    parser.add_argument(
        "-i", "--input", required=True, help="Path to TEITOK XML file or directory of files."
    )
    parser.add_argument(
        "--dx",
        type=float,
        default=0.0,
        help="Horizontal shift added before scaling (e.g. -297 to remove a left margin).",
    )
    parser.add_argument(
        "--dy",
        type=float,
        default=0.0,
        help="Vertical shift added before scaling (e.g. -80 to remove a top margin).",
    )
    parser.add_argument(
        "--sx",
        type=float,
        default=1.0,
        help="Horizontal scale factor (ignored when --dpi is given).",
    )
    parser.add_argument(
        "--sy",
        type=float,
        default=1.0,
        help="Vertical scale factor (ignored when --dpi is given).",
    )
    parser.add_argument(
        "--dpi",
        type=float,
        default=None,
        help="Target DPI; derives the scale from --unit instead of --sx/--sy.",
    )
    parser.add_argument(
        "--alto-dpi",
        type=float,
        default=None,
        help="Source DPI of ALTO pixel coordinates (used if unit is pixel).",
    )
    parser.add_argument(
        "--unit", type=str, default="pixel", help="ALTO MeasurementUnit (pixel, mm10, inch1200)."
    )
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)

    sx, sy = dpi_scale(args.unit, args.dpi, args.alto_dpi) if args.dpi else (args.sx, args.sy)

    input_path = Path(args.input)
    if input_path.is_file():
        files = [input_path]
    elif input_path.is_dir():
        files = sorted(input_path.glob("*.xml"))
    else:
        print(f"Error: Specified path target {args.input} does not exist.", file=sys.stderr)
        return 1

    failed = off_page = 0
    for xml_file in files:
        try:
            process_teitok_file(xml_file, args, sx, sy)
        except BoxOffPage as exc:
            # Decided before anything is written: the file stays as it was, with no CreateAction.
            off_page += 1
            print(f"[FAIL] {xml_file}: {exc}; the file is not rewritten", file=sys.stderr)
        except (OSError, UnicodeDecodeError) as exc:
            failed += 1
            print(f"[FAIL] {xml_file}: {exc}", file=sys.stderr)

    if failed or off_page:
        print(
            f"{failed + off_page} of {len(files)} file(s) could not be rewritten.", file=sys.stderr
        )
        return 1 if failed else 5
    return 0


if __name__ == "__main__":
    sys.exit(main())
