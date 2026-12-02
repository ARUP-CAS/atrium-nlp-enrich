#!/usr/bin/env python3
"""
run_pipeline.py — End-to-end orchestrator for the ATRIUM nlp-enrich pipeline.

Runs the four shell stages in order

    api_1_manifest.sh → api_2_udp.sh → api_3_nt.sh → api_4_stats.sh

optionally followed by the opt-in record projection onto the TEITOK files
(api_util/teitok_project.py, --teitok-enrichment; atrium-project#70), then merges every
per-stage paradata JSON produced during THIS run into a single
``pipeline-run-merged`` summary record via
``atrium_paradata.merge_run_paradata``.

Keywords are not made here: the statistical and the controlled kind moved to
atrium-keyword-extract on 2026-10-01 (atrium-keyword-extract#1). The pipeline's ``keywords``
and ``llm`` stages and their flags (``--kw``, ``--kw-method``, ``-n``, ``--kw-fallback``,
``--skip-keywords``, ``--llm``, ``--llm-config``, ``--skip-llm``) are gone.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from atrium_document import canonical_doc_id
from atrium_paradata import merge_run_paradata

# ───────────────────────────────────────────────────────────────────────────────
# Constants
# ───────────────────────────────────────────────────────────────────────────────

_REPO_ROOT = Path(__file__).resolve().parent
_CONFIG_NAME = "config_api.txt"
_STAGE_SPACING_SECONDS = 1.1

_RUNNER_ENV_VARS = (
    "ATRIUM_RUNNER_IMAGE",
    "ATRIUM_RUNNER_REPO",
    "ATRIUM_RUNNER_REF",
)

_CORE_STAGES: Dict[str, Tuple[str, str]] = {
    "manifest": ("api_1_manifest.sh", "Generate manifest"),
    "udp": ("api_2_udp.sh", "UDPipe morphology/syntax"),
    "nt": ("api_3_nt.sh", "NameTag NER"),
    "stats": ("api_4_stats.sh", "Statistics + TEITOK"),
}
_CORE_ORDER = ["manifest", "udp", "nt", "stats"]
_FULL_STAGE_ORDER = _CORE_ORDER + ["project"]

# --with-flexiconv: api_flexiconv.sh runs first, and FLEXICONV_ANNOTATE=true makes the manifest
# take the converted documents in and stage 4 take their layout from them (issue #10, stage 6).
_FLEXICONV_STAGE = {
    "name": "flexiconv",
    "script": "api_flexiconv.sh",
    "label": "flexiconv conversion to TEITOK",
    "skip": False,
}

# ───────────────────────────────────────────────────────────────────────────────
# config_api.txt parsing
# ───────────────────────────────────────────────────────────────────────────────


def _parse_config(config_path: Path) -> Dict[str, str]:
    if not config_path.exists():
        raise FileNotFoundError(
            f"Config file not found: {config_path}. "
            f"Run the pipeline from the repository root, or pass --config."
        ) from None

    values: Dict[str, str] = {}
    assign_re = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$")

    with open(config_path, "r", encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            m = assign_re.match(line)
            if not m:
                continue
            key, rhs = m.group(1), m.group(2).strip()

            if rhs and rhs[0] in ("'", '"'):
                quote = rhs[0]
                end = rhs.find(quote, 1)
                if end != -1:
                    rhs = rhs[1:end]
                else:
                    rhs = rhs[1:]
            else:
                rhs = rhs.split("#", 1)[0].strip()

            def _expand(match: "re.Match[str]") -> str:
                name = match.group(1) or match.group(3)
                value = values.get(name, os.environ.get(name, ""))
                # `${NAME:-default}`, as the stages' `source` reads it: the default when
                # NAME is unset or empty. config_api.txt writes its env-overridable knobs
                # this way (REGENERATE_TEITOK, FLEXICONV_ANNOTATE, TEITOK_ENRICHMENT).
                if match.group(2) is not None and not value:
                    return match.group(2)
                return value

            rhs = re.sub(
                r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}|\$([A-Za-z_][A-Za-z0-9_]*)",
                _expand,
                rhs,
            )

            values[key] = rhs

    return values


def _config_bool(values: Dict[str, str], key: str, default: bool) -> bool:
    raw = values.get(key)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "y", "on")


def _build_stage_env(config_path: Optional[Path] = None) -> Dict[str, str]:
    env = dict(os.environ)
    env.setdefault("ATRIUM_RUNNER_REPO", "https://github.com/ufal/atrium-nlp-enrich")
    if config_path is not None:
        env["ATRIUM_CONFIG"] = str(config_path.resolve())
    # The stage scripts call `python3` from PATH. Run from a virtual environment that is not
    # activated (`venv/bin/python run_pipeline.py`, or the service started as
    # `venv/bin/python -m service.api`), that found another interpreter, without the
    # environment's packages (atrium-nlp-enrich#42). A virtual environment's bin always has
    # its own `python3`, so it goes first.
    if sys.prefix != sys.base_prefix:
        bindir = str(Path(sys.executable).parent)
        path = env.get("PATH", "")
        if path.split(os.pathsep)[0] != bindir:
            env["PATH"] = bindir + os.pathsep + path if path else bindir
    return env


#: What the stage scripts' own `python3` cannot run without: the LINDAT clients of stages 2
#: and 3, and stage 4's TEITOK output gate (only when it writes TEITOK). Without them a stage
#: stopped halfway, and before the exit code was passed on, the run was reported as a
#: success with no document record (atrium-nlp-enrich#42).
_STAGE_MODULES: Dict[str, Tuple[str, ...]] = {
    "udp": ("requests",),
    "nt": ("requests",),
    "stats": ("lxml",),
}

_MISSING_MODULES_PROBE = (
    "import importlib.util, sys; "
    "print(' '.join(m for m in sys.argv[1:] if importlib.util.find_spec(m) is None))"
)


def _stage_python_problem(
    env: Dict[str, str], stages: List[str], values: Dict[str, str]
) -> Optional[str]:
    """Why the ``python3`` the stage scripts will run cannot run them, or None."""
    needed = sorted(
        {
            module
            for stage in stages
            for module in _STAGE_MODULES.get(stage, ())
            if not (module == "lxml" and not _config_bool(values, "SAVE_TEITOK", True))
        }
    )
    if not needed:
        return None
    python = shutil.which("python3", path=env.get("PATH"))
    if python is None:
        return (
            "The stage scripts run `python3`, and there is none on PATH. Run the pipeline "
            "with the Python that has requirements.txt installed."
        )
    try:
        proc = subprocess.run(
            [python, "-c", _MISSING_MODULES_PROBE, *needed],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"The stage scripts run `python3` from PATH ({python}), which did not start: {exc}."
    missing = proc.stdout.split() if proc.returncode == 0 else needed
    if not missing:
        return None
    return (
        f"The stage scripts run `python3` from PATH ({python}), which cannot import "
        f"{', '.join(missing)}. Run the pipeline with the Python that has requirements.txt "
        f"installed (a virtual environment's bin is put first on the stages' PATH), or "
        f"install it there: {python} -m pip install -r requirements.txt"
    )


def _snapshot_paradata_dir(paradata_dir: Path) -> set:
    if not paradata_dir.exists():
        return set()
    out = set()
    for p in paradata_dir.glob("*.json"):
        if p.name.startswith(".state_"):
            continue
        out.add(p.resolve())
    return out


def _new_paradata_files(paradata_dir: Path, before: set) -> List[Path]:
    current: List[Path] = []
    if not paradata_dir.exists():
        return current
    for p in paradata_dir.glob("*.json"):
        if p.name.startswith(".state_"):
            continue
        rp = p.resolve()
        if rp not in before:
            current.append(rp)
    current.sort(key=lambda x: x.stat().st_mtime)
    return current


def _sweep_stale_state_files(paradata_dir: Path) -> List[str]:
    removed: List[str] = []
    if not paradata_dir.exists():
        return removed
    for p in paradata_dir.glob(".state_*.json"):
        try:
            p.unlink()
            removed.append(p.name)
        except OSError:
            pass
    return removed


class StageResult:
    def __init__(
        self,
        name: str,
        label: str,
        returncode: int,
        paradata: Optional[Dict[str, Any]],
        paradata_path: Optional[Path],
    ) -> None:
        self.name = name
        self.label = label
        self.returncode = returncode
        self.paradata = paradata
        self.paradata_path = paradata_path

    @property
    def stats(self) -> Dict[str, Any]:
        if not self.paradata:
            return {}
        return self.paradata.get("statistics", {}) or {}


def _run_subprocess(cmd: List[str], env: Dict[str, str], cwd: Path) -> int:
    print(f"\n──> $ {' '.join(shlex.quote(c) for c in cmd)}", flush=True)
    proc = subprocess.run(cmd, env=env, cwd=str(cwd))
    return proc.returncode


def _collect_stage_paradata(
    paradata_dir: Path, before: set
) -> Tuple[Optional[Dict[str, Any]], Optional[Path]]:
    new_files = _new_paradata_files(paradata_dir, before)
    if not new_files:
        return None, None
    newest = new_files[-1]
    try:
        with open(newest, "r", encoding="utf-8") as fh:
            return json.load(fh), newest
    except (OSError, json.JSONDecodeError):
        return None, newest


def _is_empty_failure(stats: Dict[str, Any], strict: bool = False) -> bool:
    if strict:
        return int(stats.get("processed", stats.get("successfully_processed", 0))) == 0

    total = int(stats.get("input_files_total") or 0)
    processed = int(stats.get("successfully_processed") or 0)
    skipped = int(stats.get("skipped_files") or 0)
    if total <= 0:
        return False
    if processed > 0:
        return False
    if skipped >= total and total > 0:
        return False
    return True


def _space_stages(last_start: Optional[float]) -> float:
    now = time.time()
    if last_start is not None:
        elapsed = now - last_start
        if elapsed < _STAGE_SPACING_SECONDS:
            time.sleep(_STAGE_SPACING_SECONDS - elapsed)
    return time.time()


def _resolve_skips(args: argparse.Namespace, values: Dict[str, str]) -> Dict[str, bool]:
    skips = {
        s: bool(getattr(args, f"skip_{s}", False))
        or _config_bool(values, f"SKIP_{s.upper()}", False)
        for s in _FULL_STAGE_ORDER
    }
    start_from = getattr(args, "start_from", None)
    if start_from:
        for s in _FULL_STAGE_ORDER[: _FULL_STAGE_ORDER.index(start_from)]:
            skips[s] = True
    return skips


def _build_plan(args: argparse.Namespace, values: Dict[str, str]) -> Dict[str, Any]:
    skips = _resolve_skips(args, values)

    # Restore the filter so we only process core stages requested via --stages
    core = [s for s in _CORE_ORDER if s in args.stages]

    output_dir = values.get("OUTPUT_DIR", "")
    paradata_dir = values.get("PARADATA_DIR") or (
        f"{output_dir}/paradata" if output_dir else "paradata"
    )

    plan_stages: List[Dict[str, str]] = []
    with_flexiconv = bool(getattr(args, "with_flexiconv", False))
    if with_flexiconv:
        # The conversion precedes every stage, so any --start-from (or SKIP_FLEXICONV) skips it.
        skip_flexiconv = bool(getattr(args, "start_from", None)) or _config_bool(
            values, "SKIP_FLEXICONV", False
        )
        plan_stages.append(dict(_FLEXICONV_STAGE, skip=skip_flexiconv))

    # Iterate over 'core' instead of '_CORE_ORDER'
    for name in core:
        script, label = _CORE_STAGES[name]
        plan_stages.append({"name": name, "script": script, "label": label, "skip": skips[name]})

    teitok_enrichment = bool(getattr(args, "teitok_enrichment", False)) or _config_bool(
        values, "TEITOK_ENRICHMENT", False
    )
    skip_untrustworthy_lines = bool(
        getattr(args, "skip_untrustworthy_lines", False)
    ) or _config_bool(values, "SKIP_UNTRUSTWORTHY_LINES", False)
    if teitok_enrichment:
        plan_stages.append(
            {
                "name": "project",
                "script": "api_util/teitok_project.py",
                "label": "Record projection onto TEITOK (opt-in)",
                "skip": skips["project"],
            }
        )
    fail_on_empty = (
        False if getattr(args, "force", False) else _config_bool(values, "FAIL_ON_EMPTY", True)
    )

    return {
        "repository": "https://github.com/ufal/atrium-nlp-enrich",
        "config_file": str(getattr(args, "config", "config_api.txt")),
        "output_dir": output_dir,
        "paradata_dir": paradata_dir,
        "input_tables_dir": values.get("INPUT_TABLES_DIR", ""),
        "fail_on_empty": fail_on_empty,
        "teitok_enrichment": teitok_enrichment,
        "skip_untrustworthy_lines": skip_untrustworthy_lines,
        "teitok_output_dir": values.get("TEITOK_OUTPUT_DIR")
        or (f"{output_dir}/TEITOK" if output_dir else "TEITOK"),
        "teitok_flexiconv_dir": values.get("TEITOK_FLEXICONV_DIR", ""),
        "stage_plan": plan_stages,
        "skips": skips,
        "with_flexiconv": with_flexiconv,
        "runner_provenance": {v: os.environ.get(v, "") for v in _RUNNER_ENV_VARS},
    }


def _pipeline_doc_id(input_tables_dir: str, flexiconv_dir: str = "") -> Optional[str]:
    """The doc_id nlp-enrich's own stages will derive for this run, from the single input in
    INPUT_TABLES_DIR -- a CSV, XLSX or text file, what stage 1 reads there -- or, with none
    there, the single converted TEITOK file in ``flexiconv_dir`` (FLEXICONV_ANNOTATE)
    (mirrors summarize_nt_udp.py's doc_name, which in turn traces back to this same file via
    the manifest). None when there are zero or several -- batch runs have no single answer, so
    callers should fall back to their prior, doc_id-agnostic behavior rather than guess. It
    used to look at CSV files only (atrium-project#72).

    Both ends of that chain now go through `atrium_document.canonical_doc_id()` (issue
    atrium-project#10, D3). This used to be `matches[0].stem`, and "mirrors" was the whole
    load-bearing property: the bridge seeds and collects `<doc_id>.document.json`, so if
    this predicts "X.v2" where the stats stage writes "X", the seeded baseline is orphaned
    and every upstream block is silently dropped (rule 3) -- the same failure mode
    _prepare_document_json_bridge already documents for a wrong upstream doc_id.
    """
    matches = _stage1_inputs(input_tables_dir, flexiconv_dir)
    if len(matches) != 1:
        return None
    return canonical_doc_id(matches[0])


def _stage1_inputs(input_tables_dir: str, flexiconv_dir: str = "") -> List[Path]:
    """The inputs ``_pipeline_doc_id`` looks at: the tables and texts in INPUT_TABLES_DIR, else the
    converted TEITOK files in ``flexiconv_dir``."""
    matches: List[Path] = []
    if input_tables_dir and Path(input_tables_dir).is_dir():
        matches = sorted(
            p
            for p in Path(input_tables_dir).iterdir()
            if p.is_file() and p.suffix.lower() in _STAGE1_SUFFIXES
        )
    if not matches and flexiconv_dir and Path(flexiconv_dir).is_dir():
        matches = sorted(Path(flexiconv_dir).glob("*.teitok.xml"))
    return matches


#: What stage 1 reads from INPUT_TABLES_DIR (api_1_manifest.sh; api_util/line_inputs.py).
_STAGE1_SUFFIXES = (".csv", ".xlsx", ".txt")


def _write_record_text(document_json: str, input_tables_dir: str) -> Optional[Path]:
    """``--text-from-record``: the record's lines as ``<doc_id>.csv`` in INPUT_TABLES_DIR, the
    table the service makes of a record sent without one (``record_layout.record_rows``:
    ``lines[]`` with text, in record order, untrustworthy categories left out; atrium-project#72).
    None, with the reason on stderr, when it cannot be written."""
    from api_util import line_inputs
    from api_util.record_layout import record_rows

    try:
        record = json.loads(Path(document_json).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        print(f"[ERROR] --text-from-record: cannot read {document_json}: {exc}", file=sys.stderr)
        return None
    rows = record_rows(record)
    if not rows:
        print(
            f"[ERROR] --text-from-record: {document_json} has no text in lines[] to enrich "
            "(e.g. a scanned PDF whose pages need OCR).",
            file=sys.stderr,
        )
        return None
    if not input_tables_dir:
        print("[ERROR] --text-from-record: INPUT_TABLES_DIR is not set.", file=sys.stderr)
        return None
    target = (
        Path(input_tables_dir)
        / f"{line_inputs.sanitize_doc_id(str(record.get('doc_id') or 'document'))}.csv"
    )
    if target.exists():
        print(
            f"[ERROR] --text-from-record: {target} exists; not replacing an input.",
            file=sys.stderr,
        )
        return None
    line_inputs.write_table(rows, target)
    print(f"[document] the record's text: {len(rows)} lines written to {target}")
    return target


def _prepare_document_json_bridge(
    document_json: Optional[str], doc_id: Optional[str] = None
) -> Path:
    """Seed a scratch directory for the 'stats' stage's existing --document-json-dir support.

    api_4_stats.sh / api_util/summarize_nt_udp.py already implement the accretion read+write
    correctly in directory form (one <doc_id>.document.json per document); this only translates
    the single-file --document-json convenience flag into that existing shape rather than adding
    a second implementation.

    Scoped to a single document, matching --document-json/--document-json-out on the other tool
    repos. Seeded under `doc_id` (nlp-enrich's OWN authoritative id, see _pipeline_doc_id) when
    given, NOT the baseline's own declared `doc_id` field -- an upstream tool can get that field
    wrong (verified: atrium-translator derives it from a per-page split filename like
    "CTX000000003-1.alto.xml", producing doc_id "CTX000000003-1" instead of "CTX000000003" when
    fed one page of a document rather than a whole standalone file). Seeding under the WRONG id
    left the baseline as an orphaned file nlp-enrich's own stats stage never looked for and never
    touched, alongside a second, baseline-less file it wrote under the id it actually computed --
    _collect_document_json_output would then arbitrarily pick one, non-deterministically dropping
    every upstream block (page_categories, translations, ...) about half the time (observed live:
    ufal/atrium-project#18 e2e run 30690789869). Seeding under the caller-supplied `doc_id`
    instead means both ends of the bridge always agree on one filename -- deterministically
    correct when they match reality, and deterministically "own part only" (rule 3) on the rare
    doc_id it still can't be determined for, never a coin flip.
    """
    scratch_dir = Path(tempfile.mkdtemp(prefix="atrium_document_json_"))
    if document_json:
        baseline = Path(document_json)
        if not baseline.exists():
            print(
                f"[document] baseline {baseline} not found — nlp-enrich will emit its own part only",
                file=sys.stderr,
            )
        else:
            seed_id = doc_id
            if not seed_id:
                # utf-8-sig: a seed saved by a Windows editor starts with a BOM, which the
                # service's record part accepts (atrium-project#72).
                data = json.loads(baseline.read_text(encoding="utf-8-sig"))
                seed_id = data.get("doc_id")
            if not seed_id:
                print(
                    f"[document] baseline {baseline} has no doc_id — cannot seed the accretion "
                    "directory; nlp-enrich will emit its own part only",
                    file=sys.stderr,
                )
            else:
                shutil.copyfile(baseline, scratch_dir / f"{seed_id}.document.json")
    return scratch_dir


#: (atrium-project#10, J4) The one stdout token an automated caller greps for. On STDOUT and
#: at the END of the run, deliberately: the failure this reports is a document hook that
#: failed and degraded to a stderr warning per rule 3 — correct behaviour, but it left the
#: CLI exiting 0 with the promised --document-json-out file absent and the only evidence
#: buried mid-stream in stderr, hundreds of lines above the summary. Keeping the graceful
#: degradation and adding a terminal, greppable line is what makes it *detectable* without
#: making an inherited upstream gap fatal.
DOC_JSON_NOT_WRITTEN_MARKER = "[document-json] NOT WRITTEN"

#: (D13, atrium-project#84) The stdout token of a run whose merged paradata could not be written: the
#: run exits 1 and the service answers 500 on it. Until 2026-12 a warning, and the run exited 0.
PARADATA_NOT_WRITTEN_MARKER = "[paradata] NOT WRITTEN"


def _collect_document_json_output(
    scratch_dir: Path,
    document_json_out: str,
    doc_id: Optional[str] = None,
    baseline: Optional[str] = None,
) -> bool:
    """Copy the 'stats' stage's accreted record out to the caller's requested path.

    Returns True when `document_json_out` was written, False when no record was produced --
    the caller reports that once, on stdout, at the end of the run (see
    DOC_JSON_NOT_WRITTEN_MARKER).

    When `doc_id` is known (see _pipeline_doc_id), collects that exact
    `<doc_id>.document.json` -- deterministic, and immune to an orphaned, differently-named
    seed file left behind by a doc_id mismatch (see _prepare_document_json_bridge). Falls back
    to globbing *.document.json only when doc_id couldn't be determined; zero files found means
    the stage never reached the document-json hook (e.g. no CoNLL-U was produced upstream) --
    reported, and the run fails (D13). More than one (a conversion that gave several documents)
    is refused the same way: the bridge writes one document's record, and until 2026-12 it took
    the first and dropped the others. ``main()`` refuses a batch it can see before any stage runs
    (exit 2).

    A record byte-identical to ``baseline`` (the caller's --document-json, which seeded the
    scratch directory) is the seed the hook never rewrote. It is not copied out either, so the
    caller is not handed its own record back as if nlp-enrich had enriched it
    (atrium-nlp-enrich#42).
    """
    if doc_id:
        record = scratch_dir / f"{doc_id}.document.json"
        if not record.exists():
            print(
                f"[document] no document record was produced at {record} — "
                f"{document_json_out} was NOT written",
                file=sys.stderr,
            )
            return False
        records = [str(record)]
    else:
        records = glob.glob(str(scratch_dir / "*.document.json"))
        if not records:
            print(
                f"[document] no document record was produced in {scratch_dir} — "
                f"{document_json_out} was NOT written",
                file=sys.stderr,
            )
            return False
        if len(records) > 1:
            print(
                f"[document] {len(records)} document records found in {scratch_dir}, expected 1 "
                f"(this bridge is single-document only) — {document_json_out} was NOT written",
                file=sys.stderr,
            )
            return False
    if baseline and Path(baseline).is_file():
        if Path(records[0]).read_bytes() == Path(baseline).read_bytes():
            print(
                f"[document] the document hook did not update the record (see its "
                f"'document-json hook failed' line above) — {document_json_out} was NOT written",
                file=sys.stderr,
            )
            return False
    out_path = Path(document_json_out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(records[0], out_path)
    print(f"[document] Record written → {out_path}", flush=True)
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Run the ATRIUM nlp-enrich pipeline end-to-end and merge "
        "per-stage paradata into a single run record.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # 1. Existing arguments (Ensure these only appear ONCE)
    parser.add_argument("--config", type=Path, default=_REPO_ROOT / _CONFIG_NAME)
    parser.add_argument("--stages", nargs="+", choices=_CORE_ORDER, default=list(_CORE_ORDER))

    # 2. New arguments for skipping/resuming
    parser.add_argument(
        "--start-from",
        choices=_FULL_STAGE_ORDER,
        default=None,
        help="Run from this stage onward; skip every earlier stage.",
    )
    parser.add_argument("--skip-manifest", action="store_true", help="Skip manifest generation")
    parser.add_argument("--skip-udp", action="store_true", help="Skip UDPipe morphology/syntax")
    parser.add_argument("--skip-nt", action="store_true", help="Skip NameTag NER")
    parser.add_argument("--skip-stats", action="store_true", help="Skip Statistics + TEITOK")
    parser.add_argument(
        "--with-flexiconv",
        action="store_true",
        help="Convert INPUT_DOCS_DIR with flexiconv first (api_flexiconv.sh) and annotate the "
        "converted documents too (FLEXICONV_ANNOTATE=true for every stage).",
    )

    # 3. Rest of the existing arguments...
    parser.add_argument(
        "--strict-empty", action="store_true", help="Treat all-skipped runs as failures"
    )
    parser.add_argument(
        "--lang",
        default="cs",
        choices=("cs",),
        help="The language: cs, the only one. The UDPipe and NameTag models (MODEL_UDPIPE, "
        "MODEL_NAMETAG in the config) decide what is read; the service refuses any other value too.",
    )
    parser.add_argument(
        "--teitok-enrichment",
        action="store_true",
        help="Opt-in (default off; also TEITOK_ENRICHMENT=true in the config): project the "
        "document record's page categories and the keywords keyword-extract wrote into it "
        "(`enrichment`) into the TEITOK headers (api_util/teitok_project.py, atrium-project#70).",
    )
    parser.add_argument("--merged-out", default=None)
    parser.add_argument("--clean-state", action="store_true")
    parser.add_argument("-f", "--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--print-config", choices=["json"], default=None)

    # Document JSON Integration Arguments (issue #13). File-pair form, matching
    # alto-postprocess/translator/page-classification. The "stats" stage's own
    # api_4_stats.sh / api_util/summarize_nt_udp.py already implement the accretion
    # write via a directory-form --document-json-dir; this is a thin single-document
    # bridge in front of that existing, working path rather than a second
    # implementation — see _prepare_document_json_bridge().
    parser.add_argument(
        "--document-json",
        type=str,
        default=None,
        help="Baseline ATRIUM Document JSON to read before the 'stats' stage and accrete "
        "nlp-enrich's entities/pages contribution into.",
    )
    parser.add_argument(
        "--text-from-record",
        action="store_true",
        help="With --document-json: enrich the record's own lines[] (written as <doc_id>.csv "
        "into INPUT_TABLES_DIR, and left there), as the service does with a record sent "
        "without a file.",
    )
    parser.add_argument(
        "--skip-untrustworthy-lines",
        action="store_true",
        help="Opt-in (default off; also SKIP_UNTRUSTWORTHY_LINES=true in the config): leave out "
        "a table's rows whose categ is untrustworthy, Trash (atrium-project#72; atrium_vocab).",
    )
    parser.add_argument(
        "--document-json-out",
        type=str,
        default=None,
        help="Path to write the updated ATRIUM Document JSON. Requires --stages to include "
        "'stats' (the only stage that touches the document record).",
    )

    args = parser.parse_args(argv)

    values = _parse_config(args.config)
    plan = _build_plan(args, values)

    if args.print_config == "json":
        print(json.dumps(plan, indent=2, ensure_ascii=False))
        return 0

    output_dir = plan["output_dir"]
    paradata_dir = Path(plan["paradata_dir"])
    fail_on_empty = plan["fail_on_empty"]

    print("=== ATRIUM nlp-enrich pipeline runner ===")
    print(f"    config:        {args.config}")
    print(f"    output_dir:    {output_dir or '(unset)'}")
    print(f"    paradata_dir:  {paradata_dir}")

    if args.dry_run:
        print("\n[dry-run] Configuration valid; stage plan resolved. No stages executed.")
        return 0

    if args.clean_state:
        _sweep_stale_state_files(paradata_dir)

    env = _build_stage_env(config_path=args.config)
    if args.force:
        env["ATRIUM_FORCE_RUN"] = "1"
    if plan["with_flexiconv"]:
        # config_api.txt writes it as ${FLEXICONV_ANNOTATE:-false}, so this survives `source`
        env["FLEXICONV_ANNOTATE"] = "true"
    if plan["skip_untrustworthy_lines"]:
        # the same ${...:-false} form in config_api.txt
        env["SKIP_UNTRUSTWORTHY_LINES"] = "true"

    problem = _stage_python_problem(
        env, [s["name"] for s in plan["stage_plan"] if not s["skip"]], values
    )
    if problem:
        print(f"[ERROR] {problem}", file=sys.stderr, flush=True)
        if not args.force:
            return 3
        print("[WARN] --force: running the stages anyway.", file=sys.stderr, flush=True)

    if args.text_from_record:
        if not args.document_json:
            print("[ERROR] --text-from-record needs --document-json.", file=sys.stderr)
            return 2
        if _write_record_text(args.document_json, values.get("INPUT_TABLES_DIR", "")) is None:
            return 1

    doc_json_scratch_dir: Optional[Path] = None
    doc_json_doc_id: Optional[str] = None
    if args.document_json or args.document_json_out:
        annotate = plan["with_flexiconv"] or _config_bool(values, "FLEXICONV_ANNOTATE", False)
        flexiconv_dir = values.get("TEITOK_FLEXICONV_DIR", "") if annotate else ""
        doc_json_doc_id = _pipeline_doc_id(values.get("INPUT_TABLES_DIR", ""), flexiconv_dir)
        inputs = _stage1_inputs(values.get("INPUT_TABLES_DIR", ""), flexiconv_dir)
        if args.document_json_out and doc_json_doc_id is None and len(inputs) > 1:
            # One record per run: with several inputs there is no one document to write it for.
            # Refused before any stage, as ocr-postprocess refuses it; until 2026-12 the run went
            # on, took the first record, dropped the others and exited 0.
            print(
                f"[ERROR] --document-json-out writes one document's record, and this run has "
                f"{len(inputs)} inputs: run one document at a time, or leave the flag out.",
                file=sys.stderr,
            )
            return 2
        doc_json_scratch_dir = _prepare_document_json_bridge(args.document_json, doc_json_doc_id)

    before = _snapshot_paradata_dir(paradata_dir)
    results: List[StageResult] = []
    last_start: Optional[float] = None
    empty_failures: List[str] = []
    skipped_names: List[str] = []

    for s_info in [
        s for s in plan["stage_plan"] if s["name"] in _CORE_ORDER or s["name"] == "flexiconv"
    ]:
        name = s_info["name"]
        label = s_info["label"]
        if s_info["skip"]:
            print(f"\n-- SKIPPED: {name} — {label}")
            skipped_names.append(name)
            continue

        script_path = _REPO_ROOT / s_info["script"]
        if not script_path.exists():
            return 2

        last_start = _space_stages(last_start)
        snapshot = _snapshot_paradata_dir(paradata_dir)
        print(f"\n=== Stage: {name} — {label} ===")
        # Only "stats" (api_4_stats.sh) understands --document-json-dir — it's the stage that
        # calls document_hook.run_document_hook via summarize_nt_udp.py.
        stage_cmd = ["bash", str(script_path)]
        if name == "stats" and doc_json_scratch_dir is not None:
            stage_cmd += ["--document-json-dir", str(doc_json_scratch_dir)]
        rc = _run_subprocess(stage_cmd, env, _REPO_ROOT)

        paradata, ppath = _collect_stage_paradata(paradata_dir, snapshot)
        results.append(StageResult(name, label, rc, paradata, ppath))

        if rc != 0 and not args.force:
            _finalize_merge(results, paradata_dir, args, before, skipped_names)
            return rc

        if paradata is not None and _is_empty_failure(
            paradata.get("statistics", {}), strict=args.strict_empty
        ):
            empty_failures.append(name)

    doc_json_written: Optional[bool] = None
    if doc_json_scratch_dir is not None and args.document_json_out:
        doc_json_written = _collect_document_json_output(
            doc_json_scratch_dir, args.document_json_out, doc_json_doc_id, args.document_json
        )

    if plan["teitok_enrichment"]:
        label = "Record projection onto TEITOK (opt-in)"
        if plan["skips"]["project"]:
            print(f"\n-- SKIPPED: project — {label}")
            skipped_names.append("project")
        else:
            last_start = _space_stages(last_start)
            snapshot = _snapshot_paradata_dir(paradata_dir)
            print(f"\n=== Stage: project — {label} ===")
            cmd = _project_command(plan, args, paradata_dir, doc_json_scratch_dir)
            rc = _run_subprocess(cmd, env, _REPO_ROOT)
            paradata, ppath = _collect_stage_paradata(paradata_dir, snapshot)
            results.append(StageResult("project", label, rc, paradata, ppath))

            if rc != 0 and not args.force:
                _finalize_merge(results, paradata_dir, args, before, skipped_names)
                return rc

    merged = _finalize_merge(results, paradata_dir, args, before, skipped_names)

    # --force runs the stages after a failed one, but a failed stage is never reported as a success
    # (D13, atrium-project#84): the merged paradata already say `failed`, and the exit code says the
    # same -- the first failed stage's.
    failed_stages = [r for r in results if r.returncode != 0]
    if failed_stages:
        first = failed_stages[0]
        print(
            f"\n[FAIL] Stage(s) failed under --force: {', '.join(r.name for r in failed_stages)}; "
            f"exiting with {first.name}'s code {first.returncode}.",
            file=sys.stderr,
        )
        return first.returncode

    if not merged:
        print(
            f"{PARADATA_NOT_WRITTEN_MARKER} — the run's merged paradata could not be written; see "
            "the [ERROR] line on stderr for the reason.",
            flush=True,
        )
        return 1

    # (atrium-project#10, J4) The promise the run made and did not keep, restated on stdout
    # where an automated caller sees it. Since atrium-project#84 (D13) it fails the run: a
    # record that was asked for and not written must not let the job write anything to AMČR.
    # A missing upstream baseline is no such failure (rule 3: the record then holds
    # nlp-enrich's part only).
    if doc_json_written is False:
        print(
            f"{DOC_JSON_NOT_WRITTEN_MARKER} — --document-json-out "
            f"{args.document_json_out} was requested but the 'stats' stage produced no "
            f"document record; see the [document] lines on stderr for the reason.",
            flush=True,
        )
        return 1

    if empty_failures and fail_on_empty:
        print(
            f"\n[FAIL] Stage(s) processed nothing despite having input and no resume: {', '.join(empty_failures)}.",
            file=sys.stderr,
        )
        return 1

    return 0


def _project_command(
    plan: Dict[str, Any],
    args: argparse.Namespace,
    paradata_dir: Path,
    record_dir: Optional[Path],
) -> List[str]:
    """The ``project`` stage: api_util/teitok_project.py over this run's TEITOK directory.

    The record comes from the 'stats' stage's document-json directory when the run has one
    (``--document-json``/``--document-json-out``); without it there is nothing to project.
    The keywords come from the record (keyword-extract's blocks), not from this run.
    flexiconv's own TEITOK profile (TEITOK_FLEXICONV_DIR) is left alone.
    """
    teitok_dir = plan["teitok_output_dir"]
    cmd = [
        sys.executable,
        "-m",
        "api_util.teitok_project",
        "--teitok-dir",
        teitok_dir,
        "--in-place",
        "--exclude",
        plan["teitok_flexiconv_dir"] or str(Path(teitok_dir) / "flexiconv"),
        "--paradata-dir",
        str(paradata_dir),
    ]
    if record_dir is not None:
        cmd += ["--record-dir", str(record_dir)]
    return cmd


def _finalize_merge(
    results: List[StageResult],
    paradata_dir: Path,
    args: argparse.Namespace,
    before: set,
    skipped_names: List[str] = None,
) -> bool:
    """Merge this run's stage paradata into one ``pipeline-run-merged`` record. False when it could
    not be written (the reason on stderr; the run then fails, D13); True when it was, or when no
    stage left paradata to merge.

    Without ``--merged-out`` the record is named as the stages' files are
    (``ParadataLogger.file_stem``): ``<run_id>-<first 8 hex of its run_uuid>_nlp-enrich_pipeline-run.json``.
    ``merge_run_paradata`` mints the record's ``run_id`` and ``run_uuid`` and writes the path it is
    given, so the record is written under a temporary name in PARADATA_DIR and then renamed. Named
    by the one-second ``run_id`` alone, two runs merging in the same second overwrote each other.
    """
    ordered_paths: List[str] = []
    for r in results:
        if r.paradata_path is not None and Path(r.paradata_path).exists():
            ordered_paths.append(str(r.paradata_path))

    if not ordered_paths:
        ordered_paths = [str(p) for p in _new_paradata_files(paradata_dir, before)]

    if not ordered_paths:
        return True

    kwargs = {"pipeline": "nlp-enrich"}
    if skipped_names:
        kwargs["skipped_stages"] = skipped_names
    scratch = None
    try:
        if args.merged_out:
            merge_run_paradata(ordered_paths, args.merged_out, **kwargs)
            return True
        paradata_dir.mkdir(parents=True, exist_ok=True)
        # not *.json: no run collecting its stages' new paradata files takes it for one
        fd, scratch = tempfile.mkstemp(prefix=".pipeline-run-", suffix=".tmp", dir=paradata_dir)
        os.close(fd)
        written = merge_run_paradata(ordered_paths, scratch, **kwargs)
        record = json.loads(Path(written).read_text(encoding="utf-8"))
        uuid8 = str(record["run_uuid"]).rsplit(":", 1)[-1][:8]
        final = paradata_dir / f"{record['run_id']}-{uuid8}_nlp-enrich_pipeline-run.json"
        os.replace(written, final)
        scratch = None
        print(f"[paradata] Merged pipeline-run record: {final}", flush=True)
        return True
    except Exception as exc:
        print(f"[ERROR] Merged pipeline paradata could not be written: {exc}", file=sys.stderr)
        return False
    finally:
        if scratch is not None and os.path.exists(scratch):
            os.unlink(scratch)


if __name__ == "__main__":
    # The exit code is the contract (docs/usage.md, "Exit codes"; the service maps it to HTTP). A bare
    # main() exited 0 for every run, so a stage that failed was reported as a success.
    sys.exit(main())
