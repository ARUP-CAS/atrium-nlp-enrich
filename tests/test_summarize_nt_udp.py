import json

from api_util import summarize_nt_udp
from api_util.summarize_nt_udp import get_ne_explanation
from atrium_paradata import ParadataLogger


class TestNameTagExplanationMapping:
    def test_native_onto_tags(self):
        """Test that native ONTO tags are correctly resolved to their descriptions."""
        assert get_ne_explanation("B-PERSON") == "People, including fictional"
        assert get_ne_explanation("I-ORG") == "Companies, agencies, institutions, etc."
        assert get_ne_explanation("B-GPE") == "Countries, cities, states"

    def test_legacy_cnec_mapped_to_onto(self):
        """Test that legacy CNEC tags are correctly bridged to ONTO descriptions."""
        # 'p' -> 'PERSON'
        assert get_ne_explanation("B-p") == "People, including fictional"
        # 'i' -> 'ORG'
        assert get_ne_explanation("I-i") == "Companies, agencies, institutions, etc."
        # 'g' -> 'GPE'
        assert get_ne_explanation("B-g") == "Countries, cities, states"

    def test_complex_tag_strings(self):
        """Test that compound tags separated by pipes correctly read the primary tag."""
        assert get_ne_explanation("B-PERSON|I-p") == "People, including fictional"
        assert get_ne_explanation("I-g|B-GPE") == "Countries, cities, states"

    def test_empty_and_o_tags(self):
        """Test that 'O', empty strings, and None return an empty string."""
        assert get_ne_explanation("O") == ""
        assert get_ne_explanation("_") == ""
        assert get_ne_explanation("") == ""
        assert get_ne_explanation(None) == ""

    def test_unknown_tags(self):
        """Test that completely unknown tags fall back gracefully."""
        explanation = get_ne_explanation("B-unknown_xyz")
        assert "Unknown Code" in explanation
        assert "unknown_xyz" in explanation


def _stage_state(tmp_path):
    para_dir = tmp_path / "paradata"
    para_dir.mkdir()
    stage = ParadataLogger("nlp-enrich", {}, paradata_dir=str(para_dir))
    state = para_dir / ".state_1_nlp-enrich.json"
    state.write_text(json.dumps(stage._to_state_dict()), encoding="utf-8")
    return state


def _one_document(tmp_path, monkeypatch, hook):
    """process_single_document over a merged CoNLL-U already there, with the record hook stubbed."""
    import api_util.document_hook as document_hook

    out = tmp_path / "out"
    out.mkdir()
    (out / "CTX.conllu").write_text("# sent_id = 1\n1\tPraha\tPraha\tPROPN\n\n", "utf-8")
    records = tmp_path / "records"
    records.mkdir()
    (records / "CTX.document.json").write_text('{"doc_id": "CTX"}', encoding="utf-8")
    monkeypatch.setattr(document_hook, "run_document_hook", hook)
    state = _stage_state(tmp_path)
    ok = summarize_nt_udp.process_single_document(
        conllu_file=str(tmp_path / "CTX.conllu"),
        ne_dir=str(tmp_path / "ne"),
        output_dir=str(out),
        save_csv=False,
        document_json_dir=str(records),
        para_state=str(state),
    )
    return ok, json.loads(state.read_text(encoding="utf-8"))


def test_the_record_read_and_written_go_into_the_stages_paradata(tmp_path, monkeypatch):
    """Paradata 3.0 (atrium-project#84): the record carries no run data; the stage's state file
    (--para-state) gets the record version read and the record written, each by SHA-512, the
    output with the blocks and fields the hook wrote. No local path is recorded."""
    import hashlib

    read = {}

    def hook(**kw):
        read["bytes"] = open(kw["baseline_json"], "rb").read()
        with open(kw["out_json"], "w", encoding="utf-8") as fh:
            fh.write('{"doc_id": "CTX", "entities": []}')
        return {"entities": ["surface", "page", "line"]}

    ok, state = _one_document(tmp_path, monkeypatch, hook)
    assert ok
    (record_in,) = state["inputs"]
    (record_out,) = state["outputs"]
    assert record_in["name"] == record_out["name"] == "atrium/document-json"
    assert record_in["sha512"] == hashlib.sha512(read["bytes"]).hexdigest()
    written = b'{"doc_id": "CTX", "entities": []}'
    assert record_out["sha512"] == hashlib.sha512(written).hexdigest()
    assert record_out["record_fields"] == {"entities": ["surface", "page", "line"]}
    assert str(tmp_path) not in json.dumps(state["inputs"] + state["outputs"])


def test_a_record_write_that_fails_fails_the_document(tmp_path, monkeypatch):
    """D13 (atrium-project#84): the hook raising is no warning any more; the document fails, so
    api_4_stats.sh halts the run and nothing reaches AMČR. Nothing is recorded as written."""

    def hook(**kw):
        raise RuntimeError("schema says no")

    ok, state = _one_document(tmp_path, monkeypatch, hook)
    assert ok is False
    assert state["outputs"] == []


# ── D13 (atrium-project#84): a step that fails fails the document ───────────────────────────

_CONLLU_3 = (
    "# sent_id = 1\n"
    "1\tJan\tJan\tPROPN\t_\t_\t2\tnsubj\t_\t_\n"
    "2\tžil\tžít\tVERB\t_\t_\t0\troot\t_\t_\n"
    "3\tv\tv\tADP\t_\t_\t4\tcase\t_\t_\n"
    "4-5\tvePraze\t_\t_\t_\t_\t_\t_\t_\t_\n"
    "4\tve\tv\tADP\t_\t_\t5\tcase\t_\t_\n"
    "5\tPraze\tPraha\tPROPN\t_\t_\t2\tobl\t_\t_\n"
    "5.1\tx\tx\tX\t_\t_\t_\t_\t_\t_\n\n"
)
_TAGS = ["B-PERSON", "O", "O", "B-GPE"]  # one per surface token: Jan, žil, v, vePraze


def _tsv(tags):
    return [{"token": f"t{i}", "tag": t} for i, t in enumerate(tags)]


def test_ner_tags_are_merged_by_surface_token(tmp_path):
    """NameTag tags surface tokens, a multi-word token once (LINDAT, 2026-12-16), so the tags are
    merged by token: the range's words share its tag, the later ones as a continuation, and the
    empty node gets none. Another count fails the document and nothing is written (D13)."""
    conllu = tmp_path / "d.conllu"
    conllu.write_text(_CONLLU_3, encoding="utf-8")
    out = tmp_path / "merged.conllu"
    for tags in (_TAGS[:-1], _TAGS + ["O"]):
        assert summarize_nt_udp.merge_and_write(conllu, _tsv(tags), out) is False
        assert not out.exists()
    assert summarize_nt_udp.merge_and_write(conllu, _tsv(_TAGS), out) is True
    merged = out.read_text(encoding="utf-8")
    assert "1\tJan\tJan\tPROPN\t_\t_\t2\tnsubj\t_\tNER=B-PERSON\n" in merged
    assert "4-5\tvePraze\t_\t_\t_\t_\t_\t_\t_\t_\n" in merged
    assert "4\tve\tv\tADP\t_\t_\t5\tcase\t_\tNER=B-GPE\n" in merged
    assert "5\tPraze\tPraha\tPROPN\t_\t_\t2\tobl\t_\tNER=I-GPE\n" in merged
    assert merged.rstrip().endswith("x\tX\t_\t_\t_\t_\t_\t_")


def test_czech_aby_by_no_longer_fails_the_document(tmp_path):
    """The chain run of 2026-12-16: every real report has a conditional ``aby`` (``aby`` + ``by``),
    and the merge counted words, so it failed (13 048 words, 13 043 tags)."""
    conllu = tmp_path / "d.conllu"
    conllu.write_text(
        "# sent_id = 1\n"
        "1\tPřišel\tpřijít\tVERB\t_\t_\t0\troot\t_\t_\n"
        "2-3\taby\t_\t_\t_\t_\t_\t_\t_\t_\n"
        "2\taby\taby\tSCONJ\t_\t_\t4\tmark\t_\t_\n"
        "3\tby\tbýt\tAUX\t_\t_\t4\taux\t_\t_\n"
        "4\tviděl\tvidět\tVERB\t_\t_\t1\tadvcl\t_\t_\n"
        "5\tBrno\tBrno\tPROPN\t_\t_\t4\tobj\t_\tSpaceAfter=No\n\n",
        encoding="utf-8",
    )
    out = tmp_path / "merged.conllu"
    assert summarize_nt_udp.merge_and_write(conllu, _tsv(["O", "O", "O", "B-GPE"]), out) is True
    merged = out.read_text(encoding="utf-8")
    assert "3\tby\tbýt\tAUX\t_\t_\t4\taux\t_\tNER=O\n" in merged
    assert "5\tBrno\tBrno\tPROPN\t_\t_\t4\tobj\t_\tSpaceAfter=No|NER=B-GPE\n" in merged


def test_a_document_whose_tag_count_differs_fails(tmp_path):
    ne = tmp_path / "ne"
    ne.mkdir()
    (ne / "d-1.tsv").write_text(
        "Word\tTag\tNE\n" + "".join(f"t\t{t}\t\n" for t in _TAGS[:-1]), encoding="utf-8"
    )
    conllu = tmp_path / "d.conllu"
    conllu.write_text(_CONLLU_3, encoding="utf-8")
    (tmp_path / "out").mkdir()
    ok = summarize_nt_udp.process_single_document(
        conllu_file=str(conllu), ne_dir=str(ne), output_dir=str(tmp_path / "out")
    )
    assert ok is False
    assert not (tmp_path / "out" / "d.conllu").exists()
    assert not (tmp_path / "out" / "d.csv").exists()


def test_a_merged_conllu_that_cannot_be_read_is_an_error(tmp_path, monkeypatch):
    """Until 2026-12 an error while the rows were collected was a warning and no rows: the CSV
    and the summary rows went missing while the document counted as done."""
    import pytest

    out = _merged_document(tmp_path)

    def read_error(_misc):
        raise OSError("Input/output error")

    monkeypatch.setattr(summarize_nt_udp, "parse_misc", read_error)
    with pytest.raises(OSError):
        summarize_nt_udp._collect_merged_rows(out / "d.conllu")
    ok = summarize_nt_udp.process_single_document(
        conllu_file=str(tmp_path / "d.conllu"), ne_dir=str(tmp_path / "ne"), output_dir=str(out)
    )
    assert ok is False


def _merged_document(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "d.conllu").write_text(
        "# sent_id = 1\n1\tPraha\tPraha\tPROPN\t_\t_\t0\troot\t_\tNER=B-GPE\n\n", encoding="utf-8"
    )
    return out


def test_a_summary_that_cannot_be_written_fails_the_document(tmp_path):
    out = _merged_document(tmp_path)
    blocked = tmp_path / "summary_ne_counts.csv"
    blocked.mkdir()  # a directory where the summary file goes
    ok = summarize_nt_udp.process_single_document(
        conllu_file=str(tmp_path / "d.conllu"),
        ne_dir=str(tmp_path / "ne"),
        output_dir=str(out),
        save_csv=False,
        summary_csv=str(blocked),
    )
    assert ok is False


def test_a_document_csv_that_cannot_be_written_fails_the_document(tmp_path, monkeypatch):
    """Until 2026-12 the error was printed and the document counted as done; a half-written CSV is
    not left behind for a resumed run to keep."""

    class FullDisk:
        def __init__(self, *a, **k):
            raise OSError("No space left on device")

    monkeypatch.setattr(summarize_nt_udp.csv, "DictWriter", FullDisk)
    out = _merged_document(tmp_path)
    ok = summarize_nt_udp.process_single_document(
        conllu_file=str(tmp_path / "d.conllu"), ne_dir=str(tmp_path / "ne"), output_dir=str(out)
    )
    assert ok is False
    assert not (out / "d.csv").exists()


def test_a_teitok_that_was_not_written_fails_the_document_before_the_record(tmp_path, monkeypatch):
    """write_teitok_merged() returning False was ignored: the document counted as done and the
    hook wrote its record."""
    import api_util.document_hook as document_hook

    hooked = []
    monkeypatch.setattr(document_hook, "run_document_hook", lambda **kw: hooked.append(kw))
    monkeypatch.setattr(summarize_nt_udp, "write_teitok_merged", lambda *a, **k: False)
    out = _merged_document(tmp_path)
    records = tmp_path / "records"
    records.mkdir()
    ok = summarize_nt_udp.process_single_document(
        conllu_file=str(tmp_path / "d.conllu"),
        ne_dir=str(tmp_path / "ne"),
        output_dir=str(out),
        save_teitok=True,
        teitok_out=str(tmp_path / "TEITOK"),
        document_json_dir=str(records),
    )
    assert ok is False
    assert hooked == [], "no record is written for a document whose TEITOK failed"


def test_directory_mode_exits_non_zero_when_a_document_fails(tmp_path, monkeypatch):
    """process_pipeline() ignored what process_single_document() returned, so the standalone
    directory mode exited 0 whatever failed."""
    import pytest

    (tmp_path / "udp").mkdir()
    (tmp_path / "udp" / "d.conllu").write_text("# sent_id = 1\n", encoding="utf-8")
    monkeypatch.setattr(summarize_nt_udp, "process_single_document", lambda **kw: False)
    with pytest.raises(SystemExit) as stop:
        summarize_nt_udp.process_pipeline(
            str(tmp_path / "udp"), str(tmp_path / "ne"), str(tmp_path / "out"), None, None
        )
    assert stop.value.code == 1
