"""api_4_stats.sh end to end on a committed sample: real pages, and the contract gate.

CTX000000002 has four pages. Before issue #38 stage 4 read UDPipe's chunk markers as pages,
so its summary said "page 1" for everything and its TEITOK kept page 4's first line on
page 3. The stage now reads the rows file stage 2 keeps next to the CoNLL-U.
"""

import csv
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLES = REPO_ROOT / "data_samples"
DOC = "CTX000000002"

pytest.importorskip("lxml", reason="the stage's output-contract gate needs lxml")


def _add_document(out, doc):
    (out / "UDP").mkdir(parents=True, exist_ok=True)
    shutil.copy(SAMPLES / "UDP" / f"{doc}.conllu", out / "UDP")
    shutil.copy(SAMPLES / "UDP" / f"{doc}.rows.tsv", out / "UDP")
    shutil.copytree(SAMPLES / "NE" / doc, out / "NE" / doc)


def _run4(cfg):
    env = dict(os.environ, ATRIUM_CONFIG=str(cfg))
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    return subprocess.run(
        ["bash", str(REPO_ROOT / "api_4_stats.sh")],
        capture_output=True, text=True, cwd=REPO_ROOT, env=env,
    )  # fmt: skip


def _stage4(tmp_path, extra_teitok=None, alto_dir=None, save_conllu_ne="true", run=True):
    out = tmp_path / "out"
    _add_document(out, DOC)
    if extra_teitok is not None:
        (out / "TEITOK").mkdir()
        (out / "TEITOK" / "old.teitok.xml").write_text(extra_teitok, encoding="utf-8")
    cfg = tmp_path / "config.txt"
    cfg.write_text(
        f'OUTPUT_DIR="{out}"\n'
        'CONLLU_INPUT_DIR="$OUTPUT_DIR/UDP"\n'
        'TSV_INPUT_DIR="$OUTPUT_DIR/NE"\n'
        'SUMMARY_OUTPUT_DIR="$OUTPUT_DIR/UDP_NE"\n'
        'TEITOK_OUTPUT_DIR="$OUTPUT_DIR/TEITOK"\n'
        f'INPUT_ALTO_DIR="{alto_dir or SAMPLES / "ALTO"}"\n'
        'PARADATA_DIR="$OUTPUT_DIR/paradata"\n'
        f'TEMP_TXT_DIR="{tmp_path / "txt"}"\n'
        'MODEL_NAMETAG="nametag3-czech-cnec2.0-240830"\n'
        f"SAVE_CSV=true\nSAVE_CONLLU_NE={save_conllu_ne}\nSAVE_TEITOK=true\n",
        encoding="utf-8",
    )
    if not run:
        return out, cfg
    return out, _run4(cfg)


def test_stage_4_writes_real_pages(tmp_path):
    out, run = _stage4(tmp_path)
    assert run.returncode == 0, run.stdout + run.stderr

    with open(out / "UDP_NE" / DOC / f"{DOC}.csv", encoding="utf-8") as fh:
        pages = [row["page_id"] for row in csv.DictReader(fh)]
    assert sorted(set(pages), key=int) == ["1", "2", "3", "4"]
    tokens_on_page_4 = [p for p in pages if p == "4"]
    assert len(tokens_on_page_4) == 11  # "Soubor nálezů byl uložen v depozitáři." + "A123/2024"

    # the summary has a row per page with entities: the pages whose NE file has a B- tag
    with_entities = sorted(
        re.search(r"-(\d+)\.tsv$", f.name).group(1)
        for f in (SAMPLES / "NE" / DOC).glob("*.tsv")
        if "\tB-" in f.read_text(encoding="utf-8")
    )
    with open(out / "summary_ne_counts.csv", encoding="utf-8-sig") as fh:
        summary_pages = [row["page"] for row in csv.DictReader(fh)]
    assert summary_pages == with_entities and len(with_entities) > 1

    # Pages, lines and tokens as in the committed sample. (Not byte-identical: NE/ holds
    # OntoNotes tags, while the committed TEITOK was written from the CNEC-tagged UDP_NE/
    # CoNLL-U -- the samples predate the OntoNotes default; a LINDAT refresh aligns them.)
    def layout(path):
        root = ET.parse(path).getroot()
        return [
            (el.tag, el.get("id"), el.get("bbox"))
            for el in root.find("text").iter()
            if el.tag in ("pb", "lb", "tok", "s", "div")
        ]

    written = out / "TEITOK" / f"{DOC}.teitok.xml"
    assert layout(written) == layout(SAMPLES / "TEITOK" / f"{DOC}.teitok.xml")
    s5 = ET.parse(written).getroot().find(".//s[@id='s-5']")
    assert [el.get("id") for el in s5.iter() if el.tag in ("pb", "lb")] == [
        "lb-3.2",
        "pb-4",
        "lb-4.1",
    ]


def test_stage_4_exits_5_when_the_output_contract_fails(tmp_path):
    """A teitok-2 file with a duplicate page id passes the XSD but not the contract; the
    stage halts with exit 5 -- not 1, which means "the run produced nothing"."""
    broken = (SAMPLES / "TEITOK" / f"{DOC}.teitok.xml").read_text(encoding="utf-8")
    broken = broken.replace('id="pb-3"', 'id="pb-2"', 1)
    _, run = _stage4(tmp_path, extra_teitok=broken)
    assert run.returncode == 5, run.stdout + run.stderr
    assert "TEITOK output contract failed" in run.stderr
    assert "duplicate @id 'pb-2'" in run.stderr


def test_stage_4_paradata_name_files_as_entries_never_paths(tmp_path, monkeypatch):
    """atrium-project#84 decision 1(c): the run's config holds its settings only; the CoNLL-U, NameTag
    TSVs and layout read and the CSVs written are `inputs`/`outputs` entries by file name and
    SHA-512, `stored: false`; the TEITOK and the record by their distribution names."""
    monkeypatch.delenv("INPUT_PAGES_DIR", raising=False)
    out, run = _stage4(tmp_path)
    assert run.returncode == 0, run.stdout + run.stderr
    records = [json.loads(p.read_text(encoding="utf-8")) for p in (out / "paradata").glob("*.json")]
    (record,) = [r for r in records if r.get("config", {}).get("script") == "api_4_stats"]
    config = record["config"]
    assert not {"conllu_input_dir", "tsv_input_dir", "output_dir", "alto_dir", "pages_dir"} & set(
        config
    )
    assert config["save_teitok"] == "true"  # the other settings as given
    files_in = [e["name"] for e in record["inputs"] if e["stored"] is False]
    files_out = [e["name"] for e in record["outputs"] if e["stored"] is False]
    assert any(name.endswith(".conllu") for name in files_in) and any(
        name.endswith(".tsv") for name in files_in
    )
    assert any(name.endswith(".csv") for name in files_out)
    assert all(len(e["sha512"]) == 128 for e in record["inputs"] + record["outputs"])
    assert str(tmp_path) not in json.dumps(record) and str(SAMPLES) not in json.dumps(record)


def _summary_rows(out):
    with open(out / "summary_ne_counts.csv", encoding="utf-8-sig") as fh:
        return [(row["file"], row["page"], row["ne1"]) for row in csv.DictReader(fh)]


@pytest.mark.parametrize("save_conllu_ne", ["true", "false"])
def test_a_resumed_run_keeps_the_summary_rows_of_the_documents_it_skips(tmp_path, save_conllu_ne):
    """The summary is written afresh by every run. A resumed run deleted it and then skipped the
    finished documents, so it held only the documents of the last run; their rows are now rebuilt
    from the merged CoNLL-U (or, when that is not kept, the UDPipe and NameTag output again)."""
    out, cfg = _stage4(tmp_path, save_conllu_ne=save_conllu_ne, run=False)
    first = _run4(cfg)
    assert first.returncode == 0, first.stdout + first.stderr
    rows_of_doc = _summary_rows(out)
    assert rows_of_doc and {f for f, _, _ in rows_of_doc} == {DOC}

    _add_document(out, "CTX000000001")  # a document the resumed run has to process
    second = _run4(cfg)
    assert second.returncode == 0, second.stdout + second.stderr
    rows = _summary_rows(out)
    assert [r for r in rows if r[0] == DOC] == rows_of_doc
    assert any(f == "CTX000000001" for f, _, _ in rows)
    merged = out / "UDP_NE" / DOC / f"{DOC}.conllu"
    assert merged.exists() == (save_conllu_ne == "true")  # the files of the skipped document stay
    (record,) = [
        r
        for r in (
            json.loads(p.read_text(encoding="utf-8")) for p in (out / "paradata").glob("*.json")
        )
        if r["statistics"]["skipped_files"]
    ]
    assert [s["file"] for s in record["skipped_files_detail"]] == [DOC]


def test_stage_4_exits_5_when_a_layout_cannot_be_used_in_full(tmp_path):
    """D13 (atrium-project#84): an ALTO file that cannot be read gave a TEITOK without a layout,
    with a warning, and exit 0. The document fails now, with the TEITOK contract's code."""
    alto_dir = tmp_path / "alto"
    alto_dir.mkdir()
    (alto_dir / f"{DOC}.alto.xml").write_text(
        (SAMPLES / "ALTO" / f"{DOC}.alto.xml").read_text(encoding="utf-8")[:-300],
        encoding="utf-8",
    )
    out, run = _stage4(tmp_path, alto_dir=alto_dir)
    assert run.returncode == 5, run.stdout + run.stderr
    assert "[layout] NOT USABLE" in run.stderr and "Failed to parse ALTO" in run.stderr
    assert not (out / "TEITOK" / f"{DOC}.teitok.xml").exists()
    (record,) = [
        json.loads(p.read_text(encoding="utf-8")) for p in (out / "paradata").glob("*.json")
    ]
    assert record["action_status"] == "failed"
    assert "layout source" in record["error"]
