# 📓 atrium-nlp-enrich — agent_dev_logs/DEVLOG.md (timeline index)
> _NLP enrichment of OCR text lines: UDPipe, NameTag, statistical keywords, TEITOK. 2 open issues: #7 and #18 (deferred past the pilot, atrium-project#67). #42 (TEITOK layout from a born-digital record) closed 2026-10-21 after `v1.1.0-beta`–`v1.1.2-beta`; #41 closed 2026-10-13 (both pairs removed 2026-11-19). The LLM and vocabulary half left for atrium-keyword-extract on 2026-10-01 (#6 is now keyword-extract#2). **v1.2.0-beta** (2026-10-26, the CLI and the service read the same inputs) · **v1.3.0-beta** (2026-10-29, the two give the same results) · **Starting set of the pilot phase: v1.3.3-beta** (`b0e80ca`, 2026-11-04; immutable, with `images.json`; atrium-project#77) · **v1.3.4-beta** (11-06, the Galaxy entry point) · **v2.0.0-beta** (2026-11-28, `328da74`: record 2.0, layout from the record, atrium-project#84's decision 1; immutable, with `images.json`). Then **v2.0.1-beta** (12-02) and **v2.0.2-beta** (12-04). `test` = `3aa093d`: the research split (#59) and its docs commit, unreleased until 2.1.0-beta; `master` = `5b67e3a` (#59) catches up with the release pull request. `research` holds the annotation kit and takes the files `test` updated by name at each tag release. Hub workflows pinned to `0ba471d` (`v1`). Latest entry: 2026-12-09 (atrium-project#84 Q23: the job crate through every call; not pushed). **v1.1.0-beta** (2026-10-18, `9c126a5`) was published mutable, and its tag name was used once before, on 10-09. Immutable releases are on since 2026-10-19 (atrium-project#72): `v1.1.1-beta` is the first. TEITOK work is coordinated in [`plans/teitok_conformance_plan.md`](plans/teitok_conformance_plan.md)._
> _Per-issue detail: `digests/{id}.digest.md` · `plans/{id}.plan.md` · `issues/` exports (source of truth). The #6 saga (April→September) is condensed below; its full record moved with the issue to atrium-keyword-extract (`agent_dev_logs/digests/2.digest.md`). Cross-repo/hub history lives in `ufal/atrium-project/agent_dev_logs/DEVLOG.md` (deduplicated out of this file)._

## 2026-04-17
- **#6 Extract keywords via LLM (TEATER topics)** — Opened by K4TEL: a local LLM takes the document + topic thesaurus + JSON template and returns thesaurus terms linked to the text.

## 2026-04-19
- **#6** — Posted an LLM comparison table (Qwen 2.5, Mistral NeMo, …); commit `003c05b` drafts the solution + README "LLM Semantic Enrichment" section.

## 2026-04-22
- **#6** — Commit `c9759a7`: full implementation, switching Ollama → Hugging Face `transformers` with `lmformatenforcer` to guarantee Pydantic-schema JSON.

## 2026-04-23
- **#6** — Commit `7e851e3`: anti-hallucination fixes incl. an injected `"Nerelevantní (meta-text)"` category that survives context truncation; cross-model analysis.

## 2026-04-24
- **#6** — Commit `c109444` results: top performers Qwen 2.5 14b (AWQ) & Qwen 3 14b (phrase-level keywords); priority taxonomy (Documentation, Chronology, …).

## 2026-04-27
- **#6** — Commit `382b27e` adds 3 LLM result folders (MoE still has memory bugs); Gemini ranking (Tier 1 `gemma-4-31b`, `qwen-36-27b`); commit `89f3d82` disables Qwen 3 thinking-mode for constrained decoding + a meta-text keyword guard; commit `fafbb37` restructures the LLM pipeline (`llm_run.py` / `llm_utils.py` / `vocab_manager.py`), released **v0.10.0**.

## 2026-04-29
- **#6** — Commit `49f9b2b` results: Gemma 4 31B top tier (flawless meta-text discipline, phrase-level keywords); TODO MoE models + 100–500B dense/MoE runs on the 144 GB/200 GH node; feed the whole vocabulary when context allows.

## 2026-05-11
- **#7 Train domain-specific NameTag NER** — Opened by K4TEL: NameTag 3 for archaeology entities (à la ArchaeoBERT: PER/LOC/ART/CON/MAT/SPE); define flat vs nested NE types; annotate O-I-B data.

## 2026-05-13
- **#7** — 10 example sentences per NE type for a demo; ~10,000/type for actual BERT training.

## 2026-05-20
- **#6** — Commit `3e24876` (items 7 & 8): a `_write_abort_marker()` writes a `*.abort.json` sidecar instead of a silent abort after consecutive errors.

## 2026-05-25
- **#6** — Commit `733f8e4`: results for 8–70B models with rankings (+ a comparison chart); Qwen 3.6-27B settles in as production default.

## 2026-05-28
- **#7** — PERIOD and LOCATION to be merged with existing NameTag3 types; other ArchaeoBERT NEs transferred as-is.
- **#8 Add API service** — Opened by K4TEL (single-file entry point → NLP-enriched `teitok.xml`, all intermediate steps).
- **#9 TEITOK image-file dependence** — Opened by K4TEL (bbox calibration needs image width/height; prefer relative values; document a user-DPI alternative).
- **#10 Flexiconv-supported input options** — Opened by K4TEL (accept any flexiconv format, incl. CSV/XLSX, as raw text).

## 2026-05-29
- **#7** — motyc: Location should be merged (same thing); Period is probably a custom subcategory.

## 2026-06-12
- **#8** — Commit `3928c67`: a documented merged `run_pipeline` script (input = ordered text lines; output = teitok + keywords + LLM JSON).

## 2026-06-14
- **#8** — Commit `f295b5e` review: `num_keywords` is silently ignored (never reaches `run_pipeline.py`).

## 2026-06-15
- **#8** — Commits `d950e1d`/`48c8b85`: working API draft; flagged the missing `nlp-api` service in `docker-compose.gpu.yaml`; released **v0.12.0** (documented API tested via CLI).
- **#9** — Commit `8935d60`: post-factum TEITOK fixer + metadata-based bbox resolution; `api_util/teitok_alto.py` gets dependency-free PNG/JPEG/TIFF header readers; released **v0.13.0**; requested alignment with the flexiconv GUI.
- **#10** — Opus architecture plan confirmed (tabular CSV/XLSX → api_1–4 unchanged).

## 2026-06-16
- **#7** — Posted the CNEC 2.0 ↔ ATRIUM taxonomic alignment strategy (synthesize ArchaeoBERT domain types with NameTag 3 multitagset).
- **#10** — Commit `efbf8b8` (code not yet tested on real out-of-scope formats).

## 2026-06-17
- **#7** — Opus 4.8 Max validation of the CNEC↔ATRIUM mapping: NameTag 3 mechanics right, but use a **separate tagset** (multitagset output-masking keeps labels separate); entity-code mapping corrected.

## 2026-06-19
- **#7** — `nametag3-multilingual-260521` chosen as the base; Czech-only data + maybe some Dutch/British archaeology pages.

## 2026-06-20
- **#7** — stranak: do we need hierarchical tags? As a first learning step, would training an English-Archaeo NameTag from the ArchaeoBERT data make sense?

## 2026-06-21
- **#7** — Posted the refined NER roadmap ("decisions locked").
- **#8** — Commit `d952301`: added a `/rescale` API option + `</n>`→`</name>` fix in returned teitok.xml.
- **#11 NameTag3 multilingual base** — Opened by K4TEL: replace per-language NameTag3 model selection with the generalized multilingual model (links #7); not yet added to the API.

## 2026-06-22
- **#7** — Requested a LINDAT API model-list update (`ufal/nametag3#4`).
- **#8** — Current-state review: the FastAPI wrapper (`/enrich`, `/jobs` with a semaphore) makes the repo deployable.
- **#9** — TEITOK image-dependence audit; released **v0.15.0** with the handling implemented.
- **#10** — Current-state review.
- **#11** — Requested the API model-list update.

## 2026-06-23
- **#6** — Cluster node drivers updated to try bigger models; commit `4ef89fc`. The 235B/671B MoE run is next.

## 2026-06-24
- **#7** — `ufal/nametag3#4` resolved (to test); the multilingual LINDAT API tested fine (via #11).
- **#11** — Full model list available; commit `667b070` tested on synthetic samples (CNEC → ONTO tagset). Config switched to `nametag3-multilingual-onto-260521`; `CNEC_TO_ONTO_MAP` added to the summarization utility; `TestNameTagExplanationMapping` unit suite verifies native-ONTO + legacy-CNEC resolution. Later released in **v0.16.0** (with the paradata-template update + `agent_dev_logs/`).

## 2026-06-25
- **#7** — Posted Gemini DR 3.1's advanced methodological framework for the NameTag 3 archaeology-NER training routine. Immediate next step remains the Phase-0 pilot on Brandsen Dutch data — no training run yet.

## 2026-06-28
- **#10** — Tests + fixtures landed (`5f34f98`), resolving the coverage gap (stdlib readers, mocked conversion, lib→CLI fallback); per K4TEL the flexiconv path has **not been tested in practice** — the issue stays open until real conversion experiments run on live documents.

## 2026-07-12
- **#8** — Version single-sourcing landed (`8ab13e3`): `_read_tool_version()` reads `para_config.txt [tool] version` — no more hardcoded `0.11.0`; repo + `/info` at **v0.16.1** (licenses test per the hub template, dependency bumps; ruff pre-commit flipped to advisory). Digest reconciled against HEAD: the service now verified as a package (`service/api.py` + `enrichment.py` + `jobs.py` + `rescale.py`) with **all audit bugs fixed on HEAD**. Remaining: the `device` field in `/info`, the `nlp-api` NVIDIA reservation in `docker-compose.gpu.yaml`, and a real containerized deployment run.
- **#9** — Status corrected `Closed` → open/`Tocheck`: implementation shipped in v0.15.0, but the **XSD schema-conformance gate** at the end of `api_4_stats.sh` (Q1–Q2 milestone) and the **TEITOK-team confirmation on relative coordinates** are still pending.
- **#10** — Digest downgraded from "fully verified" per the 06-28 comment: test-covered only; stays open for real conversion experiments.
- Digests/plans refreshed across the repo; gap: **#11 still has no issue-log export** (re-run of the export tool needed).

## 2026-07-26: `atrium_document` Integration for nlp-enrich

**Action:** Implemented the paradata-pair accretion model (`atrium_document.py`) into the `nlp-enrich` pipeline.
**Details:**
- **Refactoring:** Extracted and centralized CoNLL-U parsing and ALTO bbox alignment in `teitok_alto.py` to prevent data drift between the TEITOK XML writer and the new accretion hook.
- **Reference Integrity:** Added stable `id="doc.nameN"` attributes to `<name>` tags in TEITOK XML to ensure the `entities[].teitok_ref` JSON field points to a dereferenceable element.
- **Hook Implementation:** Built `api_util/document_hook.py` to handle ONTO and CNEC tagset detection, mapping entities dynamically to the central FAIR JSON schema and capturing union bounding boxes.
- **Process Orchestration:** Wired `--document-json-dir` through `api_4_stats.sh` and `summarize_nt_udp.py`, reading paradata state via `.state_*.json` to extract `run_id` and `license_detail` across subprocess boundaries.
- **Design Gap Addressed:** `lines[]` contribution is strictly gated behind an `--include-lines` opt-in flag. Because `nlp-enrich` processes raw ALTO coordinates without visibility into `alto-postprocess`'s 1-based layout reordering, a naive `merge_block("lines")` would risk silent duplicate rows and misalignment.
**Status:** Feature complete. Test suite and orchestration verified.

## 2026-07-27

* **#18** — Added a draft of Label Studio to the repo alongside data samples converted by scripts into import-friendly formats.

## 2026-07-30

* **#18** — Posted a screenshot of a local Label Studio run. Provided a GPT DeepResearch summary comparing tools:
INCEpTION remains the best fit for collaborative document curation and multi-user workflows, while Label Studio is
stronger for fast bulk ingestion and general-purpose labeling.

## 2026-08-01

* **#18** — Shared a Gemini Pro 3.1E Deep Research summary evaluating INCEpTION (top for curation), Label Studio
(top for bulk ingestion), Argilla (developer-centric/API-first), and Doccano (lightweight Docker). Posted screenshots
of the Doccano and Argilla interfaces.
* **#8** — Closed. The API service (`/enrich`, `/jobs`) has been deployable and documented since June; nothing further blocked it.

## 2026-08-02

* **#28 Implement TEITOK XSD Schema-Conformance Gate** — Opened by K4TEL: `atrium-translator` validates its output
against the AMCR XSD, but `nlp-enrich` has no equivalent gate for generated TEITOK XML; a strict schema check must
land at the end of `api_4_stats.sh` so malformed XML is caught before it reaches downstream visualizers, search
indexes, or the LINDAT release.

## 2026-08-02 – 2026-08-19 (version history reconstructed from `CONTRIBUTING.md`'s changelog table)

* The commits tagged **v0.17.0** through **v0.18.3** are **no longer reachable from `test`/`master`** — the same
dangling-tag pattern seen elsewhere in the ecosystem this window (a session-container loss, not real data loss: the
underlying files — `atrium_document.py`, `api_util/document_hook.py` — are present and correct on current `test`).
The repo's own `CONTRIBUTING.md` changelog is the only surviving record of what shipped, and is trustworthy because
it's prose written at release time, not a commit-graph artifact:
  - **v0.17.0** — OpenAPI-standards draft; `agent-skill` branch service aligned with `test`'s API design.
  - **v0.18.0** — `atrium_document` JSON input/output integration (draft); Dockerfile fix; paradata template refresh.
  - **v0.18.1** — Major GHA workflow update, reusable references pinned to the hub's `@v1` tag; annotator LabelStudio
imports drafted.
  - **v0.18.2** — `atrium_document` refined and tested against the draft schema **on the CLI path only**
(`run_pipeline.py --document-json[-out]`, bridged onto the `stats` stage). The API path was **not** covered — `/enrich`
shelled out to `run_pipeline.py` without either flag (tracked as hub #10 finding **J3**).
  - **v0.18.3** — **#28 lands**: TEITOK XML validated against its XSD (`api_util/validate_teitok_xml.py` + a new
`teitok-schema` workflow). **J3 fixed** — `/enrich` now accepts/returns a `document_json` part, giving the API path
the same coverage as the CLI. `atrium_document.py` re-vendored so `DocumentRecord` inherits `doc_id` from the baseline
instead of overwriting it; `canonical_doc_id()` adopted uniformly across `build_manifest_row.py`, `summarize_nt_udp.py`,
`teitok_alto.py`, `teitok_read.py`, `run_pipeline.py`; `entities[].type_cnec: null` fixed.
  - **v0.19.0** (08-19) — **AMCR + TEATER controlled-vocabulary harvest and build** for #6: new `vocab_sources.py`
(OAI-PMH harvest, network disabled at parse time) and `vocab_build.py` (`--from-flat --check` proves the artifact
reproduces from committed flat files alone), on a new monthly `vocab-refresh.yml` (the pipeline's usual runners can't
reach `api.aiscr.cz`). Fixed the nightly suite silently reporting success on zero collected tests (it ran
`pytest -m slow` against a repo with no slow-marked tests, tolerating exit 5).

## 2026-09-03 – 2026-09-06: Issue #6 — the vocabulary becomes decided, then becomes code

*(Full 13-phase record: `digests/6.digest.md`, 808 lines. This is the condensed version.)*

* **The blocking question, reprised.** @david-spacil's 11-Aug question — "which vocabulary are we actually mapping
to?" — turned out to matter more than a naming issue: `teater_nested_vocab.json` was 100% AMCR, and `Other`'s
exclusion silently dropped 228 terms that had a proper TEATER home. @motyc's 26–27 Aug governance rulings settled the
frame ("apply the vocabularies, don't reorganize them"; exclude only on evidence, not anticipation) and this window
is where every ruling became code.
* **03 Sep** — `a5e3c8a` lands scope exclusions (7 technical AMCR lists dropped, `Documentation` facet dissolved),
dedup-before-exclusion (recovers `olej`/`vodní pramen`/`úřední písemnost`), a new `data_samples/taxonomy_overrides.json`
for per-term overrides, and `teater_category_ids` attached to LLM output. Left a several-hour gap where the config and
the vocabulary artifacts disagreed (nothing failed — the stale artifact just won silently); closed same day by
`d4c46b2`/`aaff278`/`655043e`, which also add `vocab_review.py` (collision/composite/exclusion-impact sheets) and a
new `vocab-drift.yml` CI gate that already caught the gap on its first run.
* **04 Sep** — `0ad8ae2` lands the real evidence corpus (issue #19's 16 documents, 2172 lines) and `corpus_review.py`.
Caught and fixed a real bug the same day: casefolded matching credited the country "Malta" with 7 occurrences that
were actually the mortar material `malta` — exactly the failure mode the geographic guardrail exists to prevent,
inverted onto the evidence meant to justify relaxing it. **v0.20.0** ships: ten `_settings` config keys make every
vocabulary decision an edit instead of a code change; `validate_settings()` refuses silent no-ops; a new
`--specificity` report finds 44% of the whole vocabulary is intra-facet broader/narrower pairs (`třetihory` scores
zero against gold `paleogén` under exact match) — the largest open question for the still-unwritten evaluation rubric.
@motyc and @david-spacil rule the two outstanding exclusion questions same day: reinstate both TEATER branch groups,
relaxing the geographic guardrail **in the same change** for the one group that needs it. Reinstatement: 2,074 →
4,718 terms; the build gate now reads the actual prompt text `llm_run.py` renders (not a grep for a sentence) and
fails on a config/prompt mismatch.
* **05–06 Sep** — The system prompt moves out of Python into `prompts/system_prompt.txt` as flag-selected blocks,
byte-for-byte pinned against the old literals so no refactor can silently change what a model receives. Grouping
(`facet_sub`/`facet`/`flat`) becomes an ablation flag. Two real defects caught by re-auditing the reviewers' own
questions against the tree: the vocabulary-block extraction had shipped "half-landed" (two implementations, tests
only compared one against itself) and the token-budget sheet was under-reporting cost by not billing ~120 group-header
lines. Both fixed same day. **v0.20.1** ships (09-06): vocab updated, prompt fully config-driven.
* **State (09-07):** the vocabulary half of #6 has nothing open in it; the reinstatement is shipped but the
evaluation-corpus evidence sheets predate it and can't be refreshed in this environment (the real corpus isn't
checked out here). The one open ruling left is @david-spacil's on facet placement (A1); the evaluation rubric itself
(D1) is still unwritten and got harder as the vocabulary doubled.

## 2026-09-07

* **State**: 7 open issues (#6, #7, #9, #10, #18, #19, #28); #8 and #11 closed. `test` and `master` both at `8dac20e`
(**v0.20.1**). All seven hub reusable-workflow references confirmed pinned to `@v1` (not `@test`). #7 (NER training —
design locked, no training run yet) and #9/#10/#18/#19 are unchanged since their last digest refresh in early
August; #6 is the active thread, blocked only on the D1 evaluation rubric and a live corpus refresh.

## 2026-09-08 – 2026-09-17 (from the `CONTRIBUTING.md` changelog and commit subjects)

* Ecosystem-standard work landed without new issue threads here: SKOS vocabulary standard, RO-Crate standard,
backing-service URLs (`UDPIPE_URL`/`NAMETAG_URL` attachable), env/logging/port-8000 standards, `flexiconv` pin moved to
the `v0.3.10` tag (`843a7ab`, atrium-project#62).
* **#35** — closed (09-16): the single-replica constraint on `/jobs` is surfaced in every `/jobs` 404 and a boot-time
log line — **v0.20.2**. **v0.20.3** fixes the release gate (distro security patches in the `Dockerfile`).

## 2026-09-23: TEITOK / flexi* conformance audit (#9, #10, #28)

* **Scope.** Checked whether the TEITOK XML generated by the CLI (`api_4_stats.sh`) and the service (`/enrich`,
`/rescale`) still fits current TEITOK conventions, taken from the TEITOK author's own code (flexiconv `v0.3.10`,
flexipipe `73188c5`, xmltokenizer `4b05623`, flexicorp `61f6543`, teitok-tools `2968265` — there is no published TEITOK
schema), and re-audited the #9/#10/#28 plans against `test`. Findings were reproduced in a scratch environment; the
repo was not modified by the audit itself.
* **Writer (`teitok_alto.py`)** — spacing lives only in `join="right"` (upstream readers use inter-token whitespace:
0/7 `SpaceAfter=No` survive a flexiconv round-trip); MWTs are split (`abych` → `aby` + `bych`); the CNEC-only NER map
turns every OntoNotes entity (the default model since #11) into `type="MISC" cnec="PERSON"`; bboxes are shifted by
the PrintSpace origin while `<surface>` declares the full page; `lang="cs"`, `MarginTextZone-P`, non-TEITOK ids, no
`ord`; committed `data_samples/TEITOK/` predate the current writer.
* **Tools** — `fix_teitok_bboxes.py` crashes on every file; `flexiconv_convert.py` calls a non-existent
`flexiconv.convert()` (always CLI), lets flexiconv `pip install` extras at runtime and collides on shared stems;
flexiconv output has no `<s>` in any format, so `teitok_read` yields **zero rows** for keywords/LLM; flexiconv writes
into the directory the stage-4 XSD gate validates.
* **Gate (#28)** — landed in v0.18.3 as designed in practice (lxml, not xmllint); circular by construction (XSD
derived from the writer), so it passes the defects above.
* **Decisions (user):** page-origin bboxes by default + `BBOX_ORIGIN=printspace` opt-in; reader fallback for flexiconv
output now, xmltokenizer annotation later; TEITOK-native ids (`w-N`, `s-N`, `n-N`, `facs-N`, …) with the
`teitok_ref`/`teitok_surface` contract migrated; dev logs first.
* **Dev logs refreshed:** `digests/`+`plans/` for #9, #10 (an unrelated llm-enrich plan appended to `plans/10.plan.md`
removed), #28; new [`plans/teitok_conformance_plan.md`](plans/teitok_conformance_plan.md) (Stages 1–6, file lists, verification).
Status notes added to `atrium-llm-enrich` #10/#13 and `atrium-project` #13 logs.

## 2026-09-23: TEITOK format 2 + flexiconv path implemented (#9, #10, #28; branch `claude/inspiring-cerf-2gdtd1`, local)

* **Stage 1 on `test`**: the maintainer took the refreshed dev logs (`bd62317`, `f82f922`; the umbrella plan moved to
`plans/`). Stages 2–5 were then implemented on the branch. It is local and not pushed; every file is delivered in
full for review.
* **Writer = TEITOK format 2** (`api_util/teitok_alto.py`, stamped `version="teitok-2"`):
  * text-faithful inline spacing (entity trailing space inside `</name>`), with `join="right"` kept;
  * MWT as `<tok>abych<dtok/>…</tok>`, aligned to ALTO on surface forms;
  * ids assigned once in `parse_and_align_conllu()`: `w-N`/`w-N.K`/`s-N`/`n-N`/`facs-P`/`pb-P`/`lb-P.L`/`b-P.K`/`fig-P.K`,
    plus `ord` and `head` → id;
  * `<name type sameAs onto|cnec|archaeo>` via the new `api_util/ner_types.py`;
  * page-origin bboxes by default, with `BBOX_ORIGIN=printspace` giving a self-consistent PrintSpace surface and
    clamping;
  * `lang` from ALTO → UDPipe model → omitted;
  * `<div type="TextBlock" subtype>`, `notesStmt` orgfile, `change@type` phases.
  * The XSD moved with it and still accepts format 1. Samples and fixtures are regenerated, and a test fails when
    they drift from the writer. The new `tests/test_teitok_conformance.py` lane runs, with a flexiconv round-trip, in
    `teitok-schema.yml`.
* **Hook**: `teitok_ref` = `n-N`, `teitok_surface` = `facs-P` (only for ALTO pages); entity surface with real spacing;
  character offsets over surface tokens; types from `ner_types`.
* **Stats stage**:
  * `summarize_nt_udp.py` forwards `--dpi/--alto-dpi` in per-document mode (they were dropped);
  * new `--bbox-origin`/`--model-udpipe`/`--model-nametag` flags, because `MODEL_NAMETAG` never reached the
    header — the config is sourced, not exported;
  * the dead pre-merge writer call is removed;
  * `REGENERATE_TEITOK`, and the XSD gate excludes `TEITOK_FLEXICONV_DIR`.
* **flexiconv path (#10)**:
  * `flexiconv_convert.py` on the real `flexiconv.api.run_convert` API, CLI with `--no-auto-install`, same-stem
    naming, resume/force;
  * extras pinned; `xml hocr` routed; own output directory; paradata; `--profile core` gate;
  * `teitok_read.py` (the canonical copy) reads `<lb/>` lines / text blocks when there is no `<s>`;
  * reference run: every flexiconv example gives rows and YAKE keywords (before: 0 rows).
* **Tools**: `fix_teitok_bboxes.py` works again and has tests; `test_cli_orchestration.py` is now collected.
* **Docs**: README TEITOK / coordinate / flexiconv sections, config block, `service/README.md`, `CONTRIBUTING.md`,
`schemas/teitok/README.md`, dev logs #9/#10/#28 and the umbrella plan's progress table.
* **Suite**: `pytest -m "not slow"` 1007 passed, 7 environment-only skips; ruff clean. No version bump (maintainer's call;
suggested: minor, "TEITOK format 2" + `REGENERATE_TEITOK` note).
* **End-to-end**: `api_4_stats.sh` on a scratch copy of `data_samples/` (UDP + NE + ALTO, one flexiconv file under
`TEITOK/flexiconv/`) exits 0. The XSD gate validates exactly the three writer files. OntoNotes entities come out as
`type="LOC" onto="GPE"` and `type="PER" onto="PERSON"`.
* **Follow-up found (not fixed here)**: the committed samples disagree on the NER model. `data_samples/NE/*.tsv` carry
**OntoNotes** tags (GPE/PERSON/DATE, the #11 default), but `data_samples/UDP_NE/*.conllu` and `*.csv` still carry
**CNEC** tags (gu/P/ty, the model `data_samples/paradata` records). So re-running stage 4 on the samples yields
different entities than the committed `UDP_NE`. The TEITOK samples follow `UDP_NE`, i.e. CNEC (consistent with
their paradata). Refreshing `UDP_NE/` + `summary_ne_counts.csv` + the TEITOK samples from `NE/` is a separate
sample refresh.

## 2026-09-24: Round 3 — #9/#10 close-out and the annotated flexiconv path (branch `claude/inspiring-cerf-2gdtd1`, local)

* **On `test` since 2026-09-23**: Stages 2–5 (nlp `67751ef`/`701b02c`, llm `f62921c`, hub `4d6ea10`), plus the six issue
comments. CI is green. `teitok-schema.yml` ran the conformance lane and the pinned-flexiconv round trip (run
35896731559), which meets #28's close criterion. The hub E2E (`SAVE_TEITOK=true`, `--teitok-dir`) is green. It runs the *published* image
`ghcr.io/ufal/atrium-nlp-enrich:${image-tag || latest}`, and `:latest` moves only on a version tag, so push and
schedule runs still test v0.20.3 (format 1). The first format-2 E2E run is a `workflow_dispatch` with
`image-tag=test` (user), or any run after v0.21.0 is tagged.
* **Found on alto-postprocess `test` (`103e30a`, #31)**: `--method text-lines` reads any text-bearing input (PDF, DOCX,
TXT, PAGE XML, hOCR, TEI/TEITOK, …) into `DOC_LINE_CATEG/<doc>.csv`, which is this repo's stage-1 input. So
converted documents can reach UDPipe/NameTag through alto-postprocess, but without layout. That shaped Stage 6 below:
the flexiconv file becomes the *layout source*, matched by `canonical_doc_id`, and a table with the same `doc_id` wins
at stage 1.
* **#9, tier-1 evidence**: `data_samples/pages/CTX000000001-1.png` is 827×1170 (half the ALTO page), 671 bytes, and
draws the ALTO boxes at half scale. `tests/test_teitok_integraion.py` is renamed `tests/test_teitok_integration.py`,
and its vacuous 1×1-PNG test is replaced by one that pins the surface `827×1170`, the block `110 80 710 140` and page 2
at tier 3. README has a worked example. #9 is ready to close.
* **#10, close-out tool**: `api_util/flexiconv_report.py DIR [--inputs DOCS]` prints the "Checking a real collection"
table: input/format, pages, rows, tokens, elements with bbox, and the `--profile core` verdict. It also lists
unconverted inputs, exits 0/1, and has tests.
* **Stage 6 — `FLEXICONV_ANNOTATE`** (opt-in; its own issue still to be opened). The design is this repo's stages, not
xmltokenizer/flexipipe: one writer, one id scheme, no new dependency, offline CI.
  * New `api_util/teitok_layout.py` reads a flexiconv TEITOK into `_parse_alto()`'s five structures:
    * pages from `<pb facs>`, sized by hOCR `pb@bbox` or `<surface lrx lry>`;
    * lines from `<lb bbox>`;
    * strings from `<tok bbox>`, or from block words without coordinates;
    * blocks with the element name as `subtype`;
    * converter/orgfile meta.
    * Its character stream equals `teitok_read`'s rows, and a test pins that invariant.
  * `teitok_alto.py`:
    * `_parse_alto` hands TEI roots to it;
    * alignment tolerates strings without coordinates (`has_coords`);
    * `<graphic url>`/`<pb facs>` keep the source's image names;
    * a page image is also found by that name, and an image without a page size sets the surface at scale 1;
    * the header names flexiconv (`<change who="flexiconv" type="converted">`, `<application ident="flexiconv">`)
      and the original document.
  * `build_manifest_row.py` reads `*.teitok.xml` (`--doc-id-only`). `api_1_manifest.sh` adds
    `TEITOK_FLEXICONV_DIR` when `FLEXICONV_ANNOTATE=true`; tables win, empty conversions are skipped, and it avoids
    bash-4 associative arrays.
  * `summarize_nt_udp.layout_source()` (ALTO, else the converted file) serves both the writer and the hook, via
    `--flexiconv-dir`, which `api_4_stats.sh` passes. `run_pipeline.py --with-flexiconv` runs `api_flexiconv.sh`
    first and exports `FLEXICONV_ANNOTATE=true` (`config_api.txt`: `${FLEXICONV_ANNOTATE:-false}`).
  * Evidence:
    * tests in `tests/test_teitok_layout.py` (18) and `tests/test_flexiconv_annotate.py` (24), with hand-written
      NER-merged CoNLL-U for the committed conversions in `tests/fixtures/teitok/flexiconv/annotated/`;
    * an offline `api_1_manifest.sh` → `api_4_stats.sh` run on PAGE XML / hOCR / txt: 3/3 pass the stage-4 XSD gate
      and the core profile;
    * the document records validate against the schema, with entity bboxes from flexiconv (`Praze` `620 100 820 150`),
      `teitok_ref`s that resolve, and `teitok_surface` `facs-1`;
    * flexiconv v0.3.10 reads every output back.
    * The live UDPipe/NameTag run needs LINDAT (user).
* **Docs/CI**: README (annotated path, tier-1 example, report tool), `config_api.txt`, `CONTRIBUTING.md` (flag + the
two layout sources), `schemas/teitok/README.md` (emitter table), `api_flexiconv.sh` header, and a new
`teitok-schema.yml` step plus path filters. Dev logs: #9 and #28 ready to close, #10 with close-out tool and D done,
umbrella plan §0 and §7 (roadmap).
* **Release prep** (separate commit): v0.21.0 in `CITATION.cff`, `para_config.txt`, and the `CONTRIBUTING.md` row
with the migration note (`REGENERATE_TEITOK=true`; TEITOK-local record ids). Tagging is the maintainer's call.
* **Fixed on the way — `REGENERATE_TEITOK` could not be switched on for one run.** `config_api.txt` assigned it bare,
so `REGENERATE_TEITOK=true bash api_4_stats.sh` was overwritten by `source` and silently kept the old files; only a
config edit worked. It is now `"${REGENERATE_TEITOK:-false}"`, like `FLEXICONV_ANNOTATE`, and a test sources the
config with and without each knob set.
* **Sample refresh, verified, not committed.** In a scratch worktree, a stand-in api_3_nt paradata record naming the
OntoNotes model (`data_samples/NE` already carries its tags) was used. Then
`rm -rf data_samples/UDP_NE/CTX00000000{1,2,3}` and `REGENERATE_TEITOK=true bash api_4_stats.sh` gave OntoNotes
entities in `UDP_NE`/`TEITOK`, and the full suite stayed green (1053 passed). The committed-sample test now reads the
model from the *newest* paradata record. The real refresh needs a genuine NameTag run (LINDAT), so it is a user
action: provenance is not fabricated here.
* **Roadmap found on the way**: `# page_break = true` has three consumers and no producer. So table inputs without
layout lose their pages before UDPipe, and their TEITOK has one `<pb>`. That is an R4 item (umbrella plan §7).

## 2026-09-24: v0.21.0 released; #9/#28 closed; #38 opened; round-4 audit (TEITOK / flexi*)

* **Landed and released.** Round 3 reached `test` as `8a1ded3` + `ecdac10` (the annotated CoNLL-U fixtures and the
tier-1 page image came in the second commit, which is why `teitok-schema.yml` was red on `8a1ded3` and green on
`ecdac10`, runs 35974285161/35974294357). **v0.21.0** is tagged at `ecdac10` and its image published, so `:latest`
now writes TEITOK format 2. The hub E2E has not run since (its last run was on 2026-09-23), so the first E2E on
format 2 is still to come. _(It ran later the same day, after the push: run 35990199050, green — see the next entry.)_
* **Issues.** #9 and #28 closed; their exports left `issues/` in `3654e73`, and their digest+plan pairs are removed as
for #35 (leftovers carried to #38 and the umbrella plan §7). **#38 "Annotate flexiconv-converted documents
(FLEXICONV_ANNOTATE)"** opened as #10's action D: `digests/38.digest.md` ·
`plans/38.plan.md`. #10 stays open for its real-document report.
* **Round-4 audit.** Same upstream heads as on 2026-09-23 (teitok.org, the TEI wiki and RIDE are blocked by the
egress policy, so the TEITOK author's code stays the reference). Format 2 conforms upstream except for four details
(split punctuation keeps a box, page size not on `pb@bbox`, TEITOK-project naming, `xpos` vs `pos`). Found:
  * ▶ UDPipe **chunk starts are written as pages** (`call_udpipe.py:117-118`) and read as pages by NameTag, the
    summary and the writer: CTX000000002 has 4 pages but one NE file and `page_id` 1 everywhere; a mid-page chunk start
    adds a phantom `<pb>` to an ALTO document. #38's "`# page_break` has no producer" was wrong.
  * ▶ **A sentence crossing a page stays on its first page** — already in the released sample (CTX000000002, page 4's
    first line is `lb-3.3` under `<pb n="3">`).
  * converted-document identity differs between stages 1 and 4; the gate runs the XSD only; `<pb facs>` is invented
    without an image; flexiconv failures are logged as `skip`; the service never has layout and mislabels gate failures;
    `/rescale`/`fix_teitok_bboxes.py` are single-surface and unclamped; `BBOX_ORIGIN` is not overridable per run.
  * Readers elsewhere: llm-enrich enriches **zero lines** from `.teitok.xml` (quality forced to 0.0) and its GPU path —
    like this repo's `llm_utils.py` copy — calls the line filter with 6 of 7 arguments; `teitok_read` never resets line
    numbers at `<pb>`; alto-postprocess renumbers TEITOK pages.
  * Upstream bugs to report: flexipipe misreads heads with document-global ids; flexiconv ignores `<dtok>`; flexicorp's
    regexes never match.
* **Decisions (user):** layout-first pages (`<pb/>` may sit inside `<s>`; chunk starts stop being pages; the stamp stays
`teitok-2`); `/enrich` accepts a flexiconv `.teitok.xml` and an optional ALTO file, image stays GPL-free; #9/#28 pairs
removed; the hub's misfiled `13.*` pair rewritten for the CAA paper.
* **Dev logs refreshed:** new #38 pair; #10 pair; umbrella plan (progress, round-4 re-check U1–U4, findings R4-1…R4-10,
decisions 5–7, Stage 7, roadmap). The work itself is Stage 7 of the umbrella plan.
* **Stage 7 implemented (same day; delivered as files, then pushed as `8003051`).** Pages come from the layout: stage 1 writes
`<doc>.rows.tsv`, stage 2 keeps it next to the CoNLL-U, `api_util/page_rows.py` places tokens by UDPipe's line-end
marks; chunk starts are `# chunk_start = K`; the writer puts `<pb/>` inside `<s>`/`<name>` where a page changes (released
CTX000000002 now has `pb-4` before `lb-4.1` "Soubor"), `pb@facs` only with a surface, `pb@n` labels, `pb@bbox`, no box on
split-off punctuation; `api_util/doc_identity.py` (one converted-file identity rule for stages 1 and 4); the stage-4
gate's default profile `contract` (unique ids, resolvable refs, page rules) exits 5; `api_flexiconv.sh` exits 3/1;
`/enrich`/`/jobs` accept a converted `.teitok.xml` or a table + `alto`; `/rescale` and `fix_teitok_bboxes.py` are
page-aware and clamped; the LLM line filter treats a missing quality score as unknown. Samples regenerated (rows files,
NE re-split by page). Fast suite 1123 passed. Migration note in `CONTRIBUTING.md` (Unreleased; suggested v0.22.0).
Same round in llm-enrich (re-vendor, filter, `xml_to_md`), alto-postprocess (`read_tei`) and the hub (`assert_teitok`,
docs). The user applied the #9/#28 pair removal on `test` (`787b683`).


## 2026-09-24 (later): round 4 on `test`; round 5 — format docs, writer warnings, dev logs

* **Pushed.** Round 4 is `8003051` on `test` and `master` (all CI green; TEITOK Schema Contract 35989955130). The same
change set landed in llm-enrich (`951db5e`), alto-postprocess (`fb72526`) and the hub (`eec0682`, which `v1` now
points at). The hub's E2E pipeline smoke ran on it: run 35990199050, green, the first run on format 2 with the strict
`assert_teitok` (CTX000000003, 1/1 references resolved); the digital-born smoke (35990199010) is green too. Not
released yet: v0.22.0 is suggested in `CONTRIBUTING.md`.
* **Round 5 (research + docs; one small code change).**
  * `api_util/teitok_alto.py`: `_build_page_scale_map` warns on stderr, once per document, when `INPUT_PAGES_DIR` has
    no image for a page, when an image's pixel size cannot be read, and when non-pixel ALTO units stay unscaled. Output
    unchanged (samples byte-identical); new tests in `tests/test_teitok_preservation.py`; fast suite 1128 passed.
  * `README.md` § "TEITOK XML": the standards the format builds on, how a file is composed from the line table,
    UDPipe, NameTag and the layout, the tools that write or read TEITOK (with licences), and 14 pitfalls — each a
    valid file that is wrong for its purpose (page-image names, ALTO units, print-space origin, stale files, page
    numbering by ALTO order, …). `schemas/teitok/README.md` links them; `CONTRIBUTING.md` Unreleased row updated.
  * Findings recorded in the umbrella plan (§3, round 5): alto-postprocess's ALTO splitter reads ALTO v3 only; the
    writer numbers pages by their order in the ALTO file while alto-postprocess keys pages by `PHYSICAL_IMG_NR`; only
    ALTO (and flexiconv's PAGE XML/hOCR conversions) bring boxes into TEITOK.
  * Dev logs: #6 (releases since 09-06, milestone), #7 (mapping ready in `ner_types.py`), #10 and #38 (pushed, E2E
    green, two #38 boxes can be ticked), #11 (cross-reference to #19), **#19 ready to close**, #18 (`annotation/` on
    `test`, the 08-01 tool comparison), the umbrella plan. Milestones relabelled on 2026-09-08 are now in every pair.

## 2026-09-26: AMČR baseline (atrium-project#67) — every digest+plan pair refreshed

* **What arrived (motyc, 2026-09-26):** [atrium-project#67](https://github.com/ufal/atrium-project/issues/67), AMČR's
  bucket for every open issue — close #10 and #38 (delivered, and kept off the production chain), #19 already closed
  (*"we stay with the OntoNotes model"*), defer #6, #7, #18 — plus #10 16:25 (close with or without the report) and #38
  16:26 (`/enrich` with a table and its ALTO is the line-table input AMČR will send, Trash and Empty lines left out).
  #67 also asks for a nlp-enrich **`keywords` block** (R5) and **nlp-enrich without its `llm` stage and vocabulary
  code** (R7). **Adopted by ÚFAL as binding.**
* **Also on the threads:** #38 — K4TEL 2026-09-25 05:34 (round 4 on `test`, writer warnings, README § TEITOK XML),
  11:43 (re-vendor `d300d24`; Pitfall 14 for Tesseract ALTO) and 2026-09-26 08:05 (*verification complete*: the live
  flexiconv → UDPipe → NameTag → TEITOK run and service parity — #38's G done); #10 — K4TEL 2026-09-25 05:35. #19 —
  K4TEL's 2026-09-25 close-out (the `NER_onto_VS_cnec.zip` evidence; OntoNotes labels as `@onto` in TEITOK format 2);
  closed 2026-09-26, its log removed (`40c48f0`).
* **Dev logs:**
  * `10.*`, `38.*` 🔒 **close-out** — #10's report gate optional; #38's G marked done; AMČR's line-table contract
    recorded (the NER path does no category filtering itself, so Trash/Empty filtering is AMČR's).
  * `6.*`, `7.*`, `18.*` ⏸️ **defer** — with the #67 R7 re-framing: #6's LLM half becomes llm-enrich's and its
    vocabulary one hub artifact (§7's mirror superseded); #7's and #18's LLM pre-annotation go through llm-enrich's
    engine.
  * `plans/teitok_conformance_plan.md` — **Stage 8** (TEITOK layout from the record's `lines[].bbox` +
    `pages[].canvas`, for born-digital documents; llm-enrich#10 §12 W5) and **Stage 9** (the `keywords` block, #67 R5);
    Decision 2's xmltokenizer path and the roadmap's flexipipe/xmltokenizer item marked off the production chain.
* **Pairs to remove** (issues closed): `11.*` (06-28), `19.*` (2026-09-26).

  **Not pushed: files delivered in chat.**

## 2026-09-30 (after the meeting): keywords leave for `ufal/atrium-keyword-extractor` (#40)

* **What arrived:** the meeting with AMČR gave both keyword kinds a repository of their own (the report's §2.2 row
  `keyword-extractor` · `/extract_keywords`); K4TEL opened #40 at 13:50: nlp-enrich keeps only the LINDAT calls.
  This supersedes #67's *"Statistical keywords belong to nlp-enrich"* (09-30 06:56) and #73's owner line.
* **Dev logs:**
  * `40.*` 🆕 — the repository seeded with the history of both sources (llm-enrich's copy is the base for the three
    diverged files: `llm_utils.py` 404 diff lines, `vocab_build.py` 43, `llm_run.py` 11); one service,
    `/extract_keywords` (`kind=statistical|controlled|both`, KeyBERT default); the `keywords` block and the successor
    of the `llm-enrich` program; the vocabulary as a release asset; nlp-enrich 0.23.0 (keyword parameters deprecated)
    then 1.0.0 (removed; CPU-only image).
  * `6.*` 🔄 status: the code moves with #40; still deferred.
  * `7.*`, `18.*` 🧭 banners: custom NER stays here (served through NameTag); the LLM pre-annotation uses
    keyword-extractor's engine.
  * `plans/teitok_conformance_plan.md` — Stage 9 (nlp-enrich writes `keywords`) marked superseded; the projection
    reads the block via `/project_record` after keyword-extractor.
* **Found:** the default keyword method differs between the CLI (`keywords.py:80`, `yake`) and the service
  (`service/api.py:97`, `keybert`); the base image installs `yake`, `keybert`, `sentence-transformers`
  (`requirements.txt:7-9`), which is what makes it a torch image.

  **Not pushed: files delivered in chat.**

## 2026-09-30 — atrium-project#72 round 1: the production image declared; review tools off the images
* `.github/production-image.json` (the `api` target: the service, `run_pipeline.py`, the `api_*.sh` scripts and the
  `api_util/*.py` they run; the keyword/LLM files as `moving` rows until #40 takes them out), checked by the hub's
  `tools/ci/image_closure.py`.
* `.dockerignore` keeps `corpus_review.py` and `vocab_review.py` out of the images (unreached by every entrypoint);
  README notes they run from a checkout. `docker.yml` names `api` as the production target.
* Revendored the three declared-rename files. Tag draft: `v0.23.0`. **Not pushed: files delivered in chat.**

## 2026-10-05 — README: where the LLM stage went
* "Where things went" said the LLM controlled-vocabulary stage was in atrium-digital-convert, "moving into
  keyword-extract next". digital-convert removed it in its v1.1.0-beta, so the row now names
  atrium-keyword-extract (the code arrives with atrium-keyword-extract#2; until then it is at
  atrium-digital-convert `v1.0.0-beta`). Born-digital conversion was never in this repository, so the row no longer
  names it. Part of the hub's 2026-10-05 alignment sweep.

  Files delivered in chat; pushed by the maintainer as `a7828c5`.

## 2026-10-05 (evening) — DEVLOG commit line; W5 has no issue
* The README entry names its commit (`a7828c5`).
* atrium-digital-convert#4 W5 belongs to this repository and has no issue here yet: TEITOK from `pages[].canvas` and
  `lines[].bbox`, for records without ALTO.

  Files delivered in chat; pushed as `0a84655`.

## 2026-10-07 (evening) — #18: the annotation kit's housekeeping
* `annotation/achaeo_labels.xml` is now `archaeo_labels.xml`, the name the README tells annotators to paste. The
  README's contents table lists every file (the doccano pair, `archaeo_labels.json`, `data_samples_converted/`) and
  says the tool is still undecided (#18). Its Command 3 now joins the two page chunks first, which is what makes
  `data_samples_converted/import_tsv.json`; the old command, on `-1.tsv` alone, made a different file.
* `tests/test_annotation_kit.py` (9 tests): the table names exactly the files of the directory; the six types,
  hotkeys and colours agree in the XML, the doccano JSON, `GUIDELINES.md` and `api_util/ner_types.py`; each converted
  sample is made of Label Studio tasks whose spans slice their own text; Commands 2 and 3 reproduce
  `import_preannot.json` and `import_tsv.json`. The three drifts it exists for (the file name, a hotkey, a table row)
  each fail it.
* Not changed: `import_tsv_onto.json` is a byte-identical copy of `import_tsv.json`; the tool decision.
* **Checks:** fast lane 941 passed, 9 skipped; ruff check and format clean.
* **Dev logs:** the pairs of #7 and #18 refreshed.

  Files delivered in chat; pushed as `283fed9`.

## 2026-10-08 — Digest and plan for the two new issues (#41, #42)
* **#41** (a LINDAT timeout or outage is reported as an empty run): the chain read on `86b0277`, from the clients'
  exit 1 through the stage scripts and `run_pipeline.py` to the 502 "empty run"; the plan gives the clients exit
  codes 3 (no answer) and 4 (timeout), passes them through the stage scripts, and maps them to a 502 naming the
  service and a 504 `limit_exceeded` (`lindat_timeout_s`). No shared-module change.
* **#42** (W5, TEITOK from a born-digital record): the 2026-10-05 note above now has its issue. The plan carries out
  Stage 8 of `plans/teitok_conformance_plan.md` with today's code references: an adapter returning
  `_parse_alto()`'s shape from `pages[].canvas` and `lines[].bbox`, the record as the third layout source,
  `layout_source: "record"`, `pt` in `bbox_scale`.
* **Dev logs:** `digests/41.digest.md`, `plans/41.plan.md`, `digests/42.digest.md`, `plans/42.plan.md`.

  Files delivered in chat; pushed as `e84bc82`.

## 2026-10-09 — #41: a LINDAT failure has its own code and reason; the projection reads `keywords`; v1.1.0-beta
* **#41.** `api_util/lindat_errors.py` (new; in `.github/production-image.json`) classifies a failed request after
  the retries and words the first stderr line: exit **6** (no answer: 5xx, 429, a refused or dropped connection),
  **7** (every attempt timed out, also when urllib3 wraps the timeout in `MaxRetryError`), **8** (a 4xx other than
  429). `3` is the flexiconv preflight, hence 6–8.
  * `call_udpipe.py` and `call_nametag.py` exit with it (`call_nametag()` raises instead of returning `None`); an
    empty result stays exit 1.
  * `api_2_udp.sh` / `api_3_nt.sh` pass 6, 7 and 8 on and turn any other client code into 1; a failing `chunk.py`
    stays 1; a failed NameTag leaves no empty output directory.
  * `service/enrichment.py`: 6 → 502 `reason: upstream_unavailable`, the detail starting with the client's line;
    7 → 504 `limit_exceeded`, `limit: lindat_timeout_s` (declared `status=504` in `tool_limits.py`); 8 → 500.
    `service/api.py` raises `AtriumHTTPError` with the reason, and `/jobs` records it.
  * `tests/test_lindat_failures.py`: stub servers on 127.0.0.1 (503, a sleep past `--timeout`, 400, a closed port),
    the stage scripts with stub clients, the service mapping, the `/jobs` reason; `tests/test_remote_apis.py`.
* **atrium-project#73.** `api_util/teitok_project.py` projects the record's `keywords` block:
  `keywords[@resp="#app-kw-statistical"][@scheme="#kw-<method>"]/term[@type="statistical-keyword"]`, `@n` the rank,
  at most 20 per list, per page through the record's page labels. The applications are `app-kw-controlled` and
  `app-kw-statistical`, `@ident` from the block's stamp; a re-projection removes `app-llm-enrich` and `app-kw`. The
  `--kw-method`, `--kw-csv`, `--kw-per-doc-dir`, `-n` and `-l` options are removed (they needed `keywords.py`), and
  `run_pipeline.py` no longer passes `-l`. `tests/test_teitok_project.py` and the projected fixture updated.
* **Docs:** README (exit codes 6–8; the projection table), `service/README.md` (the exit-code map, the limits, the error
  table, `/project_record`).
* `atrium_document.py`, `atrium_document.schema.json`, `service/atrium_service.py`,
  `tests/test_document_originators.py` and `tests/test_schema_freeze.py` re-vendored from the hub;
  `service/openapi.json` regenerated.
* **Version `v1.1.0-beta`:** `CITATION.cff`, the `CONTRIBUTING.md` row, `para_config.txt`, the spec's `info.version`.
* **Checks:** 986 passed, 9 skipped; ruff check and format clean; shellcheck clean on `api_*.sh`; spec current; image
  closure OK.
* **Dev logs:** the pair of #41 refreshed.

  Files delivered in chat; pushed as `9549bdb`; tagged as `v1.0.1-beta` (not `v1.1.0-beta`) at `e1b6dcf`.

## 2026-10-13 — Shared modules re-vendored (atrium-project#51, atrium-nlp-enrich#41)
* `atrium_rocrate.py`, `atrium_vocab.py`, `atrium_document.schema.json`, `service/atrium_service.py`,
  `tests/test_atrium_rocrate.py` and `tests/test_schema_freeze.py` re-vendored from the hub:
  * the crate names AMČR/TEATER concepts by their source URIs, from `teater_category_ids`, and no longer mints
    `w3id.org/atrium/theme/<label>`;
  * the schema declares `enrichment.items[].teater_category_ids`;
  * the registry's theme maps follow keyword-extract's taxonomy;
  * the shared 502 text says when to retry.
* `service/openapi.json` regenerated (the record schema and its sha, the 502 description). No behaviour change, no
  release.
* **The keyword fields leave the frontends** (atrium-project#67 R7): `service/frontend/` and
  `service/frontend-lindat/` no longer offer "Keyword Method" and "Keywords" or post `kw_method` / `num_keywords`,
  which the API dropped in `v1.0.0-beta`; `service/test_api.py` neither sends them nor prints a `keywords` list the
  response no longer has.
* **#41 shipped as `v1.0.1-beta`**, not the `v1.1.0-beta` the 2026-10-09 entry names; its digest and plan say so.
* **Checks:** the API-contract and vendored shared tests, 219 passed; `tests/test_lindat_failures.py`, 30 passed;
  ruff clean; both `script.js` parse.

  Files delivered in chat; pushed as `81f4066`.

## 2026-10-15 — The #42 pair consolidated
* **No code since 10-08.** `layout_source` still knows `alto`, `teitok` and `rows`. The code references in the pair
  are re-anchored to `4f6ea4b`:
  * `service/enrichment.py:703`;
  * `service/openapi.json:2514-2518`;
  * `service/api.py:925`/`:938`;
  * the record bridge `run_pipeline.py:342-388`;
  * the `lines[]` grant `api_util/document_hook.py:382-392`.
* **Two points added to the plan:**
  * `bbox_scale.unit_per_inch` knows `inch1200` and `mm10` only, so `pt` falls through to 1.0;
  * a `record_type` can also be `atrium-document-merged`.
* **The test fixture stays synthetic,** from digital-convert's `tests/fixtures/digital/make_fixtures.py`
  (`two_column_pdf()`). The records of digital-convert#5 (Dana's 15 AMČR PDFs, `data_samples/records/`) carry
  `pages[].canvas` in `pt` and `lines[].bbox`, but they are real AMČR text, and atrium-project#16 has yet to say
  whether such copies may be public. They serve as the manual end-to-end check on the cluster.
* **Dev logs:** this header (open issues, `test`, the release); "pushed as" notes on the entries of 10-05 to 10-13.

  Files delivered in chat.

## 2026-10-15 (evening) — #42: TEITOK layout from a born-digital record
* **Decisions (K4TEL):** word boxes apportioned from the line box; `pt` in `bbox_scale`; page images named as for
  ALTO; and `/enrich` takes the record alone.
* **`api_util/record_layout.py` (new):** the record as the writer's third layout source, after ALTO and a flexiconv
  TEITOK. `doc_identity.layout_source()` picks it from the document-json directory when a canvas page has a boxed
  line. The TEITOK gets:
  * a `<surface>` per canvas page and `<pb n>` from the page label;
  * `lines[].bbox` on `<lb>` and token boxes by character offset;
  * `group_id` blocks, with the running header and footer as `subtype`;
  * a header that names digital-convert and the record.
* **Found on the way:**
  * float boxes broke `_Coords.fmt_str()`;
  * the header called a record ALTO;
  * hybrid records (W3) have unboxed lines, so every line is a string;
  * the hook keyed `entities[]`/`pages[]` by page index instead of the record's label (`i`, `ii`).
* **Service:** `layout_source: "record"`; `file` is optional on `/enrich` and `/jobs` when `document_json` carries
  `lines[]`. It answers in points, because `IMAGE_DPI` is a batch knob only (env contract); `/rescale` converts.
* **Tests:**
  * fixtures converted by digital-convert from its synthetic PDFs and DOCX;
  * `tests/test_record_layout.py`;
  * the conformance suite over ALTO and record;
  * the service harness through `run_pipeline.py`'s record bridge.
* **Checks:**
  * fast lane 1032 passed, 10 skipped;
  * ruff clean;
  * the OpenAPI check is current and `compare` says compatible;
  * hub `image_closure.py` clean.
* **Left:** release (suggested `v1.1.0-beta`, row in `plans/42.plan.md`), re-vendoring `bbox_scale.py` into
  digital-convert, and the cluster check with a dc#5 record.
* **Dev logs:** the #42 pair; Stage 8 of `plans/teitok_conformance_plan.md`.

  Files delivered in chat.

## 2026-10-18 — #42: the conformance tests on a born-digital record; v1.1.0-beta prepared
* **`tests/test_teitok_conformance.py`:** a third arm, `two_column`: digital-convert's record of its two-column
  fixture (two labelled pages, running header and footer), with the stand-in UDPipe and NameTag of
  `tests/record_layout_data.py` and `model_udpipe` set. The eight checks any document passes run on all three arms
  (`arm` fixture); the five about the synthetic page's content stay on `written`. 34 tests pass, flexiconv's
  round trip included (0.3.10).
* **Release `v1.1.0-beta`** (the tag waits for immutable releases, atrium-project#72): `para_config.txt`,
  `CITATION.cff`, the spec (compare: compatible), the CONTRIBUTING row: #42, and `81f4066`'s unreleased items
  (the shared modules of 13 October; the frontends without keyword fields).
* **The AMČR check** is stage 20 of digital-convert#5's `issue5_extras_job.sh`: one record alone through `/enrich`,
  then `/rescale`; counts only come back.
* **Checks:** 1048 passed, 4 skipped; ruff clean; `check_version` OK.
* **Dev logs:** `{42}` refreshed (pushed, re-vendored, Phase E).

  Files delivered in chat.

## 2026-10-19 — #42: the AMČR check; the runner's exit code; v1.1.1-beta
* **The AMČR check (digital-convert#5's extras job E3, 7147054):** CTX201100348's record alone through `/enrich`,
  then `/rescale` at 300/72. The TEITOK passed:
  - `layout_source: "record"`, valid;
  - 90 surfaces;
  - `<lb>` 89/89 boxed, `<tok>` 164/179 boxed, 19 names;
  - 353 boxes rescaled ×4.166, 0 clamped.

  **`document_json` came back `null`.**
* **The cause, reproduced exactly:**
  - The service ran from `venv-nlp` without the venv on PATH. The stage scripts' `python3` was the cluster's module Python, and stage 4's TEITOK gate stopped on a missing `lxml` (exit 5).
  - `run_pipeline.py` ended with a bare `main()`, so it exited 0, and the service answered 200 without the record.
  - The same bug turned every LINDAT failure into a "silent empty run" instead of #41's `upstream_unavailable` / `lindat_timeout_s`.
* **Fix:**
  - `sys.exit(main())`;
  - a venv's `bin` first on the stages' PATH;
  - a preflight for `requests`/`lxml` (exit 3, naming the interpreter and the `pip install`);
  - the service answers exit 3 as a 500 that says what is missing.

  README and service README; 8 tests.
* **Release `v1.1.1-beta`:** `para_config.txt`, `CITATION.cff`, the spec (version only), the CONTRIBUTING row. Immutable
  releases are on since 10-19 (atrium-project#72), so this is nlp-enrich's first immutable release; `v1.1.0-beta`
  stays mutable.
* **Checks:** 1056 passed, 4 skipped; ruff clean; spec current and compatible; `check_version` OK.
* **Dev logs:** `{42}` refreshed (the check, its finding, Phase F).

  Files delivered in chat; E4 (the same check on `v1.1.1-beta`) to close #42.

## 2026-10-19 (evening) — #42: v1.1.2-beta, the service half of v1.1.1-beta
* **`v1.1.1-beta`** (immutable, `353aa59`) was pushed without `service/enrichment.py` and `service/README.md`.
  The service answered the runner's exit 3 as a generic 502, and CI's `build / test` failed on the exit-3 test.
  An immutable tag stays where it is, so a patch release follows.
* **Stale record:** when the document hook raised, the runner copied the caller's own seed out as the enriched
  record. A record identical to `--document-json` is now not written (`[document-json] NOT WRITTEN`; the
  service returns `document_json: null`). Test added.
* **`service/README.md` as a runbook** (atrium-project#77 A.3):
  - Start with the image;
  - Models and caches;
  - "What to do" on every error row;
  - Partial results;
  - Known limits.

  The hub's `runbook_check.py` passes.
* **Release `v1.1.2-beta`:** `para_config.txt`, `CITATION.cff`, the spec (version only; compatible), the
  CONTRIBUTING row.
* **Dev logs:** `{42}` (Phase G).

  Files delivered in chat; E4 on the cluster closes #42.

## 2026-10-19 (night) — CI after `v1.1.2-beta`: the TEITOK lane and the hub's matrix
* **`v1.1.2-beta` published** on `06b4b0e` (Release and Docker green, image `:1.1.2-beta`). `v1.1.1-beta` has
  no image: its Docker run failed at `build / test` (the 502 ≠ 500 test), so `build-and-push` never ran.
* **TEITOK Schema Contract red** on `06b4b0e` (run 39312195378):
  `test_runner_with_flexiconv_honours_start_from` got exit 3. The lane installs only `lxml pytest`, and the
  stage-Python preflight of `v1.1.1-beta` probed the lane's `python3` for `requests` although the test stubs
  every stage. The test now stubs the preflight too, as `test_run_pipeline.py` does; nothing else in the lane
  reaches it (the other runner tests run `manifest`, which needs no module). Test-only: no release.
* **The hub's Cross-Repo Fast-Lane Matrix red** (atrium-project run 39313795926): it tests the default branch,
  and `master` was still `353aa59` (`v1.1.1-beta`, without the service half). Reproduced: `master` 1 failed,
  `test` 1,057 passed. Fixed by fast-forwarding `master` to `test`, which the weekly scheduled smoke (also on
  `master`) needs as well.
* **Checks:** the lane's own steps in a venv with only `lxml pytest` (225 passed, 13 skipped; with flexiconv
  90 passed); the full fast suite 1,057 passed; ruff clean.

## 2026-10-21 — #42's plan names v1.1.2-beta
* `agent_dev_logs/plans/42.plan.md`: the done-criterion is met since `v1.1.0-beta`, and the record's return is fixed
  in `v1.1.2-beta`; E4 is the same check on that release. Closing #42 is proposed.
* Dev logs only.

## 2026-10-21 (round 2) — The owner-side headers (atrium-project#82); the skill without keywords (#77 C)
* `api_util/teitok_read.py`, `api_util/flexiconv_convert.py`: the headers name the consumers that vendor them
  (digital-convert, keyword-extract) instead of the archived llm-enrich. The consumers keep `ADOPTED` = `6726124`,
  so their advisory report lists the two files as changed in the owner. **Checks:** 285 passed, 8 skipped.
* **The agent-skill branch** still offered keywords, which left this service in 1.0.0: the client sent
  `kw_method` and printed keyword rows that no longer come back. Now it prints the named entities of each page
  (`DOC, PAGE, ENTITY, TYPE, COUNT`, CSV through the csv module); `SKILL.md` and the branch README describe the four
  stages without keywords. `keywords.py` and `ker_data/` (27 MB) are removed from the branch. The 502 rule, exit 1
  on a usage error, `server.sh` on `/ready`; `service/README.md` and the frontend are `test`'s.
* **Checks:** the client against a stub answering the documented shape (LINDAT is unreachable from the sandbox);
  skill-validate steps 1–4a; drift check aligned. Delivered as `atrium-nlp-enrich-agent-skill.zip`, not pushed.

## 2026-10-21 (round 3) — v1.1.3-beta prepared: the release the TEITOK consumers adopt (atrium-project#82)
* **v1.1.3-beta prepared:** `para_config.txt`, `CITATION.cff`, `service/openapi.json` (version only); the runbook's
  image example. It releases `477f68c` (the owner headers of `teitok_read.py` and `flexiconv_convert.py`), which
  digital-convert and keyword-extract then name in `ADOPTED`; their adoption is prepared as separate archives, to
  push after this release. The GitHub notes and the CONTRIBUTING row are drafted in chat.
* `api_util/__init__` (empty, no `.py`, read by nothing) is removed from `test` and `agent-skill`.
* **Dev logs:** #42 was closed today, #41 on 10-13; both pairs are removed.

## 2026-10-22 (round 4) — `/jobs` documented as non-persistent (atrium-project#77); the lane notifier (#81); #51
* **atrium-project#77:** motyc accepts non-persistent `/jobs` for the pilot if it is documented. `service/README.md`:
  a Known limits line (a job lives in the accepting replica's memory; a restart, redeploy or another replica answers
  404; resubmit, or use `/enrich`) and a 404 row in Errors. No code change: the 404's `detail` already names the
  cause. The agent-skill client's resubmit-once on a 404 is next round's, with the branch.
* **atrium-project#81:** `scheduled-smoke.yml` opens or updates one issue per failing lane through the hub's
  `lane-failure-issue` action (needs the hub's new `v1`).
* **atrium-project#51:** `atrium_vocab.py` and its two shared tests re-vendored (no theme is read from a record field).
* **Next round:** the #79 restructuring (README 1,439 lines; inventoried in the hub's `79.plan.md`) and the daily
  UDPipe/NameTag lane (#78).
* **Checks:** 1,053 passed, 11 skipped; `runbook_check` OK.

## 2026-10-25 — The documentation on the skeleton (atrium-project#79); the daily LINDAT check (#78); the release gate (#81)
* **Shared modules (hub re-vendor, atrium-project#13, #6, #79):** `atrium_rocrate.py` writes David Novák's
  correct ORCID (`0000-0001-6592-6291`) as a tool creator in every crate; `atrium_document.schema.json` describes
  `provenance.license*` as calculated from the components, not the output's licence (descriptions only, no
  `POST_FREEZE_CHANGES` entry); an `atrium_vocab.py` comment names page-classification's new categories page.
  `service/openapi.json` regenerated: description-only, and the `x-atrium-record-schema` digest.
* **`CITATION.cff`:** the ORCID corrected; each author's affiliation in its ROR name (Charles University;
  Czech Academy of Sciences, Institute of Archaeology, Prague). Authors unchanged until they confirm (#13).
* **atrium-project#81:** `release.yml` gains the `image` job (the hub's `docker-tool.reusable.yml` with this
  repository's `docker.yml` inputs and `release-gate: true`), the `simulate-probe-failure` dispatch input, and
  `images.json` in the release; `docker.yml` no longer runs on tags. It takes effect at the next tag, after
  digital-convert's dispatched demonstration. No version bump.
* **atrium-project#79:** README 1,439 → 149 lines on the hub's template; the rest moved, by layer, into `docs/`
  (usage, configuration, how-it-works, development, reference/teitok, outputs, paradata, licences, evaluation,
  decisions); map: the hub's `plans/79.nlp-enrich_relocation_map.md`. Stale facts corrected (the config block
  against `config_api.txt`, Python 3.11, release names, the output tree). `service/README.md`: the `/rescale`
  example count, and the Known limits licence line in the #6 wording. `config_api.txt`: two comments no longer
  name the keyword stage that left in 1.0.0.
* **atrium-project#78:** `lindat-daily.yml` and `eval/lindat_probe.py`: every day, 24 requests to UDPipe and
  NameTag (fresh and kept-alive connections), failing on an HTTP error, a changed analysis (token count, stray
  tokens, the lemmas of `Praze`, `hroby`, `vedl`) or an untagged person or place; one issue per failing lane.
  `eval/` stays out of the image. Tests: `tests/test_lindat_probe.py` (the probe's models must match
  `config_api.txt`). LINDAT is not reachable from the agent's sandbox: the expected lemmas and tags were checked
  against the committed outputs, not live.
* **Checks:** 1,093 passed, 11 skipped; docs_check, runbook_check, image closure OK.


## 2026-10-25 (evening) — CONTRIBUTING links the two checklists; the documentation check in CI (atrium-project#79, #81)
* **CONTRIBUTING (atrium-project#79, #81):** the "Repository Documentation Management" section links the
  hub's documentation style guide and `ci_policy.md#changing-ci`, the questions a new or changed CI check
  answers, as the hub's CONTRIBUTING template does. Nothing else in the file changed.
* **The documentation check in CI (atrium-project#79 E):** Workflow Policy Lint runs the hub's
  `tools/docs_check.py` over this repository, advisory until the newcomer review, from the pin to the hub commit
  that carries it (atrium-project#72 step B). It passes today.
* **Quick start:** every endpoint, field, flag and sample file it shows exists at `v1.1.3-beta`, the release it
  names (a static check; running it needs Docker and the Hugging Face Hub or LINDAT).
* **atrium-project#81:** the release gate gets one clean dry run (`release.yml` dispatched on `test`)
  before the next tag.
* **atrium-project#78:** `lindat-daily.yml` gets one dispatched run before its first scheduled one
  (10-26), because `eval/lindat_probe.py`'s expected lemmas and tags were written without access to LINDAT.


## 2026-10-25 (night) — The hub's reusables by commit (atrium-project#72)
* **Hub by commit (atrium-project#72 E.4):** every hub reusable caller (8) and hub-action step (2) runs at
  `@18f06680dfb6…  # v1`; `para-drift` and `workflow-lint` read the hub at the same `hub-ref`, and the lint has
  `require-sha-pins: true`, so a caller or action left at `@v1` fails it. A hub change reaches this repository only
  through a pin move (`scripts/pin_hub_reusables.py` in the hub).
* **The documentation check (atrium-project#79 E)** comes with this hub commit: Workflow Policy Lint now runs
  `docs_check.py` over this repository, advisory.

---
_Timeline index refreshed 2026-09-26 (AMČR baseline entry and header); 2026-09-24 (round 4) against `test` HEAD `3654e73` and again after the push (round 5) against `8003051`, using the `CONTRIBUTING.md` changelog, commit
subjects, the issue exports in `issues/`, GitHub Actions runs and tags, and the TEITOK/flexi* audit. Nothing removed from the issues themselves (per hub #29);
this file is a derived reading aid in `agent_dev_logs/`._

## 2026-10-26 — Triage (atrium-project): the first scheduled LINDAT check; #7 and #18
* **LINDAT daily check (atrium-project#78):** its first scheduled run on `master` passed (run 40284376752, 07:12 UTC:
  24 requests, the expected lemmas and entities, no issue opened). The fixtures written without LINDAT access held;
  the probe is unchanged.
* **CONTRIBUTING:** the release row names the tag as it exists, `v.0.4.0` (the table said `v0.4.0`).
* **#7, #18:** deferred after the pilot since 09-26 (atrium-project#67), never said on their threads; a one-line
  comment each is drafted. Dev logs `{7,18}` updated.

## 2026-10-26 — v1.2.0-beta: the command line and the service read the same inputs (atrium-project#72)
* **One reader:** `api_util/line_inputs.py` reads tables (CSV with a BOM, `page`/`line` spellings, `page_label`,
  `categ`; XLSX, every sheet with `text`), `.txt` (form feeds) and TEITOK (document order, `<pb/>` ordinal and
  label) for stage 1 (`build_manifest_row.get_rows`, whose `_read_csv`/`_read_xlsx` stay as wrappers) and for the
  service (`normalize_upload`). The service's canonical table gains `page_label` and `categ`
  (`line_inputs.write_table`); `sanitize_doc_id` moved there, re-exported by `service/enrichment.py`;
  `line_inputs.py` joins `.github/production-image.json`.
* **Stage 1:** reads `*.txt` from `INPUT_TABLES_DIR`; names every other file it skips on stderr and in the
  paradata (a TEITOK file with the hint to use `TEITOK_FLEXICONV_DIR`); bash-3.2 safe.
* **Opt-in filter:** `SKIP_UNTRUSTWORTHY_LINES` (config, `${...:-false}`), `run_pipeline.py
  --skip-untrustworthy-lines`, and the service's `skip_untrustworthy_lines` on `/enrich` and `/jobs` (pinned per
  request in the derived config, never from the environment). Stage 1 filters; the paradata records the setting.
* **The record as the text:** `run_pipeline.py --text-from-record` writes `record_rows()` as `<doc_id>.csv` into
  `INPUT_TABLES_DIR` (never replacing a file). `_pipeline_doc_id` predicts the id of an XLSX or `.txt` input, and
  of a single converted TEITOK file when `FLEXICONV_ANNOTATE` is on.
* **Kept and documented** (`docs/usage.md` "The command line and the service"): flexiconv CLI-only (GPL), page
  images on the CLI (the service has `/rescale`), `/enrich_text` (its CLI equivalent is a `.txt`), `lang=cs`,
  paradata file vs `CreateAction`. Checked: a TEITOK file's (page, line) keys never decrease along the document,
  so stage 1's sort of the service's table keeps its order (pinned in the parity test).
* **Release:** v1.2.0-beta in `CITATION.cff`, `para_config.txt`, the spec and the docs' image examples; the
  `CITATION.cff` schema reference corrected to version 1.0 (2026-09-25) with the hub's authors (#13).
* **Checks:** 1113 passed, 11 skipped (torch, transformers, flexiconv); the new parity test 19/19; ruff clean;
  `check_version.py`, `docs_check.py` and `image_closure.py` OK.

## 2026-10-28 — Documentation review: no decorative emoji (atrium-project#79)

* `service/README.md`: the `HOST` warning takes the runbook template's `> **Note:**` form, and the drain-budget
  paragraph loses its emoji; CONTRIBUTING's footer ©.
* No release (documentation only); it rides the next tag. `docs_check.py` and `runbook_check.py` OK.

## 2026-10-29 — v1.3.0-beta: the command line and the service give the same results (atrium-project#72, #77)

* **How it was checked:** a scratch harness (not committed) ran `run_pipeline.py` with a config of its own and
  `POST /enrich` on the same input, with one deterministic stand-in for UDPipe and NameTag on both sides (a local
  HTTP server answering CoNLL-U and NameTag's `conll`): a table, a table named `zpráva 1.csv`, a `.txt` with form
  feeds, a TEITOK file, a table with its ALTO, a record as the text; with and without a record, a seed with a BOM,
  `include_record` against `--document-json-out` alone, the row filter and the projection on and off. 38 cases.
  Before: the doc_id of `zpráva 1.csv` (`zpr_va_1` from the service), `derived_from.teitok` (an absolute path on
  both sides, the service's being its workspace) and a `.txt` upload's TEITOK `orgfile` (`notes.csv`) differed.
  After: the TEITOK, the entity summary, the doc_id and the record are the same in every case.
* **Service:** `line_inputs.sanitize_doc_id` keeps what `canonical_doc_id` keeps (only control characters and path
  separators are replaced; 200 bytes at most); a `.csv`, `.xlsx` or `.txt` upload is written to `in/` as sent
  (`line_inputs.highest_page` gives the page count); `include_record` on `/enrich`, `/jobs` and `/enrich_text`;
  `/enrich_text` passes `skip_untrustworthy_lines` on (the model accepted the field and dropped it).
* **Both:** `document_hook` records `derived_from.teitok` as the file's name. **CLI:** `--lang` takes `cs` only,
  as `lang` does (it was read nowhere); the bridge reads a seed with `utf-8-sig`.
* **Tests:** `tests/test_cli_service_parity.py` pins the doc_id, the upload handed on as sent, `include_record`,
  `/enrich_text`'s filter and `--lang`.
* **Docs:** `docs/usage.md`'s parity section is one table of inputs and settings (the kept differences: strict-empty,
  ALTO with a `.txt` or TEITOK, `/rescale` against `fix_teitok_bboxes.py`, `/project_record` without `--force`, the
  environment values the service ignores, the word limit before the filter); exit code 2 from argparse; the service
  README's `lang`, `include_record`, doc_id and "How it works" (the canonical CSV only where there is no file); the
  `file` and `lines` descriptions in the spec; README's "Czech first".
* **Release:** v1.3.0-beta in `CITATION.cff` (2026-10-29), `para_config.txt`, the regenerated spec, the docs'
  examples; CONTRIBUTING row.

## 2026-10-29 — v1.3.0-beta, before the tag: the projection's paradata reads `para_config.txt` at the root

* `api_util/teitok_project.py` passes the repository root to `ParadataLogger`; run from another folder it read
  `para_config.txt` from the working directory and recorded version "unknown" (the cross-tool check of
  atrium-project#72; the stages run from the root and were not affected). Its tests pass.

## 2026-10-29 (evening) — v1.3.1-beta: a record that cannot be added to is refused (atrium-project#72)

* **Shared modules** (re-vendored from the hub with `scripts/revendor_shared.sh`): `atrium_document.py` raises
  `InvalidRecordError` when a list block the merge adds rows to is not a list of objects, before anything is written,
  and `service/atrium_service.py` answers it with 422 `invalid_record`. Here that is `entities` and `pages` (the
  document hook's two merges). The spec's registry text names the case, and the `invalid_record` row of
  `service/README.md` names `entities` and `pages`.
* **v1.3.0-beta's notes** left out the TEITOK projection's `para_config.txt` fix (the entry above): recorded in the
  v1.3.1-beta row and notes, not by editing the published release.
* **CI:** the hub's workflows are pinned to the commit that carries the modules (the maintainer's pin move; the Trivy
  database retry of `b07090f` is already in).
* **Release:** v1.3.1-beta in `CITATION.cff`, `para_config.txt`, the spec's version; CONTRIBUTING row; the version
  examples (README, service README, `docs/usage.md`, `docs/reference/paradata.md`).
* **Checks:** 1117 passed, 11 skipped; pre-commit clean.

## 2026-11-02 — flexiconv v0.3.11, declared MIT (atrium-project#6)

* **Pin:** `requirements_flexiconv.txt` and `teitok-schema.yml` move to v0.3.11, the first tag with flexiconv's MIT
  LICENSE (`1aed8ca`, 10-29). v0.3.11 converts ALTO, hOCR, PAGE XML, Markdown, DOCX and TXT exactly as v0.3.10 did
  (flexiconv's own examples, both versions; the `when` stamp aside), so the v0.3.10 fixtures stand.
* **`para_config.txt`:** `flexiconv = MIT`; the comment notes that `pyproject.toml` still says GPL-3.0-or-later
  (raised on ufal/flexiconv#1). `production-image.json`'s comment follows.
* **Docs:** README, `docs/usage.md`, `docs/reference/{licences,teitok,paradata}.md`, `schemas/teitok/README.md` and
  the runbook say MIT and v0.3.11. Following motyc's 10-29 answer, no page presents the calculated licence: the
  licences page's "What the computed label means" becomes "What the list does not say", which links the hub's note.
* **Checks:** 1118 passed, 11 skipped; with flexiconv v0.3.11 installed, 1126 passed, 3 skipped (torch), the same
  as with v0.3.10; `validate_teitok_xml.py --profile core` 5/5 on the fixtures.

## 2026-11-02 — atrium-project#79 phase F, tool round: the docs for each kind of reader

Documentation only; no code, test or configuration change.
* **F3:** `docs/development.md` § Working records is the one Markdown pointer into `agent_dev_logs/`; other pages cite
  the issue. CONTRIBUTING's documentation table follows the hub template.
* **F4:** the opening is 79 words; the split paragraph moved to `docs/development.md`; "Start here" is gone.
* **F5:** the runbook follows the template's order, with "At a glance" under Start and "Shutdown behaviour"; tracker
  shorthand and version history are out of its running text. Corrected: the projection also writes the statistical keywords, and `schemas/teitok/README.md` names `app-kw-controlled` and `app-kw-statistical`.
* **F6/F7:** task headings on `docs/usage.md`; "In short" on the flexiconv check and the split decision, which also gets Decision · Status · Why · Consequence; `how-it-works.md` 24.5 → 16.8.
* **Map:** the hub's `agent_dev_logs/plans/79.F-relocation_map.md` § atrium-nlp-enrich (every moved block, corrected facts,
  renamed anchors).
* **Checks:** `docs_check` and `runbook_check` pass; 1118 passed, 11 skipped, as at the head.

## 2026-11-03 — What the green CI runs on the 11-02 `test` head hid (atrium-project, CI audit)

* **uvicorn gets the configured log level:** `uvicorn.run(…, log_level=…)` in `service/api.py`. Under `LOG_LEVEL=WARNING` uvicorn still logged its start-up lines and the access log, and the hub's probe, which read only the service's own format, reported none.
* **`tests/test_nametag.py`:** the tag-parsing test no longer skips without torch; only the placeholder `process_data` test needs it.
* **`teitok-schema.yml`:** installs `jsonschema` (the record-schema test in `test_flexiconv_annotate.py` had skipped), lists skips (`-rs`), and its flexiconv comment names the v0.3.11 pin.
* **`scheduled-smoke.yml`** installs `requirements_flexiconv.txt`, so the conversion and round-trip tests run there.
* `httpx2` beside `httpx`; the comment pointing at a missing `gpu-inference.yml` fixed; pre-commit `ruff-check`; the weekly scan targets `-api`.
* **Checks:** 1119 passed, 11 skipped (+1); no INFO line under `LOG_LEVEL=WARNING`.

## 2026-11-03 — v1.3.2-beta

* **Version:** v1.3.1-beta → v1.3.2-beta in `para_config.txt`, `CITATION.cff`, `service/openapi.json`, the version examples in README, `docs/usage.md`, `docs/reference/paradata.md` and `service/README.md`. `CITATION.cff` `date-released` 2026-11-03.
* **CONTRIBUTING.md:** the release row. It covers the 11-02 licence wording (atrium-project#6), the documentation
  round (#79) and the 11-03 CI fixes, with the hub's workflows pinned to `6a10787` (the pin sweep, committed
  before this one).

## 2026-11-03 (evening) — v1.3.2-beta was built at the old pin; the hub pin moves again

* **`CONTRIBUTING.md`:** the v1.3.2-beta row said the hub's workflows were pinned to `6a10787`. The tag is on
  `af74dea`, the commit before the pin move (`17bbf81`), so its release ran with `439488bb`. The row now says so;
  the GitHub release's CI line needs the same edit.
* **Hub pin:** the callers move to the hub commit that turns the build cache off on tags and lists each CRITICAL
  and HIGH finding in the scan summary.

## 2026-11-04 — v1.3.3-beta prepared: no licence asserted on a crate (atrium-project#6)

* **Shared modules (atrium-project#6, step 1 of the rights proposal; re-vendored from the hub, byte-identical):**
  * `atrium_rocrate.py`: a document or run crate's root `license` names `#no-licence-asserted`, a contextual
    entity that asserts nothing (the rights depend on the source and on AMČR's permission). The calculated
    licence is no longer exported as the crate's. A fragment carries no licence entity; `--wrap` gives its stub
    root `#no-licence-asserted`.
  * `atrium_document.py` and the schema: a record marks its calculated `provenance.license` with
    `provenance.license_basis: "calculated"` (declared, optional, `calculated` only; registered in
    `tests/test_schema_freeze.py`). `service/openapi.json` carries the new record schema.
  * `para_licenses.py`: the notes list the components and say that no output licence is asserted; the
    "Effective output license is X, the most restrictive among N" sentence is gone.
  * Tests: `tests/test_atrium_rocrate.py`, `tests/test_document_originators.py`, `tests/test_schema_freeze.py`.
* **Docs:** `docs/reference/licences.md` says the record marks the calculated field.
* **Version v1.3.3-beta** (prepared, not tagged): `para_config.txt`, `CITATION.cff` (`date-released` 2026-11-04), `service/openapi.json`, the version examples in `README.md`, `service/README.md`, `docs/usage.md`, `docs/reference/paradata.md`; the `CONTRIBUTING.md` row.
* **Yours:** push the hub first and move `v1` to it; then, in this repository, run
  `python3 scripts/pin_hub_reusables.py --sha <that commit>` from the hub so the pins and these copies land in one
  commit (para-drift compares them with the hub at the pin); then tag.
* **Checks:** the suite on Python 3.11 with `requirements-test.txt` (the release lane, no torch): 1128 passed, 11 skipped; `tests/test_openapi_contract.py` 12 of 12 against the app; `check_version.py --tag` agrees; the shared selftests pass; ruff clean.

## 2026-11-04 (afternoon) — The pilot release out; records and comments aligned

* **Released:** v1.3.3-beta (10:04Z), the pilot release (atrium-project#77).
* **Hub pin:** the workflows move from `14110d7` to `51aad6c` (`v1`), with the Trivy scan's pause and the CVE gate's retry (atrium-project#81). No release; the next one carries it. `workflow_lint --require-sha-pins` OK; shared files in parity.
* **Records:** the header names the pilot release.

## 2026-11-06 — v1.3.4-beta prepared: the batch image starts Galaxy's job script (atrium-project#66)

* **Why:** Galaxy starts a tool's container as `docker run … IMAGE /bin/sh tool_script.sh` in the job's working
  directory. The old relative ENTRYPOINT passed `/bin/sh` to the program as an argument (exit 2) and failed outside `/app`.
* **Change:** the hub-canonical `container_entrypoint.py` and its shared test, vendored by `revendor_shared.sh`; the
  ENTRYPOINT names the program by its absolute path: `base` → `/app/run_pipeline.py`. Arguments still go to the program; a first argument
  naming `sh`, `bash`, `dash`, `python` or `python3` runs as given. The stage scripts still start from `/app`; a Galaxy wrapper writes its own config with absolute paths.
  `tests/test_batch_entrypoint.py` pins the stages; `ruff.toml` excludes the two vendored files from formatting.
* **Version v1.3.4-beta** (prepared, not tagged): `CITATION.cff`, `para_config.txt`, `service/openapi.json`, the version
  examples in the docs; the `CONTRIBUTING.md` row; a paragraph on the entry point in `docs/usage.md`.
* **Yours:** push the hub commit with `container_entrypoint.py` and move `v1`; here, `python3 ../atrium-project/scripts/pin_hub_reusables.py --sha <v1>` committed with these files (para-drift checks the copy only at a pin that has it); push `test`; then `python3 ../atrium-project/scripts/tag_release.py v1.3.4-beta`, which tags the pushed HEAD only and pushes that one tag.

## 2026-11-08 — Review fix: `fix_teitok_bboxes.py` is not the CLI form of `POST /rescale`

* **`docs/usage.md`:** the "Page images" row of the command-line and service table called `fix_teitok_bboxes.py`
  "the CLI's rescale". The cell now says what each does: `/rescale` fits one file to `width` × `height` or a
  `scale` and repairs `</n>` unless `fix_names=false`; `fix_teitok_bboxes.py` rewrites files in place by a shift
  (`--dx`, `--dy`) and a scale (`--sx`, `--sy`, or `--dpi` with `--unit` and `--alto-dpi`) and always repairs
  `</n>`. They share the helpers of `api_util/bbox_scale.py` and `api_util/page_boxes.py`, no parameters. The
  table is realigned.
* **Checked:** the fast suite with `requirements.txt` and `requirements-test.txt`: 1142 passed, 11 skipped; the
  hub's `docs_check.py`.
* **Yours:** review and commit. No version bump.

## 2026-11-09 — #7: the controlled keywords in place of a domain NER model

* **Asked (K4TEL):** say on #7, with evidence, that keyword-extract's controlled keywords (keyword-extract#2)
  replace a domain NameTag model.
* **Found:** five of the six `archaeo` types are facets of keyword-extract's 4,711-term vocabulary (Artefact 728;
  Feature, Activity Area and Finds Context 651; Material 160; Chronology 272; Cultural & Geographic Context 965 beside
  NameTag's own places); species only in part. The answer carries AMČR/TEATER ids, and NameTag's entities already get
  vocabulary ids (`entities[].pid`). Not covered: character offsets (the
  document-level path gives a verbatim snippet per term). One term per line is the line-level schema's choice, not a
  limit: the document-level path already returns several located terms.
* **Written:** `digests/7.digest.md` (section 2026-11-09, status).
* **Posted by K4TEL** ([11-09 13:54](https://github.com/ufal/atrium-nlp-enrich/issues/7#issuecomment-6741768360)): the comment, plus decision models as the other route and a request for a
  gold set annotated by a Czech-speaking archaeologist (tracked in keyword-extract#2's plan, step 5). Not pushed.

## 2026-11-10 — flexiconv v0.3.12 and the maintainer's answer on ufal/flexiconv#1

* **Asked (K4TEL):** align the tools with the 11-09 answer on ufal/flexiconv#1.
* **Upstream, checked:** v0.3.12 (`5cfc483`) declares MIT in `pyproject.toml` (`pip show`: v0.3.11 GPL-3.0-or-later,
  v0.3.12 MIT) and has a CITATION.cff. It writes the same TEITOK as v0.3.11 on nine inputs (ALTO×2, hOCR, PAGE×2,
  MD×2, TXT, DOCX; the `when` stamp aside), so the fixtures stand. `main` (`ffee214`) adds the ALTO page size and
  `--option bbox=pct`.
* **Pin and licence:** `requirements_flexiconv.txt` and `teitok-schema.yml` at v0.3.12; `para_config.txt` and
  `docs/reference/licences.md` drop the GPL note and point to the CITATION.cff; "no GPL code" in `service/api.py`
  and a test docstring now says flexiconv does not run in the service.
* **`<dtok>`:** `test_flexiconv_round_trip` reads the words (`tokens`), the multi-word token (`mwt`) and the surface
  text (`surface_tokens`); a new test checks that flexiconv's CoNLL-U export of the writer's TEITOK gives back the
  ids, range lines, forms, lemmas, tags, heads, relations and `SpaceAfter`. The reader table in `docs/usage.md`,
  `docs/reference/teitok.md` and `plans/teitok_conformance_plan.md` follow.
* **No `<s>`:** by design, said in `docs/usage.md`, `docs/reference/teitok.md` and `schemas/teitok/README.md`.
* **Projection (`api_util/teitok_project.py`):** after the document's lists, one list per type and page, with
  `@id="<type>-pb-K"`; the page's `<pb>` names each (`teater`, `kwcs`, `kwen`, `kwstat`). A page's TEATER term has
  that page's `@cert`. `validate_teitok_xml.py` owns the pointer names (`PAGE_LIST_POINTERS`) and checks that a
  pointer names one list of its own page; the XSD declares the attributes and `keywords/@id`. The report and the
  `<change>` text are unchanged. `CTX_projected.teitok.xml` regenerated; 7 new test cases; the CI's rejection step
  has a second case. Docs: the projection table, "Searching the projection in TEITOK" (the settings items),
  `service/README.md`, `CONTRIBUTING.md`, `config_api.txt`, `service/api.py` and `service/openapi.json`.
* **Relative boxes:** `page_boxes.parse_bbox` reads `x1 y1 x2 y2` and `pct:x,y,w,h`; `teitok_layout` converts `pct:`
  by the page's size (`pb@bbox`, then `surface@bbox`, new) and drops it with a warning without one; the core gate
  accepts it inside the page; `flexiconv_report.py` counts relative boxes; `/rescale` and `fix_teitok_bboxes.py`
  leave them as they are. The XSD and the writer keep pixels. On flexiconv `main`'s output for two ALTO files, plain
  and with `--option bbox=pct`, the core gate passes all four and `teitok_layout` gives the same pixels.
* **Checked:** the suite without flexiconv 1,163 passed, 14 skipped (11-09: 1,143 and 11); with v0.3.12, 1,174
  passed, 3 skipped (torch);
  `test_openapi_contract.py` 12 of 12; ruff check and format; the CI's fixture and rejection steps by hand.
* **Yours:** commit; then set digital-convert's `ADOPTED["commit"]` to this commit.
* **No release.** Files delivered as per-repo archives.

## 2026-11-11 — The output contract: this repository's part of doc-schema-v2 (atrium-project, issue to be opened)

* **Asked (K4TEL):** align the logs with the meeting of 11-11 (ARÚP's output contract) and write this repository's
  slice of the hub's consolidated schema issue
  ([meeting digest](https://github.com/ufal/atrium-project/blob/test/agent_dev_logs/digests/project_state_1111.md),
  [hub plan](https://github.com/ufal/atrium-project/blob/test/agent_dev_logs/plans/84.plan.md)).
* **Decided in session:** plans only this round; the schema issue is not opened yet (placeholder name
  `doc-schema-v2`); digital-convert's text-layer verdicts become their own marker set (`decode`), and `categ` is
  ocr-postprocess's only, so this repository leaves lines out by `categ` alone (`Trash`, `Empty`).
* **Found:**
  * the `lines[]` fields granted here (`lemma`, `upos`, `feats`, `teitok_ref`) were never written: the `include_lines`
    branch is `pass` (`api_util/document_hook.py:407-420`);
  * `entities[].bbox` is in the raw ALTO unit (`api_util/teitok_alto.py:358-367`); `entities[].page` is the page
    label and `line` a per-page count of layout lines, not the record's keys;
  * `record_layout._converter()` and the service's `_run_action()` read `provenance.contributors`, which leaves the
    record (D1);
  * `note_summary_trimmed()` records `trimmed` for the per-page entity summary CSV, which is not a stored output;
  * the umbrella plan's 11-10 note covered `<dtok>`, not flexiconv's MIT licence;
  * the `lindat-daily.yml` and `scheduled-smoke.yml` crons go with atrium-project#81 (CI on pull requests and
    releases only).
* **Written here (not pushed):**
  * **`plans/doc-schema-v2.plan.md` (new):** the slice: its fields, twelve tasks with their code locations, the
    paradata (one action in two paradata files), what it depends on, the superseded statements (#42's three listed,
    not edited).
  * **`plans/teitok_conformance_plan.md`:** a dated note at the top: the GPL reason is gone; boxes from the
    originator only, in pt, ATR at block level; the line-table + ALTO input superseded by the record (Q3).
  * **`DEVLOG.md`:** the header names v1.3.3-beta the starting set of the pilot phase; this entry.
* **Not posted:** the questions are the hub plan's Q1, Q3 and Q4; nothing on GitHub.
* Plans only; no code changed. Files delivered as full files.

## 2026-11-12 — atrium-project#84: layout from the record, not ALTO; D35

* **Asked (K4TEL):** align the logs with ARÚP's output contract of 12 November (the .docx of that day, replacing the
  meeting document of 10 November) and with David Novák's comments of 11-12 (atrium-project#84 opened, #13, #16,
  #78); `test` fetched first (all seven working branches = `test`).
  Anchor: contract digest · [hub plan of #84](https://github.com/ufal/atrium-project/blob/test/agent_dev_logs/plans/84.plan.md).
* **Decided in session:** the tool slices are named `plans/84.plan.md`; the translator keeps `amcr-fields.txt` as a
  documented example that nothing loads (no default list, D34); the hub's #84 plan carries a reply draft agreeing on
  points 1 and 2.
* **Found:** `plans/doc-schema-v2.plan.md` of 11-11 was delivered but is not on `test`; the 11-11 entry above names
  it. `record_layout._converter()` (218) and `service/api.py:678` read `provenance.contributors`, which leaves the
  record; `teitok_alto.py` reads ALTO, a flexiconv TEITOK or the record.
* **Written here (not pushed):**
  * **`plans/84.plan.md`** (new): the record as the layout source in the pipeline (ALTO for batch only), TEITOK's
    limits stated, entities in the record's keys and space, the `lines[]` linguistic fields, one action in two
    paradata files, D35 (not published until atrium-project#78);
  * **`plans/teitok_conformance_plan.md`:** a dated note of 11-12 at the top;
  * **`DEVLOG.md`:** the header and this entry.
* **Not posted:** nothing on GitHub; questions stay on the hub's list for the next meeting.
* Plans only; no code changed. Files delivered as full files.

## 2026-11-13 — atrium-project#84 round 2: layout from the record

* **Asked (K4TEL):** adapt the tool repositories to the hub side of doc-schema-v2, on the re-vendored shared
  modules; every new or edited file delivered, the vendored ones excepted. Decided: adapt plus the tasks that need
  no docproc answer from ARÚP; windows as `split`, prompt budgets as `sampled`, every other cut fails (D13).
* **Done (local branch, delivered as an archive):** the record layout by `block` and `bbox_precision`; per-line `lemma`/`upos`/`feats`/`teitok_ref`; TEITOK's limits in its header; one paradata action; D35 in the docs.
* **Checked:** the full test suite; ruff; the regenerated spec; the local chain check (UDPipe and NameTag stood in).
* **Detail and what is deferred:** `plans/doc-schema-v2.plan.md`, "Status — round 2". Hub: [plan of #84](https://github.com/ufal/atrium-project/blob/test/agent_dev_logs/plans/84.plan.md).
* **Not posted; not pushed.**
* **Merged 11-14** as #45 (`f9cb109`).

## 2026-11-13 — atrium-project#84 round 4: not pushed yet; #78

* **Asked (K4TEL):** fetch the pushed branches and the comments since 12 November, and bring the logs up to them.
* **Found:** round 3's changes are not on the remote yet; checked on the round-3 tree with the addendum: 1085 pass.
* **Written here (not pushed):** `plans/doc-schema-v2.plan.md` (the round-2 status, atrium-project#78 → the hub's Q14). This file: the round-2 entry of 11-13 and this one.
* **Detail:** `plans/doc-schema-v2.plan.md`, "Status — round 2"; hub: [plan of #84](https://github.com/ufal/atrium-project/blob/test/agent_dev_logs/plans/84.plan.md).
* **Not posted; not pushed.**
* **Merged 11-14** as #45 (`f9cb109`).

## 2026-11-14 — atrium-project#84 round 5: the PR's checks

* **Asked (K4TEL):** check the doc-schema-v2 PRs and fix their problems.
* **Found:** [atrium-nlp-enrich#45](https://github.com/ufal/atrium-nlp-enrich/pull/45) fails drift (the hub pin at `v1`) and api-contract (record major 1.0 → 2.0, no major version yet).
* **Written here (not pushed):** the re-vendored `atrium_rocrate.py` and `tests/test_atrium_rocrate.py` (`#no-licence-asserted` on the crate root again); `plans/doc-schema-v2.plan.md`, "Status — PR".
* **Checked:** the full suite, 1087 passed.
* **Next:** the pin commit after the hub's PR merges; the major version at the release. Hub: [plan of #84](https://github.com/ufal/atrium-project/blob/test/agent_dev_logs/plans/84.plan.md), "Status — PRs".
* **Not posted; not pushed.**
* **Merged 11-14** as #45 (`f9cb109`).

## 2026-11-14 (afternoon) — atrium-project#84 round 6: the rest of this repository's part

* **Asked (K4TEL):** complete the doc-schema-v2 update in every repository.
* **Done (local, not pushed):** `atrium_document.py`, its schema and `tests/test_document_originators.py` re-vendored: rows may carry `lines[].unit: "block"` (rule 5, written by ocr-postprocess only), and `quality_summary.lines` counts them as `block_units`. `v2.0.0-beta` as the unreleased version: `para_config.txt`, `CITATION.cff`, `service/openapi.json` (re-exported) and a CONTRIBUTING.md row marked Unreleased; api-contract passes with it; `api_2_udp.sh` is 100755 again (`git update-index --chmod=+x`): the push of 11-14 had stored it as 100644 once more; The hub's scanned E2E lane now runs this image with `--text-from-record` and no ALTO (atrium-project task 7).
* **Checked:** the full suite, 1088 passed; the spec export; `compare` against the latest release: compatible at v2.0.0-beta.
* **Next:** the hub's second PR for #84, then the pins; then this PR. Hub: [plan of #84](https://github.com/ufal/atrium-project/blob/test/agent_dev_logs/plans/84.plan.md), "Status — round 6".
* **Not posted; not pushed.**
* **Merged 11-14** as #45 (`f9cb109`).

## 2026-11-16 — atrium-project#84 round 7: UserUnit in the TEITOK scale

* **Asked (K4TEL):** close the doc-schema-v2 gaps left at the `test` heads.
* **Done (local, not pushed):** `record_layout.py` passes a `pt` page's `canvas.user_unit` to the writer, and
  `teitok_alto._build_page_scale_map()` counts it in the `IMAGE_DPI` scale (D28; digital-convert now writes it); the
  README says the layout comes from the record on every route, ALTO only outside the pipeline (D24).
* **Checked:** the full suite (1090 passed).
* **Detail:** `plans/doc-schema-v2.plan.md`, "Status — round 7"; hub: [plan of #84](https://github.com/ufal/atrium-project/blob/test/agent_dev_logs/plans/84.plan.md).
* **Not posted; not pushed.**
* **Merged 11-16** as #46 (`425f4d9`).

## 2026-11-16 (night) — atrium-project#84 round 8: the meeting's follow-ups

* **Asked (K4TEL):** the follow-ups of #84 that the meeting decided and need no outside answer; per-repository archives.
* **Written here (not pushed):** entities of a record without geometry keep the record's line key; request rows in the record's names (old names still read). 1091 passed.
* **Detail:** `plans/doc-schema-v2.plan.md`, "Status — the meeting's follow-ups"; hub: [plan of #84](https://github.com/ufal/atrium-project/blob/test/agent_dev_logs/plans/84.plan.md), "Status — round 8 (implemented)".
* **Not posted; not pushed.**
* **Merged 11-16** as #47 (`c5c9525`).

## 2026-11-19 (round) — the threads since 16 November, Ronald's answers, the pilot dates

* **Asked (K4TEL):** the log round of 11-19: `test` heads, open issues' threads and the ARÚP issues they link.
* **Fetched:** `test` = `master` = `c5c9525` (no change since #47, 11-16); the hub `a7e440b`, `v1` = `02cbd01`.
* **Found:**
  * #7: motyc's comment of 11-10 20:45, missed by the earlier refreshes: custom NER stays an S4 item (spring 2027);
    the decision-model option parked with atrium-project#83. #18: no change.
  * aiscr-docs-pipeline#4 (this step; motyc, 11-12): layout from the record and docproc, as #45 and #46 built.
    Ronald's answers (11-17) change nothing here.
  * D35 holds: UDPipe and NameTag outputs are not published until atrium-project#78; AMČR's storage contract (11-19)
    needs LINDAT's terms before production.
  * `scheduled-smoke.yml` (weekly) and `lindat-daily.yml` (daily) are scheduled runs; the first is dropped under the
    agreement of 11-12, the second asked first (atrium-project#40).
* **Written here:** `digests/7.digest.md`; `plans/doc-schema-v2.plan.md` ("Status — 11-19"); the hub links
  `doc-schema-v2.*` → `84.*`; `Merged` lines on the entries of 11-13 to 11-16; this header. Removed: the pairs of #41
  and #42 (closed; nothing outside the logs cites them).
* **Next:** the release batch (atrium-project#77); the CI-trigger PR (atrium-project#40).
* Logs only; no code changed. Files delivered as full files.

## 2026-11-22 — atrium-project#79: documentation and CI triggers, merged as #48

* **Merged 11-22** as #48 (`11cad2a`), squash: this repository's documentation round for atrium-project#79 and the CI
  trigger change of atrium-project#40. Its last commit re-pinned the hub reusables to `fbffe25` (`v1`, the merge of
  atrium-project#93), so Workflow Policy Lint now refuses a branch push and a schedule outside `codeql` and
  `security`.
* **Checked after the merge:** the merged pull request's `docker.yml` run (its `closed` event) passed on the new
  reusable. `docs_check.py` and `runbook_check.py` pass on `test`.
* **Not yet in effect:** GitHub reads `schedule:` and `dependabot.yml` from the default branch, `master`, which still
  has the old workflows: `scheduled-smoke.yml` and `lindat-daily.yml` keep their schedules there, and Dependabot its
  version updates, until `test` is merged into it with the 2.0.0-beta release batch (atrium-project#77).
* **Follow-ups the PR left:** the service reports a record not written with the `detail` of an empty run; the
  `config_api.txt` comment says the filter also drops `Garbage` and `Inverted`; the committed samples carry CNEC
  labels, while the default model gives OntoNotes ones; the sample paradata are 2.0, with licence fields; the record
  reader's docstring calls a page without a canvas "a DOCX"; the service takes the record only, no docproc.
* **Written here (not pushed):** the `eval/lindat_probe.py` docstring: the LINDAT check runs when someone dispatches
  it ("LINDAT check (manual)") and opens no issue. Docstring only; `tests/test_lindat_probe.py` 21 passed, ruff clean.
* **Detail:** hub [plan of #79](https://github.com/ufal/atrium-project/blob/test/agent_dev_logs/plans/79.plan.md),
  "Where it stands — 2026-11-22";
  [plan of #40](https://github.com/ufal/atrium-project/blob/test/agent_dev_logs/plans/40.plan.md).
* **Not posted; not pushed.**

## 2026-11-24 → 2026-11-25 — v2.0.0-beta release prep (#49), the samples

* **PR #49** (`v2-beta-prep` → `test`, head `48c0e73`): `CITATION.cff` dated 2026-11-26; the 17 paradata 2.0
  samples removed; a record asked for and not written fails the service call (502) instead of an empty run;
  `tests/fixtures/teitok/CTX_projected.teitok.xml` projected again from the OntoNotes samples (CI green since
  `6eb38ac`); `data_samples/processing.log` ignored.
* **Samples, not done:** the cluster run of 11-25 (`48c0e73`) read 19 documents, 16 of them untracked in the cluster
  clone, and its summarize step failed on `CTX196006127`: two of the five paradata say `failed`, and `manifest.tsv`
  lists 19. The rerun on the three tracked documents also removes the two `_onto` duplicates and makes the
  annotation imports and `CTX_projected` again.
* **Open:** the service takes the record only, not docproc.
* **Addendum (11-25, evening):** the rerun is in (`e6f0788`): the three tracked documents only, `manifest.tsv`
  lists `CTX000000001`–`3`, and the five paradata are `completed` (runner `23b6315`, whose code is `6eb38ac`'s), every
  SHA-512 resolving. The outputs (`UDP`, `NE`, `UDP_NE`, `TEITOK`) came out byte-identical to the committed ones, so
  the annotation imports, `CTX_projected` and digital-convert's vendored TEITOK copy stand. The two `_onto`
  duplicates go with a deletion list, as #49's text says.
* Logs only; not pushed.

## 2026-11-27 — atrium-project#84: the non-A options prepared (ARÚP's answers pending)

* **1b:** the path keys of `api_1_manifest.sh`, `api_2_udp.sh`, `api_3_nt.sh`, `api_4_stats.sh`, `api_flexiconv.sh` move to `start --config-name`; `api_util/teitok_project.py` names `teitok_dir` and `record_dir`. The service's per-stage records in its zip lose their workspace paths too. Two tests (a stage 4 run, the projection step).
* **Checked:** 1093 passed (1090 at baseline); openapi regenerated; `bash -n` on the scripts (shellcheck not installed here).
* **Shared:** the re-vendored `atrium_paradata.py` (`name_only`, `start --config-name`, `RENDERED_PDF_DISTRIBUTION`), `atrium_document.schema.json` (H3 descriptions: the forced pages and the pages showing graphics) and `atrium_rocrate.py` (a docstring), byte-identical to the hub's; the pin moves to the hub's squash commit before the PR opens.
* **Not in the PR:** the committed samples, regenerated from the merged code before the tags.
* The change is `atrium-nlp-enrich.decisions-84.zip`, these logs `atrium-nlp-enrich.agent_dev_logs.zip`.
* Logs only; not pushed.

## 2026-11-27 (evening) — atrium-project#84: ARÚP's answers, #50 adjusted

* **ARÚP (comment 7, motyc 16:25):** 1(c): `config` holds only what shaped the output; inputs and outputs by name and
  SHA-512. 2(b): SHA-512 everywhere.
* **Decision 1:** `api_1_manifest.sh` … `api_4_stats.sh` and `api_flexiconv.sh` drop their folder and file keys
  (no `--config-name`, removed from the shared helper) and name their files with the shared CLI's `input`/`output`
  (several files or a folder per call); `teitok_project.py` likewise. The service's per-stage records follow.
* **Samples** regenerated on LINDAT with the pinned models: the annotations are the same; the TEITOK `<change when>`
  dates and the CSVs' line ends (CRLF, as the writer writes them) differ. The five paradata files of 11-25 give way to
  this run's five; the projected TEITOK fixture follows the sample. `summary_ne_counts.csv` stays out (removed 02-25)
  and is named in the paradata like the stages' TEMP texts.
* **Verified:** 1094 passed, 17 skipped; ShellCheck on the five scripts.
* Not pushed.

## 2026-11-28 — atrium-project#84: merged, v2.0.0-beta released

* **Merged:** #49 (release prep, `3efdb90`, 11-25) and #50 (`d20502d`, 11-28: ARÚP's answers, decision 1), squash.
  Before the merge #50 was re-pinned to the hub's `ff0a8ea` (`v1`, atrium-project#95's merge; 10 references) and got
  its samples.
* **Released:** `v2.0.0-beta` on `328da74` (#50 plus `CITATION.cff` `date-released: 2026-11-28`), published 11:44 UTC,
  immutable, "Record Schema 2.0 update of `atrium_document`", the curated notes above the generated part. Release run
  46140962382 green: tests, smoke, build and push with Trivy, the CVE gate and the promotion to the scanned digest,
  the OpenAPI checks, the assets (`images.json`, `openapi.json`). `master` = `test` = the tag; `CITATION.cff`,
  `service/openapi.json` and `para_config.txt` say 2.0.0-beta.
* **Samples:** the four stages and the run summary made again on the cluster (LINDAT UDPipe and NameTag); runner
  `f6755d9`, #50's head before the sample commit, whose code is the tag's.
* **Not yet, in the hub:** both E2E lanes on the `2.0.0-beta` images; the chain sample (`fixtures/chain/CTX000000003`)
  re-run at this tag, since its paradata name #84's PR heads; `doc-schema-v2`'s tag, asked of motyc on
  atrium-project#84.
* Logs only; not pushed.

## 2026-11-28 (later) — atrium-project#84 / #10: the command line and the service on record 2.0, once more

* **Asked (K4TEL):** after the release, the command line and the service aligned once more on record 2.0 and
  paradata 3.0; `agent-skill` aligned with `test`.
* **Changed:** `run_pipeline.py --force` still runs the stages after a failed one, but exits with the
  first failed stage's code (it exited 0 while the merged paradata said `failed`). The service's paradata name the
  TEITOK by the SHA-512 of the file's own bytes (`PipelineManager.collect_teitok` decodes the bytes, no newline
  translation), as the command line's do.
* **Kept, documented:** `--strict-empty` stays off on the command line: a resumed batch legitimately skips every
  document, while the service never resumes and always passes it.
* **Tests:** the `--force` exit code; the TEITOK bytes with CRLF line ends. 1096 passed, 17 skipped.
* **Pushed (11-29):** #51 (`v2-beta-post` → `test`) and #52 (`agent-skill-v2-beta` → `agent-skill`), with the hub's
  atrium-project#96 (atrium-project#84); #52 got a follow-up commit for the deletions the first one missed. The
  `gh-pages` card is deployed. CI: checks green on the first commits.

## 2026-11-30 — atrium-project#84 file names; #16, #14

* **atrium-project#84:** `atrium_paradata.py` (file names `<run_id>-<8 hex>_<program>.json`, the state file
  `.state_<same stem>.json`); `docs/reference/paradata.md`, `docs/reference/outputs.md`, `docs/usage.md`.
* **atrium-project#16:** `.gitattributes` keeps `agent_dev_logs/` out of the release archives.
* **atrium-project#14:** `.coveragerc` floor 70 (the test lane measured 83.62 % on 11-29).
* **Tests:** the suite (`-m "not slow" --cov`) 1095 passed, 17 skipped, coverage 83.56 % (floor 70); ruff clean;
  `tools/docs_check.py` OK.
* **Not pushed;** no release. Per-PR archives with their descriptions delivered.

## 2026-12-01 (A2) — #53: v2.0.1-beta

* Built on `2d0b6f5`, the re-pin commit that points the hub's reusables at `v1` = `8d0742d`
  (atrium-project#98).
* `CITATION.cff` 2.0.1-beta, `date-released` 2026-12-02 (the planned tag day); `para_config.txt` `v2.0.1-beta`;
  `service/openapi.json` re-exported (`info.version` only).
* `CONTRIBUTING.md`: the Unreleased row is now v2.0.1-beta, with this PR's changes added.
* **Checks:** the suite (`-m "not slow" --cov`) 1095 passed, 17 skipped, coverage 83.60 % (floor 70);
  `check_version.py --tag v2.0.1-beta --require-tag` OK; the hub's `workflow_lint.py` OK.
* **Not pushed.**

## 2026-12-02 — v2.0.1-beta, round 5: fail-fast all through, TEITOK tools' provenance

* **The 2.1.0 work folded into v2.0.1-beta** (decided 12-01): the D13 sweep's nlp-enrich findings (1, 10–17, 19, 28,
  29, 31), #67 R2 and the run-summary name. Implemented by a delegated agent, reviewed here.
* **Fail-fast:** an empty UDPipe chunk, an unwritable TEITOK, NameTag tags that do not match the words one to one,
  and errors in the per-document or summary tables fail the document; nothing is written for it. A layout that
  cannot be carried in full fails with exit 5 (`doc_identity.LayoutError`); the service answers 422 on the
  `[layout] NOT USABLE` line, a plain exit 5 stays 500. Non-UTF-8 uploads are refused (422). The batch
  `--document-json-out` refuses several inputs without a doc_id (exit 2); merged paradata that cannot be written
  exit 1 (`[paradata] NOT WRITTEN`, the service 500); an unreadable record answers 500. A resumed `api_4_stats.sh`
  rebuilds the skipped documents' summary rows; `api_2_udp.sh` logs its resume skips. flexiconv: no text → exit 1,
  no settings → exit 2, failures recorded as failed; the project stage exits 2 on a TEITOK it did not write.
* **#67 R2:** the ZIP answer carries `paradata/<doc_id>.create-action.json`; `/rescale` and `/project_record`
  answer with `paradata` and `limits_applied`; `fix_teitok_bboxes.py` writes `<doc_id>.create-action.json`
  (`service/rescale.transform_action`, shared: the script cannot import the FastAPI app). Changed here after review:
  no `trimmed` `page_extent` note on a success; atrium_limits records only `sampled` and `split`, so clamped
  coordinates stay counted in `clamped` and the TEITOK `<change>`, and `limits_applied` is empty.
* **Run summaries:** `<run_id>-<8 hex>_nlp-enrich_pipeline-run.json`, written under a temporary name and renamed
  from the record's own `run_id` and `run_uuid` (canonical `merge_run_paradata` untouched).
* **CI:** `max-skips: 17` in `docker.yml` and `release.yml`; `security.yml` lost its dead `release:` trigger.
* **Open (for #84 and later):** no non-failing paradata effect exists for clamped box geometry; the TEITOK writer
  still clamps its own out-of-page coordinates with a warning; tokens still only warn below 90 % alignment.
* **Checks:** the suite 1136 passed, 17 skipped, coverage 84.40 % (floor 70); ruff clean; `service/openapi.json`
  re-exported (additive: `paradata` and `limits_applied` on `RescaleResponse` and `ProjectRecordResponse`).
* **Not pushed.**

* `date-released` is 2026-12-03, the planned tag day (was 2026-12-02).
* `docs/reference/outputs.md` says the samples come from release 2.0.0-beta, with the run summary under that
  release's name (the hub's release-docs checklist).

## 2026-12-03 — atrium-project#84: boxes off their page, unaligned tokens (`v2-beta-d13`)

* **The open items of round 5,** decided with the user on 12-02: no new paradata effect; a coordinate off its page by
  more than `page_boxes.SNAP_TOLERANCE` (1 unit, the rounding of a scale) fails, a smaller overshoot is snapped and
  noted in the TEITOK `<change>`.
* **`api_util/page_boxes.clamp_box`** raises `BoxOffPage` (a `LayoutError`): `/rescale` answers 422,
  `fix_teitok_bboxes.py` exits 5 and rewrites nothing for that file (no CreateAction). Both used to clamp to the edge.
* **The TEITOK writer** (`teitok_alto._Coords`): the same rule for negative coordinates (margins under
  `BBOX_ORIGIN=printspace`) and, where the page extent is known, past it; decided before the file is opened, so stage 4
  exits 5 through the existing `LayoutError` path. Snapped coordinates go into a `<change type="snapped">`; the stderr
  warning is gone.
* **Alignment below `MIN_ALIGNMENT` (90 %)** raises `LayoutError`, as the out-of-order case does; it printed a warning.
* **Tests:** rescale (snapped, refused, 422), the fix script (exit 5 with the file unchanged, a one-unit snap), the
  writer (margin content refused, a one-unit snap recorded), alignment below 90 %. The changed tests fail on
  v2.0.1-beta. Stale docstrings that called the clamped coordinates `limits` are fixed.
* **Docs:** `how-it-works.md`, `usage.md`, `reference/paradata.md`, `reference/teitok.md`, `service/README.md`;
  `service/openapi.json` re-exported (description only); the CONTRIBUTING row for the next release.
* **Checks:** the suite 1141 passed, 17 skipped (max 17), coverage 84.46 %; ruff clean.
* **Not pushed.**

## 2026-12-04 — atrium-project#84, #7: docs

* **Asked (the user, 12-03):** close what the audit of the open issues found (atrium-project#67 as the umbrella).
* **Changed:** `service/README.md`'s 422 row names a `/rescale` that would put a box off its page;
  `fix_teitok_bboxes.py`'s docstring no longer says boxes are clamped; `docs/reference/paradata.md`: one action,
  two distributions (#84); README and `annotation/README.md`: a domain NER model is an S4 item, not decided (#7);
  the vendored `atrium_limits.py`; the CONTRIBUTING `v2.0.2-beta` row.
* **Tests:** 1141 passed, 17 skipped.
* **Not pushed.**

## 2026-12-04 — v2.0.2-beta prepared

* **Asked (the user, 12-04):** release notes for the tools ready to tag, and the version bump.
* **Merged before it:** #55 and #57 (the `v2-beta-d13` round and the audit round).
* **Changed:** `CITATION.cff` (`2.0.2-beta`, 2026-12-04), `para_config.txt`, `service/openapi.json`
  re-exported (the version only). The CONTRIBUTING `v2.0.2-beta` row: the audit round's text had gone into the
  Status column; it now follows the d13 text in Highlights, and Status is empty, as for a released row.
* **Checks:** `check_version.py --tag v2.0.2-beta --require-tag` passes; the fast suite passes.
* **Not pushed.**

## 2026-12-04 — the research split: experiments leave `test` for the `research` branch

* **Asked (the user, 12-04):** the default branches carry the production tool only; experimental code and docs
  live on a `research` branch in every tool repository (motyc on atrium-keyword-extract#2, `7411504181`; the user,
  `7411736657`). Here: the NER annotation tools.
* **Moved to `research`:** `annotation/` (the Label Studio and Doccano set-up, `GUIDELINES.md`, the label scheme in
  XML and JSON, the four converters, `data_samples_converted/`), `tests/test_annotation_kit.py`,
  `tests/test_annotation_converters.py`.
* **Stays:** `api_util/ner_types.py` `ARCHAEO_TO_CONLL` and the `@archaeo` handling (the TEITOK format contract);
  the pipeline, the service, flexiconv, `eval/lindat_probe.py`.
* **Docs:** README (limits, documentation map), `docs/how-it-works.md`, CONTRIBUTING (the documentation table; the
  `research` row and section under Branches; the `v2.1.0-beta` row), `.env.example`, `.gitignore`,
  `tests/test_docs.py`; the status of plans 7 and 18.
* **Branch:** `research` is cut from `test` before this pull request merges; afterwards it records the merge with
  `git merge -s ours origin/test`, so later syncs from `test` keep the kit. Nothing on `research` is merged into
  `test`.
* **Not pushed.**

## 2026-12-06 — the research split's pull request (#59): the record schema of the hub's `0ba471d`

* **Found:** #59 moves the hub pin to `0ba471d` and re-vendors `atrium_document.schema.json`, `atrium_rocrate.py` and
  `tests/test_atrium_rocrate.py` (atrium-project#104: the further vocabulary terms of a line,
  `additional_categories` and `additional_category_ids`; keyword-extract#2), but `service/openapi.json` was not
  re-exported: `build / test`, the API image's smoke and the meta-contract lane failed on the stale spec.
* **Changed:** `service/openapi.json` re-exported; the CONTRIBUTING `v2.1.0-beta` row says the record schema accepts
  the further terms.
* **Checks:** the meta-contract lane (`requirements-test.txt` alone): 37 passed. The test lane
  (`requirements.txt`, `requirements-test.txt`): 1126 passed, 17 skipped (`max-skips` 17), coverage 85 %.
* **Not pushed.**

## 2026-12-06 — `research` takes fixes from `test` file by file

* **Found:** after #59, CONTRIBUTING says to bring fixes into `research` with `git merge origin/test`, which replays
  #59 and deletes the annotation kit there. Recording the split first (`git merge -s ours origin/test`) does not hold
  either: a later `git pull --rebase`, or an IDE update set to rebase, drops that merge and replays #59 the same way
  (reproduced on a throwaway branch).
* **Changed:** CONTRIBUTING, the `research` section and the branch diagram: fixes are taken from `test` file by file,
  never merged or rebased; the hub's research-branches section gives the commands.
* **Branch:** `research` is still `1bcd430`, with every file. Its first sync takes the hub pin, the record schema,
  CONTRIBUTING and the logs by name, and keeps its own `.env.example`, `.gitignore`, README, `docs/how-it-works.md` and
  `tests/test_docs.py`; checked on a throwaway branch: no file deleted, and a rebase afterwards changes nothing.
* **Not pushed.**

## 2026-12-06 — before 2.1.0-beta: the annotation kit linked where it is

* **Asked (the user, 12-06):** review `test`, `master` and `research` and close the gaps before 2.1.0-beta; `research`
  never tracks `test` and takes the files `test` updated by name at each tag release.
* **Found:** #59 merged; `test` = `3aa093d` (with the docs commit after it), `master` = `5b67e3a` (the release pull
  request closes the gap); `research` (`c767c1f`) synced from `3aa093d` by file, no file lost, no old pin. Nothing in
  the repository linked the kit on `research`; digest 18 still said the kit's housekeeping was "on `test`".
* **Docs:** the README's "On the `research` branch" section links the kit and its guidelines; the `v2.1.0-beta` row
  links the branch; CONTRIBUTING's research section says how it is synced.
* **Logs:** Status lines in digests 7 and 18; refresh notes in plans 7 and 18.
* **The sync at each tag:** the pull request carries this repository's script, rehearsed with this branch standing in
  for `v2.1.0-beta`.
* **Not pushed.**

## 2026-12-09 — atrium-project#84 Q23: the job crate through every call that returns paradata

* **Asked (the user, 12-08/09):** every service operation that returns paradata takes and returns the hub's job
  crate (one block per service, merged into `paradata/<distribution>`). The CLI and the service must give the same
  provenance.
* **Done (not pushed):**
  * The shared modules are re-vendored from the hub's #84 Q23 commits.
  * `paradata_job` is taken by `/enrich`, `/jobs` (returned by `GET /jobs/{id}/result`), `/rescale` and
    `/project_record` as a form part, and by `/enrich_text` as a JSON member. It is checked before any work, and the
    crate comes back with the call's run in nlp-enrich's block.
    * With `format=zip` it is the member `paradata/<doc_id>.paradata-job.json`, next to the action.
    * A bare XML answer (`/rescale`, `/project_record` with `format=xml`) cannot carry it, so that request is
      refused (422 `invalid_paradata_job`). A part that is not a job crate also gets 422; a re-run under
      `ATRIUM_PARADATA_JOB_ON_RERUN=fail` gets 409, which the four synchronous operations declare (a `/jobs` job
      ends `failed` with that reason).
    * `service/openapi.json` is re-exported.
  * **Found and fixed:** the pipeline a request starts inherited the service's whole environment. So
    `ATRIUM_PARADATA_JOB` set on the service would have added every request's runs to one file. `_stage_env` now
    removes it. The hub's matching fix: a run that writes no paradata file joins only a job crate it is given.
  * `.env.example` documents `ATRIUM_PARADATA_JOB` and `ATRIUM_PARADATA_JOB_ON_RERUN`.
  * Docs:
    * `service/README.md`: the field, the zip member, the errors and the setting;
    * `docs/reference/paradata.md`: a new "The document's job crate" section;
    * `docs/usage.md`: the merged record's own `inputs` and `outputs`;
    * the CONTRIBUTING `v2.1.0-beta` row.
* **Tests:**
  * 11 in `tests/test_api_contract.py`, covering each operation, the zip, `/jobs`, the refusals, the re-run policy
    and the environment;
  * one in `tests/test_run_pipeline.py`: the merged record names the run's own inputs and outputs and replaces its
    stages in the job crate.
  * The fast lane gives 1182 passed, 17 skipped.
* **Not pushed;** the pins move after the hub merges.

## 2026-12-14 — atrium-project#84: ARÚP's answers of 13 December

* **Answered (motyc, 12-13, [atrium-project#84](https://github.com/ufal/atrium-project/issues/84#issuecomment-7677181580)):**
  2 (a), no invented content on a real id; 4 (a), AMČR stores the record as the builder writes it; 5 (a), physical
  page numbers only; 6 (a), the original's name is whatever the workflow passes in.
* **Built (not pushed):**
  * `/enrich`, `/enrich_text` (a member) and `/jobs` take `original_name`; the paradata name the upload and its
    `alto` part by it (`original` without one; 422 `invalid_original_name`). `service/openapi.json` re-exported,
    `service/README.md`, the CONTRIBUTING row.
  * The `two_column` record fixture is numbered `1`/`2` (it was `i`/`ii`), and its tests follow; one test id is
    the synthetic `CTX000000042`.
  * The shared modules re-vendored.
* **Checked:** `/enrich`'s answer gives the stored bytes back (`record_from_answer.py`). The fast lane gives 1193
  passed, 17 skipped; ruff is clean.
* **Not pushed;** the pins move after the hub merges.

## 2026-12-14 — v2.1.0-beta prepared (atrium-project#77)

* **Asked (the user, 12-14):** the release check before the pilot handover, and the version bump for the tag.
* **Merged before it:** the research split, the job crate, ARÚP's answers of 13 December (atrium-project#84), all on
  `test` with green checks; the hub's `v1` (`a27c78f`) pinned, the shared modules identical to the hub's.
* **Changed:** `CITATION.cff` (`2.1.0-beta`; `date-released` is the tag day), `para_config.txt`, `service/openapi.json`
  re-exported (the version only). The CONTRIBUTING `v2.1.0-beta` row: Status empty, as for a released row.
* **Checks:** `check_version.py --tag v2.1.0-beta --require-tag` passes; the fast suite gives 1192 passed, 17 skipped.
* **Not pushed;** the tag waits for motyc's agreement on atrium-project#77.

## 2026-12-14 — the shared modules re-vendored for docproc 1.1 (ARUP-CAS/aiscr-docs-pipeline#21, #22)

* The hub's docproc 1.1 change, copied as it is: `atrium_page_selection.py` reads 1.1's routing (`forced`,
  `atr_pages`, `select_pages(..., assembled=)`); `atrium_paradata.py`/`atrium_rocrate.py` name the ATR's docproc of
  the forced pages `docproc-atr` (not stored); the record schema's and the service's wording of the routing.
  `service/openapi.json` re-exported (descriptions only). No logic of this tool changes.
* **Not pushed;** the hub pins move with the copies once the hub commit exists.

## 2026-12-15 — tool ids of unreleased builds (ARUP-CAS/aiscr-docs-pipeline#13)

* **Re-vendored from the hub:** `atrium_rocrate.py` and `tests/test_atrium_rocrate.py`. A run's tool is its release
  page only for a released version; a build whose version names its commit (`git-<sha>`, `0.1.0.dev0+<sha>`) is
  `<repository>/tree/<sha>`, any other development version its repository. The cluster run of 15 December had named
  the ATR's dev build and the hub's assemble step by release pages that do not exist. No logic of this tool changes.
* **Not pushed;** the hub pins move with the copies once the hub commit exists.

## 2026-12-15 (second round) — before v2.1.0-beta: the ATR's run in the job crate

* **Re-vendored from the hub:** `atrium_paradata.py`, `atrium_rocrate.py` and `tests/test_atrium_rocrate.py`.
  `atrium_rocrate.py --job-add-atr CRATE --atr-output FILE [--atr-stored] [--original-sha512 HEX]` adds the open
  ATR's run to a document's job crate from the ATR's own RO-Crate (`atrium_paradata.atr_run_record`): the ATR and
  its components with their own licences, a dated run, the original by name and SHA-512, and the exact bytes it
  wrote as `atr/docproc-json` (stored) or `docproc-atr` (not stored). The stored docproc's paradata no longer name
  an "unidentified" ATR run (aiscr-docs-pipeline#13).
* **Release row:** `CONTRIBUTING.md`'s `v2.1.0-beta` row names the docproc 1.1 and ATR work.
* **Not pushed;** the hub pins move with the copies once the hub commit exists.
