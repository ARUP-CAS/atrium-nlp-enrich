"""
tests/test_api_service.py
=========================
Hermetic tests for the nlp-enrich API service (issue #8).
"""

import pytest

fastapi = pytest.importorskip("fastapi")
pytest.importorskip("fastapi.testclient")

import json  # noqa: E402
from pathlib import Path  # noqa: E402
from unittest.mock import MagicMock, patch  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

import service.enrichment as enr  # noqa: E402
from service.api import _build_envelope, app  # noqa: E402
from service.enrichment import (  # noqa: E402
    PipelineManager,
    normalize_upload,
)


@pytest.fixture
def test_client():
    """Explicitly named fixture to avoid clashing with pytest's built-in 'client'."""
    return TestClient(app)


def test_info_version_matches_para_config(test_client):
    """The API version must come from para_config.txt [tool], never hardcoded."""
    import configparser

    config = configparser.ConfigParser()
    config.read(Path(__file__).resolve().parent.parent / "para_config.txt", encoding="utf-8")
    expected = config.get("tool", "version").lstrip("v")

    response = test_client.get("/info")
    assert response.status_code == 200
    assert response.json()["version"] == expected
    assert app.version == expected


@pytest.fixture
def mock_subprocess_run():
    with patch("service.enrichment.subprocess.run") as mock_run:
        yield mock_run


def create_dummy_csv() -> bytes:
    return b"text,page_num,line_num\nTest line,1,1"


# ── exit-code → HTTP mapping ──────────────────────────────────────────────────


def test_api_exit_code_0_success(mock_subprocess_run, test_client):
    mock_result = MagicMock()
    mock_result.returncode = 0
    mock_result.stdout = ""
    mock_result.stderr = ""
    mock_subprocess_run.return_value = mock_result

    with (
        patch("pathlib.Path.exists", return_value=True),
        patch("pathlib.Path.glob", return_value=[Path("test.teitok.xml")]),
        patch("service.enrichment.PipelineManager.collect_teitok", return_value="<xml></xml>"),
        patch("service.enrichment.PipelineManager.collect_ne_summary", return_value=[]),
        patch("service.enrichment.PipelineManager.collect_merged_paradata", return_value={}),
    ):
        response = test_client.post(
            "/enrich",
            files={"file": ("test.csv", create_dummy_csv(), "text/csv")},
            data={"format": "json"},
        )

    assert response.status_code == 200


def test_api_exit_code_1_or_2_bad_gateway(mock_subprocess_run, test_client):
    """Exit codes 1 and 2 (pipeline errors) should map to HTTP 502."""
    for rc in [1, 2]:
        mock_result = MagicMock()
        mock_result.returncode = rc
        mock_result.stdout = "Error output"
        mock_result.stderr = ""
        mock_subprocess_run.return_value = mock_result

        response = test_client.post(
            "/enrich",
            files={"file": ("test.csv", create_dummy_csv(), "text/csv")},
            data={},
        )
        assert response.status_code == 502
        assert "exit" in response.json()["detail"].lower()


# ── F-S2: workspace cleanup ───────────────────────────────────────────────────


@patch("service.enrichment.shutil.rmtree")
def test_workspace_cleanup_on_failure(mock_rmtree, mock_subprocess_run, test_client):
    """F-S2: workspace must be deleted when the pipeline returns a non-zero exit code.

    The bug this pins: enrich() raised PipelineError before building an
    EnrichmentResult, so cleanup() was never called and the workspace leaked.
    The fix wraps the whole post-mkdir body in try/except and deletes on any
    exception (unless _KEEP_WORKSPACES is set).
    """
    mock_result = MagicMock()
    mock_result.returncode = 2
    mock_result.stdout = ""
    mock_result.stderr = ""
    mock_subprocess_run.return_value = mock_result

    test_client.post(
        "/enrich",
        files={"file": ("test.csv", create_dummy_csv(), "text/csv")},
        data={},
    )

    mock_rmtree.assert_called()


@patch("service.enrichment.shutil.rmtree")
def test_workspace_cleanup_on_success(mock_rmtree, mock_subprocess_run, test_client):
    """F-S2: workspace must also be deleted on a successful run via cleanup()."""
    mock_result = MagicMock()
    mock_result.returncode = 0
    mock_result.stdout = ""
    mock_result.stderr = ""
    mock_subprocess_run.return_value = mock_result

    with (
        patch("pathlib.Path.exists", return_value=True),
        patch("pathlib.Path.glob", return_value=[Path("test.teitok.xml")]),
        patch("service.enrichment.PipelineManager.collect_teitok", return_value="<xml/>"),
        patch("service.enrichment.PipelineManager.collect_ne_summary", return_value=[]),
        patch("service.enrichment.PipelineManager.collect_merged_paradata", return_value={}),
    ):
        test_client.post(
            "/enrich",
            files={"file": ("test.csv", create_dummy_csv(), "text/csv")},
            data={"format": "json"},
        )

    mock_rmtree.assert_called()


# ── concurrency guard ─────────────────────────────────────────────────────────


def test_concurrency_limit_returns_429(test_client):
    """Posting to /enrich while the semaphore is locked must return HTTP 429.

    Pins api.py:133-134: the semaphore.locked() early-exit path.
    """
    import service.api as api_module

    with patch.object(api_module._semaphore, "locked", return_value=True):
        response = test_client.post(
            "/enrich",
            files={"file": ("test.csv", create_dummy_csv(), "text/csv")},
            data={},
        )

    assert response.status_code == 429


# ── input normalization ───────────────────────────────────────────────────────
class TestNormalization:
    def test_csv_requires_text_column(self):
        with pytest.raises(ValueError):
            normalize_upload("x.csv", b"file,page_num\nA,1\n")

    def test_csv_rows_parsed(self):
        data = b"text,page_num,line_num\nHello,1,2\nWorld,2,1\n"
        rows = normalize_upload("x.csv", data)
        assert [r["text"] for r in rows] == ["Hello", "World"]

    def test_txt_one_row_per_line(self):
        rows = normalize_upload("x.txt", b"alpha\n\nbeta\n")
        assert [r["text"] for r in rows] == ["alpha", "beta"]
        assert rows[0]["line_num"] == 1 and rows[1]["line_num"] == 3

    def test_unsupported_zip_extension(self):
        with pytest.raises(ValueError, match="Unsupported file type"):
            normalize_upload("x.zip", b"PK\x03\x04")


def test_enrich_text_inline(client, monkeypatch):
    api, _ = client
    _make_stub(monkeypatch, returncode=0, doc_id="inlinedoc")
    c = TestClient(api.app)
    r = c.post(
        "/enrich_text",
        json={"doc_id": "inlinedoc", "lines": ["Praha", "Brno"]},
    )
    assert r.status_code == 200
    assert r.json()["doc_id"] == "inlinedoc"


def test_invalid_lang_422(client):
    api, _ = client
    c = TestClient(api.app)
    r = c.post("/enrich", files={"file": ("x.csv", b"text\nA\n", "text/csv")}, data={"lang": "xx"})
    assert r.status_code == 422


def test_keyword_parameters_are_gone(client):
    """Keywords moved to atrium-keyword-extract: the old form fields are not in the spec."""
    api, _ = client
    spec = api.app.openapi()
    text = str(spec["paths"]["/enrich"])
    assert "kw_method" not in text and "num_keywords" not in text


def test_empty_input_422(client):
    api, _ = client
    c = TestClient(api.app)
    r = c.post("/enrich", files={"file": ("x.csv", b"text\n", "text/csv")}, data={})
    assert r.status_code == 422


def test_job_cleanup_evicts_job_from_memory():
    from service.api import app
    from service.jobs import Job, _jobs

    job_id = "test-delete-job"
    _jobs[job_id] = Job(job_id=job_id, status="done")

    c = TestClient(app)
    r = c.delete(f"/jobs/{job_id}")

    assert r.status_code == 200
    assert job_id not in _jobs


def _make_stub(monkeypatch, returncode=0, doc_id="document"):
    class StubResult:
        def __init__(self):
            self.job_id = "stub-123"
            self.doc_id = doc_id
            self.workspace = Path("/tmp")
            self.output_dir = Path("/tmp")
            self.returncode = returncode
            self.pages = 1
            self.stages = []
            self.stdout_tail = "..."
            # Mirrors EnrichmentResult: unset means the caller did not opt into the
            # document-JSON accretion flow, so the envelope omits the key (#10 J3).
            self.document_json_out = None
            self.layout_source = "rows"  # no layout uploaded (issue #38, F)

    def _stub_enrich(*a, **k):
        if returncode != 0:
            raise enr.PipelineError("stub failed", 502, returncode)
        return StubResult()

    monkeypatch.setattr(PipelineManager, "enrich", _stub_enrich)
    monkeypatch.setattr(PipelineManager, "collect_teitok", lambda *a: "<teitok/>")
    monkeypatch.setattr(PipelineManager, "collect_ne_summary", lambda *a: [])
    monkeypatch.setattr(PipelineManager, "collect_merged_paradata", lambda *a: {})
    monkeypatch.setattr(PipelineManager, "zip_workspace_output", lambda *a: Path("test.zip"))
    monkeypatch.setattr(PipelineManager, "cleanup", lambda *a: None)


@pytest.fixture
def client():
    from service import api

    return api, None


# ── document_json accretion part (atrium-project#10, J3) ──────────────────────
#
# The reason J3 shipped is that run_pipeline.py supported --document-json/-out all along
# and the service's subprocess call simply never appended them — invisible because nothing
# asserted on the argv the service builds, and because no test ever sent a baseline. Both
# gaps are closed below: one test on the argv, one end-to-end through the endpoint with a
# real baseline whose upstream blocks must come back untouched.


_UPSTREAM_BASELINE = {
    "schema_version": "1.0",
    "record_type": "atrium-document",
    "doc_id": "CTX000000001",
    "page_categories": {"1": "Drawing"},
    "pages": [{"page": "1", "page_index": 1, "quality_score": 0.87}],
    "lines": [{"page": "1", "line": 1, "text": "Praha", "categ": "Text"}],
}


def _fake_pipeline_run(tmp_root):
    """A stand-in for ``run_pipeline.py`` that honours the document-JSON contract.

    Does what the real stats stage does and nothing else: reads the baseline it was
    pointed at, merges nlp-enrich's own two blocks into it, writes the record to
    ``--document-json-out``, and emits the TEITOK file the manager requires as proof of a
    non-empty run. No network, no models — the point of the test is the wiring, not the
    NLP.
    """

    def _run(cmd, **_kwargs):
        from types import SimpleNamespace

        import run_pipeline
        from atrium_paradata import ParadataLogger

        workspace = Path(cmd[cmd.index("--config") + 1]).parent
        teitok_dir = workspace / "out" / "TEITOK"
        teitok_dir.mkdir(parents=True, exist_ok=True)
        (teitok_dir / "CTX000000001.teitok.xml").write_text("<TEI/>", encoding="utf-8")
        # the run's paradata, merged as run_pipeline.py merges them (no answer without, D13)
        paradata = workspace / "out" / "paradata"
        ParadataLogger(
            "nlp-enrich", {"script": "api_4_stats"}, paradata_dir=str(paradata)
        ).finalize()
        run_pipeline._finalize_merge([], paradata, SimpleNamespace(merged_out=None), set())

        if "--document-json-out" in cmd:
            baseline_path = Path(cmd[cmd.index("--document-json") + 1])
            record = json.loads(baseline_path.read_text(encoding="utf-8"))
            record["entities"] = [
                {
                    "page": "1",
                    "line": 1,
                    "char_span": [0, 5],
                    "surface": "Praha",
                    "type_onto": "LOC",
                }
            ]
            # No teitok_surface: /enrich runs without ALTO, so its TEITOK has no
            # <facsimile> to point into (document_hook only links existing surfaces).
            out = Path(cmd[cmd.index("--document-json-out") + 1])
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(record), encoding="utf-8")

        return SimpleNamespace(returncode=0, stdout="", stderr="")

    del tmp_root
    return _run


def test_enrich_threads_document_json_flags_into_run_pipeline(tmp_path, monkeypatch):
    """The argv assertion. Nothing else in the suite looks at the command the service
    builds, which is exactly why a missing pair of flags survived: the pipeline it shells
    out to accepted them, the service just never sent them."""
    monkeypatch.setattr(enr, "_API_JOBS_ROOT", tmp_path)
    monkeypatch.setattr(enr, "_KEEP_WORKSPACES", True)  # keep the record readable below
    captured = {}

    inner = _fake_pipeline_run(tmp_path)

    def _run(cmd, **kwargs):
        captured["cmd"] = list(cmd)
        return inner(cmd, **kwargs)

    monkeypatch.setattr(enr.subprocess, "run", _run)

    result = PipelineManager().enrich(
        [{"text": "Praha", "page_num": 1, "line_num": 1}],
        "CTX000000001.csv",
        document_json=json.dumps(_UPSTREAM_BASELINE).encode("utf-8"),
    )

    assert "--document-json" in captured["cmd"]
    assert "--document-json-out" in captured["cmd"]
    assert result.document_json_out is not None and result.document_json_out.exists()
    # The record lands under out/, so `format=zip` ships it with the other outputs.
    assert result.document_json_out.parent == result.output_dir


def test_enrich_without_document_json_sends_no_flags(tmp_path, monkeypatch):
    """Opt-in, matching translator and the other services: with no baseline there is nothing to
    accrete onto, and a bare own-part record nobody asked for would be a second,
    undocumented output. The envelope must not grow a key either."""
    monkeypatch.setattr(enr, "_API_JOBS_ROOT", tmp_path)
    captured = {}
    inner = _fake_pipeline_run(tmp_path)

    def _run(cmd, **kwargs):
        captured["cmd"] = list(cmd)
        return inner(cmd, **kwargs)

    monkeypatch.setattr(enr.subprocess, "run", _run)

    result = PipelineManager().enrich(
        [{"text": "Praha", "page_num": 1, "line_num": 1}], "CTX000000001.csv"
    )

    assert "--document-json" not in captured["cmd"]
    assert "--document-json-out" not in captured["cmd"]
    assert result.document_json_out is None
    assert "document_json" not in _build_envelope(result, "none")


def test_enrich_endpoint_returns_accreted_record_with_upstream_blocks_intact(
    tmp_path, monkeypatch, test_client
):
    """The end-to-end gate: POST a real baseline alongside the CSV and assert the record
    comes back with (a) nlp-enrich's own contribution merged in, (b) every upstream block
    byte-identical, and (c) the same ``doc_id`` it went in with — a re-keyed record is how
    D1/D2 silently orphaned whole documents elsewhere in the ecosystem."""
    monkeypatch.setattr(enr, "_API_JOBS_ROOT", tmp_path)
    monkeypatch.setattr(enr.subprocess, "run", _fake_pipeline_run(tmp_path))

    response = test_client.post(
        "/enrich",
        files={
            "file": ("CTX000000001.csv", create_dummy_csv(), "text/csv"),
            "document_json": (
                "CTX000000001.document.json",
                json.dumps(_UPSTREAM_BASELINE).encode("utf-8"),
                "application/json",
            ),
        },
        data={"format": "json"},
    )

    assert response.status_code == 200
    record = response.json()["document_json"]
    assert record is not None, "the service accepted a baseline and returned no record"
    assert record["doc_id"] == _UPSTREAM_BASELINE["doc_id"]
    assert record["page_categories"] == _UPSTREAM_BASELINE["page_categories"]
    assert record["lines"] == _UPSTREAM_BASELINE["lines"]
    assert record["pages"][0]["quality_score"] == 0.87  # alto-postprocess's field
    assert "teitok_surface" not in record["pages"][0]
    assert record["entities"][0]["surface"] == "Praha"


def test_enrich_endpoint_omits_document_json_when_not_requested(tmp_path, monkeypatch, test_client):
    """Absent, not null: every existing client's envelope is unchanged by J3."""
    monkeypatch.setattr(enr, "_API_JOBS_ROOT", tmp_path)
    monkeypatch.setattr(enr.subprocess, "run", _fake_pipeline_run(tmp_path))

    response = test_client.post(
        "/enrich",
        files={"file": ("CTX000000001.csv", create_dummy_csv(), "text/csv")},
        data={"format": "json"},
    )

    assert response.status_code == 200
    assert "document_json" not in response.json()


def test_enrich_text_accepts_an_inline_baseline(tmp_path, monkeypatch, test_client):
    """/enrich_text takes the baseline as an embedded object rather than an upload part,
    matching the other services' inline-JSON endpoints."""
    monkeypatch.setattr(enr, "_API_JOBS_ROOT", tmp_path)
    monkeypatch.setattr(enr.subprocess, "run", _fake_pipeline_run(tmp_path))

    response = test_client.post(
        "/enrich_text",
        json={
            "doc_id": "CTX000000001",
            "lines": ["Praha"],
            "document_json": _UPSTREAM_BASELINE,
        },
    )

    assert response.status_code == 200
    assert response.json()["document_json"]["page_categories"] == {"1": "Drawing"}


def test_enrich_text_rejects_a_non_object_baseline(test_client):
    response = test_client.post(
        "/enrich_text",
        json={"lines": ["Praha"], "document_json": "not-an-object"},
    )
    assert response.status_code == 422


def test_document_json_part_is_advertised_in_the_openapi_schema():
    """The part has to be discoverable, not just accepted: /docs and every generated
    client are built from this schema, and an undocumented optional part is one nobody
    outside this repo can use."""
    from service.api import app as service_app

    for path in ("/enrich", "/jobs"):
        schema_ref = service_app.openapi()["paths"][path]["post"]["requestBody"]["content"][
            "multipart/form-data"
        ]["schema"]
        name = schema_ref["$ref"].rsplit("/", 1)[-1]
        properties = service_app.openapi()["components"]["schemas"][name]["properties"]
        assert "document_json" in properties, f"{path} does not advertise document_json"


# ── D13 (atrium-project#84): no answer without its provenance or its record ───────────────────


def _without_merged_paradata(inner):
    """The stand-in run, minus the merged record a real run leaves."""

    def _run(cmd, **kwargs):
        result = inner(cmd, **kwargs)
        workspace = Path(cmd[cmd.index("--config") + 1]).parent
        for merged in (workspace / "out" / "paradata").glob("*_pipeline-run.json"):
            merged.unlink()
        return result

    return _run


@pytest.mark.parametrize("fmt", ["json", "zip"])
def test_a_run_without_merged_paradata_is_a_500(tmp_path, monkeypatch, test_client, fmt):
    """Until 2026-12 the JSON answer was 200 with `paradata: null` and `limits_applied: []`, and
    the ZIP carried no provenance."""
    monkeypatch.setattr(enr, "_API_JOBS_ROOT", tmp_path)
    monkeypatch.setattr(
        enr.subprocess, "run", _without_merged_paradata(_fake_pipeline_run(tmp_path))
    )
    response = test_client.post(
        "/enrich",
        files={"file": ("CTX000000001.csv", create_dummy_csv(), "text/csv")},
        data={"format": fmt},
    )
    assert response.status_code == 500
    assert "no merged paradata" in response.json()["detail"]


def test_a_record_the_run_wrote_and_cannot_be_read_is_a_500(tmp_path, monkeypatch, test_client):
    """The record is there and load_document() raises: until 2026-12 the answer was 200 with
    `document_json: null`."""
    inner = _fake_pipeline_run(tmp_path)

    def _run(cmd, **kwargs):
        result = inner(cmd, **kwargs)
        Path(cmd[cmd.index("--document-json-out") + 1]).write_text('{"doc_id": ', "utf-8")
        return result

    monkeypatch.setattr(enr, "_API_JOBS_ROOT", tmp_path)
    monkeypatch.setattr(enr.subprocess, "run", _run)
    response = test_client.post(
        "/enrich",
        files={
            "file": ("CTX000000001.csv", create_dummy_csv(), "text/csv"),
            "document_json": (
                "CTX000000001.document.json",
                json.dumps(_UPSTREAM_BASELINE).encode("utf-8"),
                "application/json",
            ),
        },
    )
    assert response.status_code == 500
    assert "The record the run wrote cannot be read" in response.json()["detail"]


def test_the_zip_carries_the_calls_create_action(tmp_path, monkeypatch, test_client):
    """`format=zip` is the workspace output; it now carries the call's CreateAction too, the
    `paradata` a JSON answer carries (atrium-project#67 R2)."""
    import hashlib
    import io
    import zipfile

    from atrium_rocrate import action_problems

    monkeypatch.setattr(enr, "_API_JOBS_ROOT", tmp_path)
    monkeypatch.setattr(enr.subprocess, "run", _fake_pipeline_run(tmp_path))
    data = create_dummy_csv()
    response = test_client.post(
        "/enrich",
        files={"file": ("CTX000000001.csv", data, "text/csv")},
        data={"format": "zip"},
    )
    assert response.status_code == 200
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    action = json.loads(archive.read("paradata/CTX000000001.create-action.json"))
    assert action_problems(action) == []
    assert [(e["name"], e["sha512"]) for e in action["object"]] == [
        ("original", hashlib.sha512(data).hexdigest())
    ]
    teitok = archive.read("TEITOK/CTX000000001.teitok.xml")
    assert [(e["name"], e["sha512"]) for e in action["result"]] == [
        ("atr/teitok-xml", hashlib.sha512(teitok).hexdigest())
    ]


def test_the_original_keeps_the_name_the_workflow_passed(tmp_path, monkeypatch, test_client):
    """atrium-project#84, 13 December: the original file's distribution name is whatever the workflow
    passes in (`original_name`), `original` without one; one that cannot be the original's is a 422
    before the pipeline runs."""
    import io
    import zipfile

    monkeypatch.setattr(enr, "_API_JOBS_ROOT", tmp_path)
    monkeypatch.setattr(enr.subprocess, "run", _fake_pipeline_run(tmp_path))
    data = create_dummy_csv()
    response = test_client.post(
        "/enrich",
        files={"file": ("CTX000000001.csv", data, "text/csv")},
        data={"format": "zip", "original_name": "soubor/csv"},
    )
    assert response.status_code == 200, response.text
    action = json.loads(
        zipfile.ZipFile(io.BytesIO(response.content)).read(
            "paradata/CTX000000001.create-action.json"
        )
    )
    assert [e["name"] for e in action["object"]] == ["soubor/csv"]
    for path, kwargs in (
        (
            "/enrich",
            {
                "files": {"file": ("CTX000000001.csv", data, "text/csv")},
                "data": {"original_name": "metadata"},
            },
        ),
        ("/enrich_text", {"json": {"lines": ["Hradiště"], "original_name": "a b"}}),
        (
            "/jobs",
            {
                "files": {"file": ("CTX000000001.csv", data, "text/csv")},
                "data": {"original_name": "s3://x"},
            },
        ),
    ):
        refused = test_client.post(path, **kwargs)
        assert refused.status_code == 422, (path, refused.text)
        assert refused.json()["reason"] == "invalid_original_name", path
