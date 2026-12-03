"""
service/rescale.py — coordinate rescaling for TEITOK facsimile XML.

Pure transform behind the ``POST /rescale`` API endpoint. Page by page (issue #38, C):
every ``bbox`` is scaled by the size of the ``<surface>`` of the page it is on, so the
pages of a document may differ in size; a coordinate within one unit of its page (rounding) is
snapped onto it, and a box farther off its page raises ``page_boxes.BoxOffPage`` (D13: 422 from
the endpoint); a ``<change type="rescaled">`` in ``<revisionDesc>`` records the transform. Regex primitives
(``api_util/bbox_scale.py``, ``api_util/page_boxes.py``), no XML parser: legacy exports that
close ``<name>`` with ``</n>`` are rescaled too (and repaired by default).

``transform_action()`` is the CreateAction of a call that runs no pipeline (``/rescale``,
``/project_record`` and ``fix_teitok_bboxes.py``, which has no web framework to import). A
coordinate snapped onto its page is box geometry, not text: it is counted (``clamped``, the
``<change>``), never a ``limits`` note, since a recorded limit is sampling or splitting only.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple, Union

from api_util.bbox_scale import detect_source_size, fix_name_close_tags, scale_bbox_coords
from api_util.page_boxes import (
    Surface,
    add_change,
    clamp_box,
    rewrite_page_boxes,
    set_surface_sizes,
    surfaces,
)

#: AMČR distribution names (atrium-project#84), as service/api.py names them.
TEITOK_DISTRIBUTION = "atr/teitok-xml"
RECORD_DISTRIBUTION = "atrium/document-json"
_REPO_ROOT = Path(__file__).resolve().parent.parent


def transform_action(
    script: str,
    config: Dict[str, Any],
    inputs: Iterable[Tuple[str, bytes, str]],
    teitok: Union[str, bytes],
    limits: Iterable[Dict[str, Any]] = (),
) -> Dict[str, Any]:
    """The CreateAction of a call that runs no pipeline, built as the pipeline's is (``service/api.py``
    ``_run_action``): the call's own paradata 3.0 record (written nowhere), what it read as
    ``object`` -- ``inputs``, each ``(distribution name, bytes, media type)`` -- and the TEITOK it
    wrote as ``result``, each by its AMČR distribution name and SHA-512, and its ``limits``. It
    lists no component: no model or converter ran."""
    import atrium_rocrate
    from atrium_paradata import ParadataLogger

    settings = {key: value for key, value in config.items() if value is not None}
    logger = ParadataLogger(
        "nlp-enrich", {"script": script, **settings}, paradata_dir=None, config_dir=str(_REPO_ROOT)
    )
    for name, data, media_type in inputs:
        logger.add_input(name, data, media_type=media_type)
    written = teitok if isinstance(teitok, bytes) else teitok.encode("utf-8")
    logger.add_output(TEITOK_DISTRIBUTION, written, media_type="application/xml")
    logger.finalize()
    record = dict(logger.record, components=[], limits=[dict(note) for note in limits])
    return atrium_rocrate.action_from_paradata(record)


class RescaleError(ValueError):
    """Raised when the request is unprocessable (bad target or no source size)."""


class RescaleTooLarge(RescaleError):
    """A page's target size is over ``max_dim`` (MAX_RESCALE_DIM); ``observed`` is its
    largest side in pixels."""

    def __init__(self, message: str, observed: int) -> None:
        super().__init__(message)
        self.observed = observed


def rescale_teitok(
    xml_text: str,
    target_w: Optional[int] = None,
    target_h: Optional[int] = None,
    fix_name_tags: bool = True,
    scale: Optional[float] = None,
    max_dim: Optional[int] = None,
) -> Dict[str, Any]:
    """Rescale a TEITOK document's coordinates to page images of another size.

    ``target_w`` × ``target_h``: every page image has that size (a single-page document,
    or one whose pages all share a size). ``scale``: every page image is ``scale`` times
    its ``<surface>`` -- the form for documents whose pages differ in size. With
    ``max_dim``, a page whose target width or height would be over it raises
    :class:`RescaleTooLarge` (MAX_RESCALE_DIM covers ``scale`` too, atrium-project#53).
    """
    if scale is not None:
        if target_w is not None or target_h is not None:
            raise RescaleError("Give either width and height, or scale -- not both.")
        if not scale > 0:
            raise RescaleError("Scale must be a positive number.")
    elif target_w is None or target_h is None:
        raise RescaleError("Give width and height, or scale.")
    elif target_w <= 0 or target_h <= 0:
        raise RescaleError("Target width and height must be positive integers.")

    sized = [s for s in surfaces(xml_text) if s.width and s.height]
    if sized:
        source_kind = "surface"
        default = sized[0]
        if scale is None and len({(s.width, s.height) for s in sized}) > 1:
            raise RescaleError(
                f"The document's {len(sized)} pages differ in size; width and height would "
                "distort some of them. Give scale instead."
            )
    else:
        src_w, src_h, source_kind = detect_source_size(xml_text)
        if src_w is None or src_h is None:
            raise RescaleError(
                "Cannot determine source size: TEITOK has no <surface> lrx/lry and no bbox "
                "coordinates."
            )
        default = Surface(id="", width=src_w, height=src_h)

    def target(surface: Surface):
        if scale is not None:
            return round(surface.width * scale), round(surface.height * scale)
        return target_w, target_h

    if max_dim is not None:
        biggest = max(max(target(s)) for s in (sized or [default]))
        if biggest > max_dim:
            raise RescaleTooLarge(
                f"The rescaled page images would be {biggest} px on a side; the limit is "
                f"{max_dim} px (MAX_RESCALE_DIM).",
                biggest,
            )

    boxes_rescaled = 0

    def transform(value: str, surface: Optional[Surface]):
        nonlocal boxes_rescaled
        page = surface if surface is not None and surface.width and surface.height else default
        tw, th = target(page)
        if len(value.split()) != 4:
            return value, 0
        boxes_rescaled += 1
        scaled = scale_bbox_coords(value, tw / page.width, th / page.height)
        return clamp_box(scaled, tw, th)

    out, clamped = rewrite_page_boxes(xml_text, transform)
    out = set_surface_sizes(out, target)

    name_tags_fixed = 0
    if fix_name_tags:
        out, name_tags_fixed = fix_name_close_tags(out)

    first_w, first_h = target(default)
    how = f"scale {scale:g}" if scale is not None else f"{target_w}x{target_h}"
    out = add_change(
        out,
        "rescaled",
        f"coordinates rescaled to page images of {how}"
        + (f"; {clamped} coordinate(s) snapped onto the page" if clamped else ""),
    )
    return {
        "teitok_xml": out,
        "source": {"width": default.width, "height": default.height},
        "source_kind": source_kind,
        "target": {"width": first_w, "height": first_h},
        "scale": {
            "sx": round(first_w / default.width, 6),
            "sy": round(first_h / default.height, 6),
        },
        "pages": [
            {
                "surface": s.id,
                "source": {"width": s.width, "height": s.height},
                "target": dict(zip(("width", "height"), target(s), strict=True)),
            }
            for s in sized
        ],
        "boxes_rescaled": boxes_rescaled,
        "clamped": clamped,
        "name_tags_fixed": name_tags_fixed,
    }
