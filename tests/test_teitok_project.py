"""
tests/test_teitok_project.py — the opt-in record projection onto TEITOK (atrium-project#70
item 2, flexiconv#1): api_util/teitok_project.py, its pipeline stage and ``POST /project_record``.

What is pinned: the encoding (pb/@ana + classDecl, textClass keywords with @resp/@scheme/@corresp,
each page's lists with an @id its <pb> points to), that nothing below the header changes except the
<pb> attributes (so every reader of the text sees the same document), idempotence, the refusals (another document's TEITOK, an invalid input), the page
resolution order, and that the switch is off unless asked.
"""

import copy
import json
import shutil
import sys
from pathlib import Path

import pytest

pytest.importorskip("lxml")

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from api_util import teitok_project as tp  # noqa: E402
from api_util.teitok_layout import parse_teitok_layout  # noqa: E402
from api_util.teitok_read import read_teitok_rows, read_teitok_tokens  # noqa: E402
from api_util.validate_teitok_xml import validate_xml_text  # noqa: E402

SAMPLES = REPO / "data_samples" / "TEITOK"
FIXTURES = REPO / "tests" / "fixtures" / "teitok"
PROJECTED_FIXTURE = FIXTURES / "CTX_projected.teitok.xml"
WHEN = "2026-09-30"

#: The record shape the AMČR chain leaves behind: alto-postprocess pages, nlp-enrich's
#: teitok_surface, page-classification's categories, llm-enrich's enrichment items.
RECORD_1 = {
    "schema_version": "1.0",
    "doc_id": "CTX000000001",
    "source": {"filename": "CTX000000001.alto.xml"},
    "pages": [
        {
            "page": "1",
            "teitok_surface": "facs-1",
            "category": "TEXT_P",
            "category_confidence": 0.97,
        },
        {"page": "2", "teitok_surface": "facs-2", "category": "DRAW", "category_confidence": 0.81},
    ],
    "enrichment": {
        "items": [
            {
                "locator": "Hradiště u Horní Mezí",
                "page": "1",
                "teater_category": "kostel",
                "confidence_score": 0.92,
                "teater_category_ids": [
                    {"source": "amcr", "id": "HES-000021"},
                    {"source": "teater", "id": "1333"},
                ],
                "extracted_keywords_cs": ["gotický kostel"],
                "extracted_keywords_en": ["gothic church"],
            },
            {
                "locator": "keramika",
                "page": "2",
                "teater_category": "kostel",
                "confidence_score": 0.7,
                "extracted_keywords_cs": ["gotický kostel", "hradiště"],
                "extracted_keywords_en": ["hillfort"],
            },
            {
                "locator": "obsah",
                "page": "9",
                "teater_category": tp.META_TERM,
                "confidence_score": 0.99,
            },
        ]
    },
}


def _kw(keyword, score, rank, method="yake"):
    return {"keyword": keyword, "method": method, "score": score, "rank": rank}


#: keyword-extract's statistical kind on that record: the `keywords` block (atrium-project#73).
KEYWORDS = {
    "document": [_kw("Hradiště", 1.0, 1), _kw("keramika", 0.5, 2)],
    "pages": [
        {"page": "1", "keywords": [_kw("Hradiště", 1.0, 1)]},
        {"page": "2", "keywords": [_kw("středověk", 0.25, 2), _kw("keramika", 1.0, 1)]},
    ],
}
RECORD_KW = {**RECORD_1, "keywords": KEYWORDS}


def _sample(name="CTX000000001"):
    return (SAMPLES / f"{name}.teitok.xml").read_text(encoding="utf-8")


def _project(xml, record=RECORD_1, **kwargs):
    kwargs.setdefault("when", WHEN)
    return tp.project_record(xml, copy.deepcopy(record), **kwargs)


def _tree(xml):
    from lxml import etree

    return etree.fromstring(xml.encode("utf-8"))


def _body(xml):
    """Everything from <text> on, with the projection's <pb> attributes removed."""
    import re

    body = xml[xml.index("<text>") :]
    body = re.sub(r' ana="#pcat-[^"]*"', "", body)
    return re.sub(r' (?:teater|kwcs|kwen|kwstat)="#[^"]*"', "", body)


# ── the encoding ───────────────────────────────────────────────────────────────────────────


def test_projection_encodes_categories_keywords_and_provenance():
    out, report = _project(_sample(), RECORD_KW)
    root = _tree(out)
    pbs = {pb.get("id"): pb.get("ana") for pb in root.iter("pb")}
    assert pbs == {"pb-1": "#pcat-TEXT_P", "pb-2": "#pcat-DRAW"}

    cats = {c.get("id"): c.get("corresp") for c in root.iter("category")}
    assert cats == {
        "pcat-TEXT_P": "https://w3id.org/atrium/page-category/TEXT_P",
        "pcat-DRAW": "https://w3id.org/atrium/page-category/DRAW",
    }
    assert all(c.findtext("catDesc") for c in root.iter("category"))

    lists = {
        (k.get("resp"), k.get("scheme"), k.get("lang"), k.get("corresp")): k
        for k in root.iter("keywords")
    }
    teater = lists[("#app-kw-controlled", "#tax-amcr-teater", None, None)]
    (term,) = list(teater)
    assert term.text == "kostel"
    assert term.get("ref") == "https://api.aiscr.cz/id/HES-000021 https://teater.aiscr.cz/id/1333"
    assert term.get("cert") == "0.92"  # the highest confidence of the items naming it
    assert term.get("corresp") == "#pb-1 #pb-2"

    cs = lists[("#app-kw-controlled", None, "cs", None)]
    assert [(t.text, t.get("corresp")) for t in cs] == [
        ("gotický kostel", "#pb-1 #pb-2"),
        ("hradiště", "#pb-2"),
    ]
    assert all(t.get("cert") is None for t in cs)

    doc_list = lists[("#app-kw-statistical", "#kw-yake", None, None)]
    assert [(t.text, t.get("n"), t.get("score")) for t in doc_list] == [
        ("Hradiště", "1", "1"),
        ("keramika", "2", "0.5"),
    ]
    page_2 = lists[("#app-kw-statistical", "#kw-yake", None, "#pb-2")]
    assert [t.text for t in page_2] == ["keramika", "středověk"]  # by rank, not by list order

    apps = {a.get("id"): a.get("ident") for a in root.iter("application") if a.get("id")}
    assert apps == {
        "app-pc": "atrium-page-classification",
        "app-kw-controlled": "atrium-keyword-extract",
        "app-kw-statistical": "atrium-keyword-extract",
    }
    (change,) = [c for c in root.iter("change") if c.get("type") == "enriched"]
    assert change.get("when") == WHEN and change.get("who") == "atrium-nlp-enrich"
    assert report["page_categories"] == 2 and report["teater_categories"] == 1
    assert report["statistical_keywords"] == {"document": 2, "pages": 2}
    assert validate_xml_text(out, profile="contract") == []


def test_each_page_gets_its_lists_and_its_pb_points_to_them():
    """ufal/flexiconv#1: one list per type and page, with an @id its <pb> names, so a TEITOK
    project indexes the terms as multi-value attributes of the page."""
    out, _ = _project(_sample(), RECORD_KW)
    root = _tree(out)
    pointers = {
        pb.get("id"): {name: pb.get(name) for name in tp.PAGE_LIST_POINTERS if pb.get(name)}
        for pb in root.iter("pb")
    }
    assert pointers == {
        page: {name: f"#{name}-{page}" for name in ("teater", "kwcs", "kwen", "kwstat")}
        for page in ("pb-1", "pb-2")
    }
    lists = {k.get("id"): k for k in root.iter("keywords") if k.get("id")}
    assert sorted(lists) == sorted(ref[1:] for refs in pointers.values() for ref in refs.values())
    assert all(k.get("corresp") == "#" + k.get("id").split("-", 1)[1] for k in lists.values())

    def terms(list_id):
        return [t.text for t in lists[list_id]]

    assert terms("kwcs-pb-1") == ["gotický kostel"]
    assert terms("kwcs-pb-2") == ["gotický kostel", "hradiště"]
    assert terms("kwen-pb-2") == ["hillfort"]
    assert terms("kwstat-pb-2") == ["keramika", "středověk"]
    assert (lists["kwen-pb-1"].get("lang"), lists["kwen-pb-1"].get("resp")) == (
        "en",
        "#app-kw-controlled",
    )
    # a page's TEATER category is certain as that page's items say: 0.92 on page 1, 0.7 on 2
    (on_1,), (on_2,) = list(lists["teater-pb-1"]), list(lists["teater-pb-2"])
    assert (on_1.text, on_1.get("cert"), on_2.text, on_2.get("cert")) == (
        "kostel",
        "0.92",
        "kostel",
        "0.7",
    )
    assert on_2.get("ref") == on_1.get("ref") != ""
    # the list says the page; its terms do not repeat it
    assert all(t.get("corresp") is None for k in lists.values() for t in k)
    # the document's lists keep no id and no page
    assert all(k.get("id") is None for k in root.iter("keywords") if not k.get("corresp"))


def test_an_item_without_a_page_stays_in_the_document_lists():
    record = copy.deepcopy(RECORD_1)
    record["enrichment"]["items"].append(
        {"teater_category": "hrad", "confidence_score": 0.5, "extracted_keywords_cs": ["hrad"]}
    )
    root = _tree(_project(_sample(), record)[0])
    on_pages = {t.text for k in root.iter("keywords") if k.get("id") for t in k}
    in_document = {t.text for k in root.iter("keywords") if not k.get("id") for t in k}
    assert "hrad" in in_document and "hrad" not in on_pages


def test_the_meta_sentinel_is_not_a_category():
    out, report = _project(_sample())
    assert tp.META_TERM not in out
    assert report["unresolved_pages"] == []  # its page 9 is never even looked up


def test_the_writer_header_lines_are_kept_byte_for_byte():
    """Only whitespace next to the new elements changes: every line of the writer's own
    header is still in the output, unchanged."""
    original = _sample()
    out, _ = _project(original, RECORD_KW)
    header_lines = original[: original.index("<text>")].splitlines()
    out_lines = set(out.splitlines())
    changed = [ln for ln in header_lines if ln.strip() and ln not in out_lines]
    # the one-line <profileDesc> opens up to take a second child; nothing else moves
    assert changed == [
        '    <profileDesc><langUsage><language ident="cs"/></langUsage></profileDesc>'
    ]
    assert '<note n="orgfile">CTX000000001.alto.xml</note>' in out


# ── what the readers of the text see ────────────────────────────────────────────────────────


@pytest.mark.parametrize("name", ["CTX000000001", "CTX000000002"])
def test_the_body_is_unchanged_but_for_pb_attributes(name, tmp_path):
    original = _sample(name)
    base = RECORD_KW if name.endswith("1") else RECORD_1
    record = dict(copy.deepcopy(base), doc_id=name, source={"filename": f"{name}.alto.xml"})
    out, _ = _project(original, record)
    assert _body(out) == _body(original)

    before, after = tmp_path / f"a_{name}.teitok.xml", tmp_path / f"b_{name}.teitok.xml"
    before.write_text(original, encoding="utf-8")
    after.write_text(out, encoding="utf-8")
    assert read_teitok_rows(after) == read_teitok_rows(before)
    assert read_teitok_tokens(after) == read_teitok_tokens(before)
    assert parse_teitok_layout(str(after)) == parse_teitok_layout(str(before))


def test_a_pb_inside_a_sentence_takes_its_category():
    """CTX000000002: the writer puts <pb/> inside <s> where a sentence runs over a page."""
    record = {
        "doc_id": "CTX000000002",
        "pages": [
            {"page": str(p), "teitok_surface": f"facs-{p}", "category": "TEXT"}
            for p in (1, 2, 3, 4)
        ],
    }
    xml = _sample("CTX000000002")
    out, report = _project(xml, record)
    root = _tree(out)
    inside = [pb for s in root.iter("s") for pb in s.iter("pb")]
    assert inside, "the sample no longer has a <pb> inside <s>"
    assert all(pb.get("ana") == "#pcat-TEXT" for pb in root.iter("pb"))
    assert report["page_categories"] == 4
    assert validate_xml_text(out, profile="contract") == []


def test_a_text_only_document_resolves_pages_by_their_number():
    """CTX_no_alto: no <facsimile>, so no teitok_surface; the numeric key finds pb-1."""
    xml = (FIXTURES / "CTX_no_alto.teitok.xml").read_text(encoding="utf-8")
    out, report = _project(xml, {"doc_id": "CTX_no_alto", "page_categories": {"1": "TEXT_T"}})
    assert _tree(out).find(".//pb").get("ana") == "#pcat-TEXT_T"
    assert report["unresolved_pages"] == []


# ── page resolution ─────────────────────────────────────────────────────────────────────────


def _pages(xml):
    root = _tree(xml)
    return tp._PageIndex(root.find("text"))


def test_record_pages_resolve_surface_then_index_then_number_then_label():
    index = _pages(
        '<TEI><teiHeader/><text><body><pb n="I" id="pb-1" corresp="#facs-1"/>'
        '<pb n="II" id="pb-2"/><pb n="7" id="pb-3"/></body></text></TEI>'
    )
    assert index.record_page({"page": "9", "teitok_surface": "facs-1"}) == "pb-1"
    assert index.record_page({"page": "9", "page_index": 2}) == "pb-2"
    assert index.record_page({"page": "3"}) == "pb-3"  # numeric key = physical index
    assert index.record_page({"page": "II"}) == "pb-2"  # the <pb n> label, last
    assert index.record_page({"page": "IV"}) is None


def test_an_llm_page_label_goes_through_the_record_then_pb_n():
    index = _pages(
        '<TEI><teiHeader/><text><body><pb n="5" id="pb-1"/><pb n="6" id="pb-2"/></body></text></TEI>'
    )
    # "## Page 5" from xml_to_md is pb@n, not the physical index
    assert index.item_page("5", {}) == "pb-1"
    # a label the record knows resolves the way the record's page does
    assert index.item_page("2", {"2": {"page": "2", "page_index": 2}}) == "pb-2"


def test_unresolved_pages_are_reported_not_fatal():
    record = copy.deepcopy(RECORD_1)
    record["pages"].append({"page": "42", "category": "PHOTO"})
    record["enrichment"]["items"][1]["page"] = "XIV"
    out, report = _project(_sample(), record)
    assert {"from": "page category", "page": "42"} in report["unresolved_pages"]
    assert {"from": "enrichment", "page": "XIV"} in report["unresolved_pages"]
    assert "pcat-PHOTO" not in out
    assert validate_xml_text(out, profile="contract") == []


# ── contract: idempotence, refusals, nothing to do ──────────────────────────────────────────


def test_projection_is_idempotent():
    once, _ = _project(_sample(), RECORD_KW)
    twice, report = _project(once, RECORD_KW)
    assert twice == once
    assert report["changed"] is False


def test_a_new_projection_replaces_the_old_one():
    once, _ = _project(_sample(), RECORD_KW)
    record = copy.deepcopy(RECORD_1)
    record["pages"][1]["category"] = "PHOTO"
    del record["enrichment"]
    again, _ = _project(once, record)
    root = _tree(again)
    assert [pb.get("ana") for pb in root.iter("pb")] == ["#pcat-TEXT_P", "#pcat-PHOTO"]
    assert root.find(".//textClass") is None  # no enrichment, no statistical: nothing to list
    assert len([c for c in root.iter("change") if c.get("type") == "enriched"]) == 1
    assert "app-kw-controlled" not in again and "app-kw-statistical" not in again


def test_a_new_projection_removes_the_pointers_it_no_longer_writes():
    once, _ = _project(_sample(), RECORD_KW)
    record = copy.deepcopy(RECORD_1)
    del record["enrichment"]
    again, _ = _project(once, record)
    assert not any(pb.get(name) for pb in _tree(again).iter("pb") for name in tp.PAGE_LIST_POINTERS)
    assert "<textClass>" not in again
    assert validate_xml_text(again, profile="contract") == []


def test_a_projection_of_an_earlier_release_is_replaced_too():
    """Up to v1.0.0-beta the applications were `app-llm-enrich` and `app-kw`; they are still ours."""
    once, _ = _project(_sample(), RECORD_KW)
    legacy = once.replace("app-kw-controlled", "app-llm-enrich").replace(
        "app-kw-statistical", "app-kw"
    )
    again, _ = _project(legacy, RECORD_KW)
    assert again == once
    assert "app-llm-enrich" not in again and 'id="app-kw"' not in again


def test_the_application_names_the_program_granted_the_block():
    """Record schema 2.0 has no stamps (atrium-project#84): the application is the program the
    block is granted to (atrium_document.BLOCK_OWNERS), and no run is named; which run wrote a
    block is its paradata. A stale `assembled` in a record changes nothing."""
    record = copy.deepcopy(RECORD_KW)
    record["assembled"] = {"blocks": {"enrichment": {"program": "llm-enrich", "run_id": "x"}}}
    root = _tree(_project(_sample(), record)[0])
    apps = {
        a.get("id"): (a.get("ident"), a.findtext("desc"))
        for a in root.iter("application")
        if a.get("id")
    }
    assert apps["app-kw-controlled"] == ("atrium-keyword-extract", "enrichment block of the record")
    assert apps["app-kw-statistical"] == (
        "atrium-keyword-extract",
        "keywords block of the record, method=yake",
    )


def test_statistical_keywords_come_from_the_record_capped_and_by_rank():
    record = copy.deepcopy(RECORD_KW)
    record["keywords"] = {
        "document": [_kw(f"k{i}", 1 - i / 100, i) for i in range(25, 0, -1)],
        "pages": [{"page": "9", "keywords": [_kw("nowhere", 1.0, 1)]}],
    }
    out, report = _project(_sample(), record)
    (doc_list,) = [k for k in _tree(out).iter("keywords") if k.get("resp") == "#app-kw-statistical"]
    assert [t.text for t in doc_list] == [f"k{i}" for i in range(1, tp.KW_MAX + 1)]
    assert [t.get("n") for t in doc_list][-1] == str(tp.KW_MAX)
    assert {"from": "keywords", "page": "9"} in report["unresolved_pages"]
    assert report["statistical_keywords"] == {"document": tp.KW_MAX, "pages": 0}


def test_a_record_without_keywords_projects_no_statistical_list():
    out, report = _project(_sample(), RECORD_1)
    assert "app-kw-statistical" not in out and "#kw-" not in out and "kwstat" not in out
    assert report["statistical_keywords"] == {"document": 0, "pages": 0}


def test_projecting_nothing_returns_the_input_unchanged():
    xml = _sample()
    out, report = _project(xml, {"doc_id": "CTX000000001"})
    assert out == xml
    assert "nothing to project" in report["notes"]


def test_another_documents_teitok_is_refused():
    with pytest.raises(tp.ProjectionError, match="not this record's document"):
        _project(_sample(), dict(RECORD_1, doc_id="CTX999", source={"filename": "CTX999.alto.xml"}))


def test_a_seed_id_is_accepted_through_source_filename():
    """#68: an AMČR seed keeps its own doc_id; the TEITOK is named after the upload."""
    record = dict(copy.deepcopy(RECORD_1), doc_id="C-202400123A")
    out, _ = _project(_sample(), record)
    assert "#pcat-TEXT_P" in out


def test_an_invalid_input_is_refused():
    xml = (FIXTURES / "CTX_invalid.teitok.xml").read_text(encoding="utf-8")
    title = _tree(xml).findtext(".//title")
    with pytest.raises(tp.ProjectionError):
        _project(xml, {"doc_id": title, "page_categories": {"1": "TEXT"}})


def test_a_foreign_teitok_is_refused_unless_forced():
    xml = (FIXTURES / "legacy" / "CTX_format1.teitok.xml").read_text(encoding="utf-8")
    title = _tree(xml).findtext(".//title") if _tree(xml).find(".//title") is not None else ""
    with pytest.raises(tp.ProjectionError, match="teitok-2"):
        _project(xml, {"doc_id": title, "page_categories": {"1": "TEXT"}})


# ── survives the other TEITOK tools ─────────────────────────────────────────────────────────


def test_projection_survives_rescale_and_fix_teitok_bboxes(tmp_path):
    pytest.importorskip("fastapi")
    from service.rescale import rescale_teitok

    out, _ = _project(_sample(), RECORD_KW)
    rescaled = rescale_teitok(out, scale=0.5)["teitok_xml"]
    assert "#pcat-TEXT_P" in rescaled and "<textClass>" in rescaled
    assert validate_xml_text(rescaled, profile="contract") == []

    import fix_teitok_bboxes

    path = tmp_path / "CTX000000001.teitok.xml"
    path.write_text(out, encoding="utf-8")
    fix_teitok_bboxes.main(["-i", str(path), "--dx", "-10", "--sx", "0.5", "--sy", "0.5"])
    fixed = path.read_text(encoding="utf-8")
    assert "#pcat-TEXT_P" in fixed and "<textClass>" in fixed


def test_flexiconv_still_reads_a_projected_document(tmp_path):
    pytest.importorskip("flexiconv")
    from flexiconv.io.teitok_xml import load_teitok

    before, after = tmp_path / "a.teitok.xml", tmp_path / "b.teitok.xml"
    before.write_text(_sample(), encoding="utf-8")
    after.write_text(_project(_sample(), RECORD_KW)[0], encoding="utf-8")

    def forms(path):
        doc = load_teitok(str(path))
        return [n.features["form"] for n in doc.layers["tokens"].nodes.values()]

    assert forms(after) == forms(before)


# ── the committed fixture and the validator ─────────────────────────────────────────────────


def test_the_committed_projected_fixture_is_what_the_projector_writes():
    """Regenerate with: python -m tests.test_teitok_project"""
    out, _ = _project(_sample(), RECORD_KW)
    assert PROJECTED_FIXTURE.read_text(encoding="utf-8") == out
    assert validate_xml_text(out, profile="contract") == []


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('ana="#pcat-DRAW"', 'ana="#pcat-NOPE"', "does not resolve"),
        ('ana="#pcat-DRAW"', 'ana="#app-kw-statistical"', "expected a <category>"),
        ('cert="0.92"', 'cert="1.5"', "cert"),
        ('resp="#app-kw-statistical"', 'resp="#tax-amcr-teater"', "expected a <application>"),
        ('corresp="#pb-2"', 'corresp="#facs-2"', "expected a <pb>"),
        ('kwen="#kwen-pb-2"', 'kwen="#kwen-pb-9"', "does not resolve"),
        ('kwen="#kwen-pb-2"', 'kwen="#kwen-pb-1"', "not of this page"),
        ('kwcs="#kwcs-pb-1"', 'kwcs="#pcat-TEXT_P"', "expected a <keywords>"),
        ('kwstat="#kwstat-pb-1"', 'kwstat="#kwstat-pb-1 #kwen-pb-1"', "expected one"),
    ],
)
def test_the_validator_rejects_a_broken_projection(old, new, message):
    xml = PROJECTED_FIXTURE.read_text(encoding="utf-8")
    assert old in xml
    errors = validate_xml_text(xml.replace(old, new, 1), profile="contract")
    assert any(message in e for e in errors), errors


# ── the switch: CLI, pipeline stage, service ────────────────────────────────────────────────


def test_cli_projects_one_file(tmp_path):
    teitok = tmp_path / "CTX000000001.teitok.xml"
    shutil.copy(SAMPLES / teitok.name, teitok)
    record = tmp_path / "CTX000000001.document.json"
    record.write_text(json.dumps(RECORD_1), encoding="utf-8")
    assert tp.main(["--teitok", str(teitok), "--record", str(record), "--in-place"]) == 0
    assert "#pcat-DRAW" in teitok.read_text(encoding="utf-8")


def test_cli_directory_mode_fails_on_a_format1_file_with_exit_2(tmp_path, capsys):
    """D13 (atrium-project#84): the stage was asked for and cannot project a format-1 file left by
    an earlier run, so it fails with exit 2 and its paradata say `failed`. Until 2026-12 the file
    was skipped and the stage exited 0. The writer's own files are still projected."""
    teitok_dir, paradata = tmp_path / "TEITOK", tmp_path / "pd"
    teitok_dir.mkdir()
    shutil.copy(SAMPLES / "CTX000000001.teitok.xml", teitok_dir)
    shutil.copy(FIXTURES / "legacy" / "CTX_format1.teitok.xml", teitok_dir)
    records = tmp_path / "records"
    records.mkdir()
    (records / "CTX000000001.document.json").write_text(json.dumps(RECORD_1), encoding="utf-8")
    argv = ["--teitok-dir", str(teitok_dir), "--record-dir", str(records), "--in-place"]
    rc = tp.main(argv + ["--paradata-dir", str(paradata)])
    assert rc == 2
    assert "#pcat-DRAW" in (teitok_dir / "CTX000000001.teitok.xml").read_text(encoding="utf-8")
    assert "[FAIL] CTX_format1.teitok.xml: not teitok-2" in capsys.readouterr().err
    (written,) = paradata.glob("*.json")
    data = json.loads(written.read_text(encoding="utf-8"))
    assert data["action_status"] == "failed" and "CTX_format1.teitok.xml" in data["error"]
    assert data["skipped_files_detail"] == []


def test_cli_directory_mode_records_a_failed_projection_as_failed(tmp_path, monkeypatch):
    """A projection that fails exits 1, as before, and is no longer recorded as a skip."""
    teitok_dir, paradata = tmp_path / "TEITOK", tmp_path / "pd"
    teitok_dir.mkdir()
    shutil.copy(SAMPLES / "CTX000000001.teitok.xml", teitok_dir)

    def refuse(*a, **k):
        raise tp.ProjectionError("not this record's document")

    monkeypatch.setattr(tp, "project_file", refuse)
    argv = ["--teitok-dir", str(teitok_dir), "--in-place", "--paradata-dir", str(paradata)]
    assert tp.main(argv) == 1
    (written,) = paradata.glob("*.json")
    data = json.loads(written.read_text(encoding="utf-8"))
    assert data["action_status"] == "failed" and data["skipped_files_detail"] == []


def test_cli_directory_mode_accepts_a_seed_paired_by_name(tmp_path):
    """The pipeline pairs <doc_id>.teitok.xml with <doc_id>.document.json; an AMČR seed keeps
    its own doc_id and a source.filename unlike the upload, and that pairing is the identity."""
    shutil.copy(SAMPLES / "CTX000000001.teitok.xml", tmp_path)
    records = tmp_path / "records"
    records.mkdir()
    seed = dict(copy.deepcopy(RECORD_1), doc_id="C-202400123A", source={"filename": "scan-17.pdf"})
    (records / "CTX000000001.document.json").write_text(json.dumps(seed), encoding="utf-8")
    rc = tp.main(["--teitok-dir", str(tmp_path), "--record-dir", str(records), "--in-place"])
    assert rc == 0
    assert "#pcat-DRAW" in (tmp_path / "CTX000000001.teitok.xml").read_text(encoding="utf-8")
    # the same pair given explicitly, without the pairing, is refused
    with pytest.raises(tp.ProjectionError):
        _project(_sample(), seed)


@pytest.mark.parametrize("with_records", [True, False])
def test_cli_directory_mode_paradata_hold_settings_and_name_what_it_read(tmp_path, with_records):
    """atrium-project#84 decision 1(c): the run's config holds its settings, never a folder; the TEITOK
    read (hashed before it is rewritten in place) and written, and the record read, are entries."""
    import hashlib

    teitok_dir, records, paradata = tmp_path / "TEITOK", tmp_path / "records", tmp_path / "pd"
    teitok_dir.mkdir()
    records.mkdir()
    shutil.copy(SAMPLES / "CTX000000001.teitok.xml", teitok_dir)
    before = hashlib.sha512((teitok_dir / "CTX000000001.teitok.xml").read_bytes()).hexdigest()
    (records / "CTX000000001.document.json").write_text(json.dumps(RECORD_1), encoding="utf-8")
    argv = ["--teitok-dir", str(teitok_dir), "--in-place", "--paradata-dir", str(paradata)]
    assert tp.main(argv + (["--record-dir", str(records)] if with_records else [])) == 0
    (written,) = paradata.glob("*.json")
    data = json.loads(written.read_text(encoding="utf-8"))
    assert data["config"] == {"script": "teitok_project", "force": False}
    names = [e["name"] for e in data["inputs"]]
    assert names == (
        ["atrium/document-json", "atr/teitok-xml"] if with_records else ["atr/teitok-xml"]
    )
    assert data["inputs"][-1]["sha512"] == before
    assert [e["name"] for e in data["outputs"]] == ["atr/teitok-xml"]
    assert str(tmp_path) not in json.dumps(data)


class TestPipelineStage:
    def _args(self, **kwargs):
        import argparse

        ns = argparse.Namespace(
            stages=["manifest", "udp", "nt", "stats"],
            config=Path("dummy"),
            force=False,
            lang="cs",
        )
        for k, v in kwargs.items():
            setattr(ns, k, v)
        return ns

    _VALUES = {"OUTPUT_DIR": "./out", "TEITOK_OUTPUT_DIR": "./out/TEITOK"}

    def test_off_by_default(self):
        import run_pipeline as rp

        plan = rp._build_plan(self._args(), self._VALUES)
        assert "project" not in [s["name"] for s in plan["stage_plan"]]
        assert plan["teitok_enrichment"] is False

    @pytest.mark.parametrize("how", ["flag", "config"])
    def test_on_after_the_core_stages(self, how):
        import run_pipeline as rp

        args = self._args(teitok_enrichment=how == "flag")
        values = dict(self._VALUES, TEITOK_ENRICHMENT="true" if how == "config" else "false")
        names = [s["name"] for s in rp._build_plan(args, values)["stage_plan"]]
        assert names[-2:] == ["stats", "project"]

    def test_start_from_project_skips_everything_before_it(self):
        import run_pipeline as rp

        args = self._args(teitok_enrichment=True, start_from="project")
        plan = rp._build_plan(args, self._VALUES)
        assert {s["name"]: s["skip"] for s in plan["stage_plan"]}["project"] is False
        assert all(plan["skips"][s] for s in ("manifest", "udp", "nt", "stats"))

    def test_the_stage_command(self, tmp_path):
        import run_pipeline as rp

        args = self._args(teitok_enrichment=True)
        plan = rp._build_plan(args, self._VALUES)
        cmd = rp._project_command(plan, args, Path("pd"), tmp_path)
        assert cmd[1:3] == ["-m", "api_util.teitok_project"]
        joined = " ".join(cmd)
        assert "--teitok-dir ./out/TEITOK --in-place" in joined
        assert (
            "--exclude out/TEITOK/flexiconv" in joined
            or "--exclude ./out/TEITOK/flexiconv" in joined
        )
        assert f"--record-dir {tmp_path}" in joined
        assert "--kw-method" not in joined
        no_record = rp._project_command(plan, self._args(), Path("pd"), None)
        assert "--record-dir" not in no_record

    def test_the_config_knob_ships_off_and_the_environment_turns_it_on(self, monkeypatch):
        import run_pipeline as rp

        monkeypatch.delenv("TEITOK_ENRICHMENT", raising=False)
        values = rp._parse_config(REPO / "config_api.txt")
        assert values.get("TEITOK_ENRICHMENT") == "false"
        assert rp._build_plan(self._args(), values)["teitok_enrichment"] is False
        monkeypatch.setenv("TEITOK_ENRICHMENT", "true")
        values = rp._parse_config(REPO / "config_api.txt")
        assert rp._build_plan(self._args(), values)["teitok_enrichment"] is True


class TestService:
    @pytest.fixture
    def client(self):
        pytest.importorskip("fastapi")
        from fastapi.testclient import TestClient

        from service.api import app

        return TestClient(app)

    def test_project_record_returns_the_projected_teitok(self, client):
        resp = client.post(
            "/project_record",
            files={
                "file": ("CTX000000001.teitok.xml", _sample().encode("utf-8"), "application/xml"),
                "document_json": (
                    "r.json",
                    json.dumps(RECORD_1).encode("utf-8"),
                    "application/json",
                ),
            },
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["doc_id"] == "CTX000000001"
        assert body["schema_valid"] is True and body["schema_errors"] == []
        assert body["report"]["page_categories"] == 2
        assert 'ana="#pcat-DRAW"' in body["teitok_xml"]

    def test_project_record_answers_with_the_calls_create_action(self, client):
        """Every JSON success carries its CreateAction (atrium-project#67 R2): the TEITOK and the
        record sent as `object`, the projected TEITOK as `result`, by SHA-512. It had none."""
        import hashlib

        from atrium_rocrate import action_problems

        teitok, record = _sample().encode("utf-8"), json.dumps(RECORD_1).encode("utf-8")
        resp = client.post(
            "/project_record",
            files={
                "file": ("CTX000000001.teitok.xml", teitok, "application/xml"),
                "document_json": ("r.json", record, "application/json"),
            },
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        action = body["paradata"]
        assert action_problems(action) == []
        assert [(e["name"], e["sha512"]) for e in action["object"]] == [
            ("atr/teitok-xml", hashlib.sha512(teitok).hexdigest()),
            ("atrium/document-json", hashlib.sha512(record).hexdigest()),
        ]
        assert [(e["name"], e["sha512"]) for e in action["result"]] == [
            ("atr/teitok-xml", hashlib.sha512(body["teitok_xml"].encode("utf-8")).hexdigest())
        ]
        assert body["limits_applied"] == [] == action["paradataRecord"]["limits"]

    def test_project_record_as_xml(self, client):
        resp = client.post(
            "/project_record",
            data={"format": "xml"},
            files={
                "file": ("x.teitok.xml", _sample().encode("utf-8"), "application/xml"),
                "document_json": (
                    "r.json",
                    json.dumps(RECORD_1).encode("utf-8"),
                    "application/json",
                ),
            },
        )
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("application/xml")
        assert 'filename="CTX000000001.teitok.xml"' in resp.headers["content-disposition"]

    def test_project_record_refuses_another_documents_teitok(self, client):
        record = dict(RECORD_1, doc_id="CTX999", source={"filename": "CTX999.alto.xml"})
        resp = client.post(
            "/project_record",
            files={
                "file": ("x.teitok.xml", _sample().encode("utf-8"), "application/xml"),
                "document_json": ("r.json", json.dumps(record).encode("utf-8"), "application/json"),
            },
        )
        assert resp.status_code == 422
        assert "not this record's document" in resp.json()["detail"]

    def test_the_environment_cannot_switch_it_on_for_every_request(self, tmp_path, monkeypatch):
        pytest.importorskip("fastapi")
        import run_pipeline as rp
        from service.enrichment import _derive_config

        monkeypatch.setenv("TEITOK_ENRICHMENT", "true")
        values = rp._parse_config(_derive_config(tmp_path))
        assert values["TEITOK_ENRICHMENT"] == "false"

    def test_teitok_enrichment_defaults_to_false_and_reaches_the_pipeline(self, monkeypatch):
        pytest.importorskip("fastapi")
        from service import api
        from service.enrichment import PipelineManager

        assert api.EnrichTextRequest(lines=["x"]).teitok_enrichment is False
        seen = {}

        def fake_bounded(cmd, job_id, timeout):
            seen["cmd"] = cmd
            raise RuntimeError("stop here")

        monkeypatch.setattr(PipelineManager, "_run_bounded", staticmethod(fake_bounded))
        manager = PipelineManager()
        for flag in (False, True):
            with pytest.raises(RuntimeError, match="stop here"):
                manager.enrich(
                    [{"text": "x", "page_num": 1, "line_num": 1}],
                    "d",
                    "none",
                    teitok_enrichment=flag,
                )
            assert ("--teitok-enrichment" in seen["cmd"]) is flag


if __name__ == "__main__":  # regenerate the committed fixture
    xml, _ = _project(_sample(), RECORD_KW)
    PROJECTED_FIXTURE.write_text(xml, encoding="utf-8")
    print(f"-> {PROJECTED_FIXTURE}")
