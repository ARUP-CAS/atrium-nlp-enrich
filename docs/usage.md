# Using nlp-enrich

For users and integrators who want to run it. This page shows how to set it up, call the service and run the
pipeline from the command line. It also covers the exit codes, putting the result into a TEITOK project, converting
other input formats and fixing boxes that do not line up. What each stage does: [how it works](how-it-works.md).

On this page:

- **Get started:** [install and configure](#install-and-configure) · [call the service](#call-the-service) ·
  [run it in Docker](#run-it-in-docker)
- **Run the pipeline from the command line:** [run the stages by hand](#run-the-stages-by-hand) ·
  [run the whole pipeline](#run-the-whole-pipeline-run_pipelinepy): [what the runner does](#what-the-runner-does),
  [resume an interrupted run](#resume-an-interrupted-run), [read the exit codes](#exit-codes)
- **Work with the result:** [import it into a TEITOK project](#importing-into-a-teitok-project) ·
  [convert other input formats with flexiconv](#convert-other-input-formats-with-flexiconv)
- **Compare the two ways to run it:** [the command line and the service](#the-command-line-and-the-service)
- **Fix a problem:** [troubleshooting](#troubleshooting): [fix boxes that do not line up](#fixing-bounding-box-alignments),
  [rewrite files from an older format](#rewrite-files-from-an-older-format), [find out why a run stopped](#when-a-run-stops)

## Install and configure

Python 3.11, the version the images and CI use.

1. Create and activate a new virtual environment in the project directory.
2. Install the required Python packages:

   ```bash
   pip install -r requirements.txt
   ```

   To run the REST API service, install its requirements too:

   ```bash
   pip install -r service/requirements.txt
   ```

3. Review and update [config_api.txt](../config_api.txt) with your paths and API settings
   ([configuration](configuration.md)).

Every run sends the text to LINDAT's UDPipe 2 and NameTag 3 services over HTTPS, or to the instances `UDPIPE_URL`
and `NAMETAG_URL` name ([backing service endpoints](configuration.md#backing-service-endpoints)). Without them a run
stops with exit code 6 or 7 ([Exit codes](#exit-codes)).

## Call the service

[service/README.md](../service/README.md) is the reference: the endpoints, the layout inputs, the response, the
limits, the errors and the OpenAPI contract. In short:

```bash
python -m service.api                  # PORT / HOST; default 0.0.0.0:8000; leave it running
# from a second terminal:
curl -s -X POST localhost:8000/enrich -F "document_json=@tests/fixtures/record_layout/two_column.document.json"
curl -s -X POST localhost:8000/enrich -F "file=@data_samples/DOC_LINE_CATEG/CTX000000001.csv" \
     -F "alto=@data_samples/ALTO/CTX000000001.alto.xml"           # a table with its ALTO, for research use
curl -s -X POST localhost:8000/rescale -F "file=@data_samples/TEITOK/CTX000000001.teitok.xml" \
     -F width=827 -F height=1170                                  # no LINDAT needed
```

`/enrich` takes the document's ATRIUM record, which gives the text and the layout, as the AMČR pipeline sends it. For
research and batch use it also takes a table, a `.txt` or a converted TEITOK file, optionally with the ALTO of a
table's pages. `/jobs` runs the same as a background job. `/rescale` and `/project_record` transform a finished
TEITOK file without running the pipeline.

## Run the stages by hand

A batch run over line tables, for research collections, is divided into sequential steps, each responsible for one
part of the enrichment. Step 1 happens in [atrium-ocr-postprocess](https://github.com/ufal/atrium-ocr-postprocess)'s
batch pipeline; step 2 is this repository's four stage scripts. [run_pipeline.py](#run-the-whole-pipeline-run_pipelinepy)
runs them all with one command.

### Step 1: prepare tables of text lines

If you already have a directory of CSV (XLSX) tables with a `text` column, skip step 1 and go to step 2.

The input tables come from atrium-ocr-postprocess's batch pipeline, which reads OCR output and other text-bearing
files into per-document line tables in its `DOC_LINE_CATEG/` directory, which `INPUT_TABLES_DIR` points at by default.
Each CSV (XLSX) file corresponds to a document and has a row for each line, with page and line number columns for the
proper ordering (`page_num` and `line_num`):

```
DOC_LINE_CATEG/
├── document1.csv
├── document2.csv
└── ...
```

with each file structured like the synthetic sample
[data_samples/DOC_LINE_CATEG/CTX000000001.csv](../data_samples/DOC_LINE_CATEG/CTX000000001.csv) (columns abridged
here):

```
file,page_num,line_num,text,split_ws,split_we,lang,lang_score,perplex,…,categ,…
CTX000000001,1,1,Výzkumná zpráva č. 1/2024 — Hradiště u Horní Mezí,,,ces,1.0,58.0,…,Clear,…
CTX000000001,1,2,Terénní výzkum provedl Jan Novotný v červnu 2024.,,,ces,1.0,42.5,…,Clear,…
CTX000000001,2,1,Nalezená keramika pochází z raného středověku.,,,ces,1.0,51.0,…,Clear,…
...
```

where `split_ws` and `split_we` are the two parts of a word split across lines: its start at the end of the line,
and its end at the start of the next. The `lang` and `lang_score` columns give the detected language and its confidence score, while `perplex`,
`categ` and the other quality columns add metadata about the text classification. Only `text` is required; a
`page_label` column, when present, becomes `<pb n>` in TEITOK. The record's names are read too: `page_index` as
`page_num`, `line` as `line_num`, and, beside `page_index`, `page` as the label; without `page_index`, a numeric
`page` is the page number, as before. A byte-order mark at the start of a CSV is fine.

Every row with text is enriched, whatever its `categ`. With `SKIP_UNTRUSTWORTHY_LINES=true` in
[config_api.txt](../config_api.txt), or `run_pipeline.py --skip-untrustworthy-lines`, the rows whose `categ` is
`Trash` are left out; the service's `skip_untrustworthy_lines` does the same. A record sent as the text is filtered
always: its `Trash` and `Empty` lines are left out.

### Step 2: extract named entities and CoNLL-U

This step performs the NLP analysis with the external LINDAT/CLARIAH-CZ APIs, producing Universal Dependencies
(CoNLL-U) and named-entity recognition (NER) data. It is split into modular shell scripts to handle large-scale
processing, text chunking and API rate limiting. Run them in sequence; each sources
[config_api.txt](../config_api.txt) for its configuration.

#### 1. Generate manifest

```bash
./api_1_manifest.sh
```

* **Input:** the tables and plain-text files in `INPUT_TABLES_DIR` (`*.csv`, `*.xlsx`, `*.txt`; in a text file a
  form feed starts a page), read by [api_util/line_inputs.py](../api_util/line_inputs.py) as the service reads an
  upload. Any other file there is named on stderr and in the paradata as skipped; a TEITOK file is read from
  `TEITOK_FLEXICONV_DIR` with `FLEXICONV_ANNOTATE=true` ([below](#annotating-converted-documents-flexiconv_annotate)).
* **Output:** `<OUTPUT_DIR>/manifest.tsv`, and per document `TEMP_TXT_DIR/<doc_id>.txt` (one line per table row)
  with `TEMP_TXT_DIR/<doc_id>.rows.tsv` next to it: the page, line, page label and text of every line.

The manifest lists the documents to be processed in the next steps, one per row: **file**, **page** (the page count)
and **path** of its text file, under a header line. The example [manifest.tsv](../data_samples/manifest.tsv) comes
from a larger run without its header, so most of its documents are not in this repository. To see how many documents
a run will process (the rows of the manifest, without its header line):

```bash
tail -n +2 <OUTPUT_DIR>/manifest.tsv | wc -l
```

#### 2. UDPipe processing (morphology and syntax)

```bash
./api_2_udp.sh
```

* **Input:** `<OUTPUT_DIR>/manifest.tsv` and the text files it lists (`TEMP_TXT_DIR/<doc_id>.txt`).
* **Output:** `<OUTPUT_DIR>/UDP/*.conllu` (intermediate per-document CoNLL-U files), each with its
  `<doc_id>.rows.tsv` copied next to it.

To see how many documents have been processed into CoNLL-U files (each file corresponds to a document):

```bash
ls -l <OUTPUT_DIR>/UDP/*.conllu | wc -l
```

The example output directory [UDP](../data_samples/UDP) contains per-document CoNLL-U files.

You can launch the next step when a portion of the CoNLL-U files is ready, without waiting for the entire input
collection to finish. Relaunch it after all CoNLL-U files are ready, to process the files created after the
previous run began.

#### 3. NameTag processing (NER tags)

```bash
./api_3_nt.sh
```

* **Input:** `<OUTPUT_DIR>/UDP/*.conllu` and their `.rows.tsv`.
* **Output:** `<OUTPUT_DIR>/NE/*/*.tsv`, NE-annotated per-page files: `<doc_id>-P.tsv` holds the tokens of page P;
  a sentence that runs over a page is split between two files, in order.

To see how many documents have been processed into TSV files (each subdirectory corresponds to a document):

```bash
ls -l <OUTPUT_DIR>/NE | wc -l
```

The example output directory [NE](../data_samples/NE) contains per-page TSV files with NE annotations. The tags are
the labels of the configured NameTag model (`MODEL_NAMETAG`): OntoNotes 5 for the default multilingual model,
[CNEC 2.0](https://ufal.mff.cuni.cz/~strakova/cnec2.0/ne-type-hierarchy.pdf) for the Czech one.

#### 4. Generate statistics

```bash
./api_4_stats.sh
```

What it reads and writes: [stage 4 inputs and outputs](reference/outputs.md#stage-4-inputs-and-outputs); its flags:
[Stage 4 output flags](configuration.md#stage-4-output-flags). To check the result:

```bash
ls <OUTPUT_DIR>/UDP_NE | wc -l            # documents with a .csv and a .conllu
ls <OUTPUT_DIR>/UDP_NE/*/*.csv | wc -l    # documents processed into tables
ls <OUTPUT_DIR>/TEITOK/*.xml | wc -l      # .teitok.xml documents written
```

The example output directories [UDP_NE](../data_samples/UDP_NE) and [TEITOK](../data_samples/TEITOK) hold the
results for the three sample documents; the whole tree is in [output structure](reference/outputs.md#output-structure).

## Run the whole pipeline (`run_pipeline.py`)

While each stage can be launched by hand, [run_pipeline.py](../run_pipeline.py) chains them end to end and merges
every per-stage paradata JSON produced during the run into a single `pipeline-run-merged` record.

The stage scripts run `python3` from `PATH`. Started from a virtual environment (`venv/bin/python run_pipeline.py`,
no activation needed), the runner puts that environment's `bin` first for them. Before the first stage it checks
that this `python3` can import what the stages need (`requests` for UDPipe and NameTag, `lxml` for the TEITOK gate).
If it cannot, the runner stops with exit code `3`, names the interpreter and the missing package, and gives the
`pip install` that fixes it.

```bash
# Full core run: api_1 → api_2 → api_3 → api_4
python3 run_pipeline.py

# Run only a subset of the core stages (canonical order is always enforced)
python3 run_pipeline.py --stages udp nt

# Resume after an interruption: start from a chosen stage, skip every earlier one
python3 run_pipeline.py --start-from nt

# Skip individual stages (re-run only NER + stats, leave manifest/UDPipe as-is)
python3 run_pipeline.py --skip-manifest --skip-udp

# Clear stale .state_* checkpoint sidecars from PARADATA_DIR before running
python3 run_pipeline.py --clean-state

# Force execution: bypass missing dependency checks and ignore individual stage failures
python3 run_pipeline.py --force

# Validate configuration and resolve the plan without running anything
python3 run_pipeline.py --dry-run

# Print the resolved config + stage plan as JSON (for wrappers / healthchecks)
python3 run_pipeline.py --print-config json

# Add this run's entities to an ATRIUM document record: one document per run, so with several inputs in
# INPUT_TABLES_DIR the runner refuses it before any stage (exit code 2)
python3 run_pipeline.py --document-json CTX.document.json --document-json-out CTX.document.json

# Enrich the record's own lines (the record is then also the layout, and its lines get lemma, upos, feats and
# teitok_ref): written as <doc_id>.csv into INPUT_TABLES_DIR first, and left there; an existing file of that name
# is never replaced
python3 run_pipeline.py --document-json C-1.document.json --document-json-out C-1.document.json --text-from-record

# Leave out the rows ocr-postprocess categorised Trash
python3 run_pipeline.py --skip-untrustworthy-lines
```

The runner reads the **same** [config_api.txt](../config_api.txt) that the shell stages source, so Python and Bash
always agree on `OUTPUT_DIR`, `PARADATA_DIR`, and the input/output paths. `python3 run_pipeline.py --help` lists
every option. The runner never re-implements stage logic. It shells out to the same
[api_1_manifest.sh](../api_1_manifest.sh) … [api_4_stats.sh](../api_4_stats.sh) scripts and the same
[config_api.txt](../config_api.txt) you can run by hand, so anything documented for those stages (resume behaviour,
output flags, …) applies unchanged under the runner.

### What the runner does

1. **Resolves config** from [config_api.txt](../config_api.txt) (with `$VAR` / `${VAR}` expansion).
2. **Runs each stage in order**, spacing stage starts by ≥ 1.1 s. The stages' paradata files never collide: each
   name carries the stage's start time and the first 8 hex digits of its run id
   (`YYMMDD-HHmmss-<8 hex>_nlp-enrich.json`).
3. **Collects** the paradata JSON each stage writes, scoped to **this run only** (paradata files that already
   existed before the run are never merged).
4. **Merges** all per-stage records into one `<PARADATA_DIR>/YYMMDD-HHmmss-<8 hex>_nlp-enrich_pipeline-run.json` via
   `atrium_paradata.merge_run_paradata`, named like the stages' files after its own run id, so two runs that merge in
   the same second keep both records. If it cannot be written, the run fails with exit code `1`, and stdout ends with
   `[paradata] NOT WRITTEN`. It names the run's own `inputs` and `outputs` (what the run read from outside and
   the outputs no later stage read), and with `ATRIUM_PARADATA_JOB` set it takes its stages' place in the job
   crate ([paradata](reference/paradata.md#the-documents-job-crate)). The merged record tracks document-level
   statistics across the sequential pipeline (recording true throughput without inflating input counts). Its component list is the
   **union** of every stage's: the NameTag 3 and UDPipe 2 models in every core run, and flexiconv when it converted
   documents. The list describes what the run used, not the rights in the output:
   [licences](reference/licences.md).

### Resume an interrupted run

Long batches on constrained hardware are expensive to restart from scratch, so the runner lets you re-enter the
pipeline at any stage instead of redoing completed work. Recovery operates at two complementary levels.

**Document-level (automatic).** Stages 2–4 skip the documents whose output exists and record each one as skipped
("output already exists"), so simply re-running the same command picks up where the previous run stopped. Stage 4
still rebuilds the entity summary (`summary_ne_counts.csv`) with the rows of every document it skips.

**Pipeline-level starting points.** To skip whole stages, not just completed documents, the runner accepts explicit
entry points over the full stage order:

| Flag                   | Effect                                                                   |
|------------------------|--------------------------------------------------------------------------|
| `--start-from <stage>` | Run from `<stage>` onward; every earlier stage is skipped.               |
| `--skip-<stage>`       | Skip one named stage, run the rest.                                      |
| `--clean-state`        | Sweep stale `.state_*.json` sidecars from `PARADATA_DIR` before running. |

`<stage>` is one of `manifest`, `udp`, `nt`, `stats`, `project` (the canonical order; `project` needs
`--teitok-enrichment` to be part of the run). Each skip flag also has an equivalent `SKIP_<STAGE>=true` key that can
live in [config_api.txt](../config_api.txt) (e.g. `SKIP_MANIFEST=true`), so a habitual resume profile can be
persisted without retyping flags.

```bash
# UDPipe + NameTag already finished: resume at statistics
python3 run_pipeline.py --start-from stats

# Re-run only NER and statistics; keep the existing manifest and CoNLL-U
python3 run_pipeline.py --skip-manifest --skip-udp
```

Skipped stages are recorded under `skipped_stages` in the merged `..._nlp-enrich_pipeline-run.json` record, so a
resumed run remains fully auditable. An all-skipped run is treated as a **successful resume**, not an empty failure
(see [Exit codes](#exit-codes) below).

### Exit codes

The exit code is the runner's contract; the service maps it to an HTTP status
([service/README.md, How it works](../service/README.md#how-it-works)).

| Code | Meaning                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
|------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `0`  | All requested stages completed; nothing flagged.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| `1`  | A stage processed **nothing** despite having input and no resume, and `FAIL_ON_EMPTY=true` (the default). Also: a document failed a stage (for example UDPipe answered nothing for a part of its text, or NameTag tagged a different number of words); `--with-flexiconv` could not convert at least one document, or a converted document has no text; a record asked for with `--document-json-out` was not written (stdout ends with `[document-json] NOT WRITTEN`); the merged paradata could not be written (`[paradata] NOT WRITTEN`).          |
| `2`  | A required stage script was not found; or argparse refused an option (e.g. `--lang de`). Also a requested step that cannot run: `--document-json-out` with several inputs (refused before any stage), `--with-flexiconv` with no `FLEXICONV_FORMATS` or no `INPUT_DOCS_DIR`, and the `project` stage on a TEITOK file this writer did not make (regenerate it with `REGENERATE_TEITOK=true`).                                                                                                                                                         |
| `3`  | A dependency preflight failed: `--with-flexiconv` without flexiconv, or the stages' `python3` cannot import `requests` or `lxml` (the message names it and the fix).                                                                                                                                                                                                                                                                                                                                                                                  |
| `5`  | The TEITOK output failed its output contract (`api_4_stats.sh`'s gate: the XSD, unique ids, resolvable references, the page rules). A writer defect: please report it. Also a document whose layout source cannot be used in full: an ALTO, converted TEITOK or record that cannot be read, a file that is not ALTO, two converted files that claim one document, relative (`pct:`) boxes on a page of unknown size, or tokens aligned to a page out of reading order. The `[layout] NOT USABLE` line on stderr names it; that is the input's defect. |
| `6`  | LINDAT UDPipe or NameTag did not answer after `MAX_RETRIES` retries (HTTP 5xx or 429, a refused or dropped connection); the first line on stderr names the service.                                                                                                                                                                                                                                                                                                                                                                                   |
| `7`  | Every attempt at a LINDAT call timed out (`TIMEOUT` seconds each).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| `8`  | LINDAT refused the request (HTTP 4xx, e.g. an unknown model): a configuration or request defect, not the input.                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| `≠0` | A stage script itself exited non-zero (its code is propagated).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |

**Using `--force` (`-f`)** overrides exit codes `1` and `3`: it bypasses preflight dependency crashes and forces
`FAIL_ON_EMPTY=False`. A stage that crashes no longer stops the run, but it is not a success: the following stages
still run, and the run then exits with the first failed stage's code, as its merged paradata say `failed`
(atrium-project#84).

The empty-run guard is governed by `FAIL_ON_EMPTY` in [config_api.txt](../config_api.txt). A **resumed** run, where
every document was already complete and thus *skipped*, or where a stage was skipped outright via `--start-from` /
`--skip-<stage>` (see [Resume an interrupted run](#resume-an-interrupted-run)), is treated as success, not an
empty failure. Set `FAIL_ON_EMPTY=false` to permit genuinely empty stages.

## Run it in Docker

The published images are `ghcr.io/ufal/atrium-nlp-enrich:<version>` (the batch runner, `run_pipeline.py`) and
`ghcr.io/ufal/atrium-nlp-enrich-api:<version>` (the service). `<version>` is the release **without** its leading
`v`: `2.0.0-beta` for the release `v2.0.0-beta`. The target is part of the image name, not the tag.

The batch image passes its arguments to `run_pipeline.py` (`docker run IMAGE --config /data/config.txt --stages udp
nt`). Its entry point, the hub-canonical `container_entrypoint.py`, names `run_pipeline.py` by its absolute path: a
first argument that names a shell or Python runs that program instead (`docker run IMAGE /bin/sh job.sh`), so a job
script can run in the image. Only those interpreters run; the
pipeline's stage scripts still start from `/app`, the image's `WORKDIR`, so a job script that runs it changes there
first.

```bash
docker run -d --name atrium-nlp-enrich -p 8000:8000 ghcr.io/ufal/atrium-nlp-enrich-api:<version>   # the service
docker compose --profile api up -d                                          # the service, from a checkout
```

To tie a container run to its image and commit, set `ATRIUM_RUNNER_IMAGE`, `ATRIUM_RUNNER_REPO` and
`ATRIUM_RUNNER_REF` ([provenance for containers](reference/paradata.md#provenance-for-containers)).

**Docker on Linux: run as yourself.** `./data` is part of the clone and belongs to you, while the images run as uid
10001 by default. `docker-compose.yaml` runs every service as `user: "${ATRIUM_UID:-10001}:0"`, so put your uid in
`.env` once (`echo "ATRIUM_UID=$(id -u)" >> .env`) and the container writes `./data` as you. With `docker run`,
pass `--user "$(id -u):0"`. Docker Desktop (macOS, Windows) needs neither.

## Importing into a TEITOK project

The files follow TEITOK's conventions, but a TEITOK project has a few of its own (`xmlfiles/`, `Originals/`,
`settings.xml`), and the upstream readers differ in what they keep:

- **File name.** A project keeps each document as `xmlfiles/<name>.xml`: copy `TEITOK/<doc_id>.teitok.xml` to
  `xmlfiles/<doc_id>.xml` (the `.teitok.xml` suffix is this pipeline's, not TEITOK's).
- **Original.** `note[@n="orgfile"]` names the file the document came from (the ALTO file, the input table, or the
  original a converted document was made from), without a directory. Put that file in the project's `Originals/`.
- **Attributes.** Tokens carry `lemma`, `upos`, `xpos`, `feats`, `head`, `deprel` and `ord`. teitok-tools' default
  tag attribute is `pos`: declare `xpos` (and the others you want to query or show) in the project's `settings.xml`.
- **Page images.** `pb@facs` and `<graphic url>` name the images (`<doc_id>-N.png` for ALTO documents, the converted
  file's own names otherwise); place them where the project's facsimile settings look.

What the TEITOK readers keep (flexiconv v0.3.12, the pinned version, is tested in
`tests/test_teitok_conformance.py` and `tests/test_teitok_pages.py`; flexipipe `73188c5` was checked by hand on the
committed samples):

| Reader                                  | Spacing (`SpaceAfter`) | Sentences, `<pb/>` inside `<s>` | Multi-word tokens (`<dtok>`)                                                | Dependency heads                                                                    |
|-----------------------------------------|------------------------|---------------------------------|-----------------------------------------------------------------------------|-------------------------------------------------------------------------------------|
| flexiconv `load_teitok`                 | kept                   | kept                            | kept: the words, and the surface token as a multi-word token (from v0.3.12) | kept; sentence-local again in its CoNLL-U export                                    |
| flexipipe `load_teitok` (Python loader) | kept                   | kept                            | kept                                                                        | **wrong**: `head="w-N"` becomes token N of the *document*, wrong from sentence 2 on |
| this repo's `teitok_read.py`            | kept                   | kept, one row per page part     | kept, the surface form                                                      | not read                                                                            |

`@ord` gives each word's sentence-local number for a reader that needs it. The flexipipe defect is upstream and is
recorded for an upstream report ([#38](https://github.com/ufal/atrium-nlp-enrich/issues/38)); flexiconv's
CoNLL-U export of these files keeps the multi-word tokens as range lines.

## Convert other input formats with flexiconv

This section matters when your documents come from an OCR or digitisation pipeline that does **not** produce ALTO
XML, and ocr-postprocess's line table is not enough. Such documents are PAGE XML, hOCR, plain-text exports, or office
and PDF documents. If you have ALTO XML, the pipeline generates TEITOK XML natively in stage 4.

### What flexiconv is

[flexiconv](https://github.com/ufal/flexiconv) is a format converter by the TEITOK author (ÚFAL) that translates
OCR, layout and document formats into **TEITOK XML**. Its output can be loaded straight into a TEITOK project, and
the TEITOK readers of this repository (e.g. [api_util/teitok_read.py](../api_util/teitok_read.py), which
atrium-keyword-extract vendors) accept it.

In this pipeline flexiconv only **converts** inputs that are not line tables or ALTO; it is not what writes the
annotated TEITOK. Every annotated file, a converted document's included, is written by this repository's own writer
([api_util/teitok_alto.py](../api_util/teitok_alto.py), format 2). flexiconv runs from the command line only, and is
optional.

```
  Your input format           flexiconv                     Output
  ─────────────────    ──────────────────────   ──────────────────────────────────
  PAGE XML, hOCR    ─┐                           .teitok.xml   ──► TEITOK platform
  txt, md, html     ─┤──► api_flexiconv.sh ────► (flexiconv    ──► the TEITOK readers
  docx, odt, pdf    ─┘                            profile)
```

By default flexiconv output is used as it is, without UDPipe/NameTag
([annotating it](#annotating-converted-documents-flexiconv_annotate) is opt-in). It contains what the source
contains:

| Source                                 | flexiconv TEITOK                                                        | Rows seen by `teitok_read.py`      |
|----------------------------------------|-------------------------------------------------------------------------|------------------------------------|
| PAGE XML, hOCR, ALTO (`.xml`, `.hocr`) | `<tok bbox>` words with `<lb/>` lines and `<facsimile>` zones, no `<s>` | one row per line                   |
| txt, md, html, docx, odt, rtf, pdf, …  | `<p>`, `<head>`, `<item>` text, not tokenized                           | one row per paragraph/heading/item |

So the downstream readers (keyword extraction and the LLM keyword clients in atrium-keyword-extract) can work on it; a lemma-based method cannot, because there are no lemmas. There is no `<s>` by design: flexiconv
converts the layout, and splitting the text into sentences belongs to the tagging step, here
[annotating it](#annotating-converted-documents-flexiconv_annotate).

A PDF converted with flexiconv's default reader (`pdf=smart`) has no word boxes and no page images, so its TEITOK
has no facsimile. flexiconv's `pdf=bbox` reader gives word boxes but needs Poppler's `pdftotext`, which
`api_flexiconv.sh` does not wire in. See also [Pitfalls](reference/teitok.md#pitfalls) 6–8.

### How to use it in this pipeline

1. **Install** the pinned flexiconv and the format extras:

   ```bash
   pip install -r requirements_flexiconv.txt   # flexiconv v0.3.12 + docx/odt/md/pdf/rtf extras
   ```

   flexiconv is **MIT** and optional: nothing else in the pipeline imports it, and `para_config.txt` records it as a
   conditional component.

2. **Put the documents** in `INPUT_DOCS_DIR` (`config_api.txt`, default `$OUTPUT_DIR/DOCS`) and list the extensions
   to convert in `FLEXICONV_FORMATS`. `xml` covers PAGE XML, ALTO and TEI: flexiconv detects them by content.

3. **Convert:**

   ```bash
   bash api_flexiconv.sh
   ```

   Each file becomes `<stem>.teitok.xml` in `TEITOK_FLEXICONV_DIR` (default `$TEITOK_OUTPUT_DIR/flexiconv`). Two
   inputs with the same stem (`report.txt` + `report.md`) become `report.txt.teitok.xml` and
   `report.md.teitok.xml`. Existing outputs are kept unless `FLEXICONV_FORCE=true`. The script calls flexiconv's
   library (`flexiconv.api.run_convert`), or its CLI (`flexiconv --no-auto-install -t teitok IN OUT`) when only the
   CLI is installed. Either way it never `pip install`s missing extras in the middle of a run. With
   `FLEXICONV_FORMATS` empty or no `INPUT_DOCS_DIR`, the conversion cannot run: the stage exits `2`. Without
   flexiconv installed it stops at once with exit code `3`. A file that cannot be converted is reported in one line;
   the stage converts the rest and then exits `1`, so `run_pipeline.py --with-flexiconv` does not end green with
   documents missing. In each case the paradata record of the run (`--program nlp-enrich`, component `flexiconv`)
   says `failed`, with the reason and the files that failed. The output directory is then checked with
   `validate_teitok_xml.py --profile core`, the rules any TEITOK document must meet. This is not this writer's XSD,
   and `api_4_stats.sh` leaves this directory out of its own gate.

4. **Use the result** with the readers of the stages that follow (atrium-keyword-extract reads a `.teitok.xml`
   directly), or annotate it here with `FLEXICONV_ANNOTATE`.

For a single file, the CLI directly: `flexiconv -t teitok input.page.xml output.teitok.xml`
(`flexiconv --list-formats` lists every input format).

`run_pipeline.py --with-flexiconv` runs `api_flexiconv.sh` as its first stage (`--start-from` any later stage skips
it). The REST service never runs flexiconv, which is not in its image. It does take flexiconv's output: upload a
converted `.teitok.xml` to `/enrich` and it is annotated with its own layout
([service/README.md, Layout inputs](../service/README.md#layout-inputs)).

Before relying on the flexiconv path for a collection, convert a few real documents of each kind and look at the
result: [checking a real collection](evaluation/flexiconv-collection-check.md) has the procedure and a reference run.

### Annotating converted documents (`FLEXICONV_ANNOTATE`)

With `FLEXICONV_ANNOTATE=true` a converted document goes through the same linguistic stages as a table input. It
comes out as TEITOK format 2 in `TEITOK_OUTPUT_DIR`: sentences, lemmas, UPOS/XPOS/features, dependencies, `<name>`
entities and TEITOK ids. It also keeps what flexiconv found on the page:

```bash
python3 run_pipeline.py --with-flexiconv   # api_flexiconv.sh, then manifest → udp → nt → stats
```

`--with-flexiconv` sets the flag for every stage. To run stage by stage, set `FLEXICONV_ANNOTATE=true` in
`config_api.txt` and run `bash api_flexiconv.sh` before `api_1_manifest.sh`.

| Stage               | With `FLEXICONV_ANNOTATE=true`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
|---------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 1 manifest          | Each `TEITOK_FLEXICONV_DIR/*.teitok.xml` is a document (`report.txt.teitok.xml` is `report.txt`) whose text is the rows `teitok_read` gives (one per line or text block). When a table document uses the file as its layout (next row), the table wins and the converted file is recorded as skipped. A converted file without text fails the stage (exit code `1`).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| 2–3 UDPipe, NameTag | Unchanged.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| 4 stats             | A document without `<doc_id>.alto.xml` takes its layout from its converted file ([api_util/teitok_layout.py](../api_util/teitok_layout.py)): pages from `<pb>` (label `pb@n`, image and size from `pb@facs`/`@bbox` or its `<surface>`), lines from `<lb bbox>`, word boxes from `<tok bbox>`, and text blocks with their element name as `subtype` (`head`, `p`, `item`, …). The file is `<doc_id>.teitok.xml`, else the one file whose `canonical_doc_id` is the document's (`report.v2.teitok.xml` serves `report`); two such files (`report.txt` and `report.md` conversions) are ambiguous, and the document fails with exit code `5` rather than come out without a layout ([api_util/doc_identity.py](../api_util/doc_identity.py)). A converted file that cannot be read, or relative (`pct:`) boxes on a page of unknown size, fail the document the same way. |
| document record     | `entities[].bbox`, `teitok_ref` and `pages[].teitok_surface` are filled as for ALTO documents.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |

| Source                             | Layout in the annotated TEITOK                                                                                                                                                                                                                                               |
|------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| PAGE XML, hOCR, ALTO via flexiconv | Word and line boxes, and the page image under its own name (`<graphic url>` = flexiconv's `facs`). The page size is set when the source has one (hOCR). Punctuation that flexiconv did not box gets no bbox. flexiconv's `<zone>`s are not carried over (format 2 has none). |
| txt, md, docx, odt, pdf, …         | `<div type="TextBlock" subtype="p\|head\|item\|…">`, with no boxes and no facsimile.                                                                                                                                                                                         |

Inline markup such as `<hi>` is flattened into its block. The converted file stays in `TEITOK_FLEXICONV_DIR` as the
record of the conversion.

The header names flexiconv (`<change who="flexiconv" type="converted">`) and the original document (`orgfile`). A
page image the converted file names is looked up in `INPUT_PAGES_DIR` under that name. When found, it sets the
surface size; the coordinates are already image pixels and stay as they are.

**In the full ATRIUM pipeline**, ocr-postprocess's `--method text-lines` reads the same documents into
`DOC_LINE_CATEG/`, which is this repo's `INPUT_TABLES_DIR`. With `INPUT_DOCS_DIR` pointing at the originals, the
text comes from ocr-postprocess, where its lines are categorised, and the layout comes from flexiconv.

Upstream, flexiconv can also annotate its own output (`flexiconv --flexipipe`, or xmltokenizer); this pipeline uses
its own UDPipe/NameTag stages instead, so that every document gets the same writer and ids. If your format is not
supported by flexiconv, please open an issue on the [flexiconv GitHub repository](https://github.com/ufal/flexiconv).

## The command line and the service

Stage 1 and the service read every input through [api_util/line_inputs.py](../api_util/line_inputs.py), and the
service runs `run_pipeline.py` itself on what it was sent, in a workspace of its own. A scratch harness ran 38
combinations through both, with one deterministic stand-in for UDPipe and NameTag on both sides. The
inputs were a table, a table named `zpráva 1.csv`, a `.txt` with form feeds, a TEITOK file, a table with its ALTO,
and a record as the text. Each ran with and without a record, with a seed saved with a BOM, with `include_record`
against `--document-json-out` alone, with the untrustworthy-row filter on and off, and with the record projection on
and off. The TEITOK, the entity summary, the doc_id and the record were the same in every case
([tests/test_cli_service_parity.py](../tests/test_cli_service_parity.py) keeps the main ones).

| Input or setting             | Command line                                                                                                   | Service                                                   | Same?                                                                                                                                                                                                                                                                                                                                                            |
|------------------------------|----------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| How much per run             | every document in `INPUT_TABLES_DIR`                                                                           | one document per request                                  | differs: the service is stateless                                                                                                                                                                                                                                                                                                                                |
| Table, `.txt`                | files in `INPUT_TABLES_DIR`                                                                                    | the `file` part, handed to stage 1 as sent                | the same                                                                                                                                                                                                                                                                                                                                                         |
| The doc_id                   | the file name without its extension                                                                            | the same                                                  | the same (`zpráva 1`)                                                                                                                                                                                                                                                                                                                                            |
| Lines as JSON                | none; write them to a `.txt` or a table                                                                        | `POST /enrich_text`                                       | an HTTP convenience                                                                                                                                                                                                                                                                                                                                              |
| TEITOK (flexiconv's)         | files in `TEITOK_FLEXICONV_DIR` with `FLEXICONV_ANNOTATE=true`                                                 | the `file` part                                           | the same                                                                                                                                                                                                                                                                                                                                                         |
| PDF, office files, PAGE XML  | converted by flexiconv (`--with-flexiconv`)                                                                    | not read; send flexiconv's TEITOK                         | differs: flexiconv is not in the service image                                                                                                                                                                                                                                                                                                                   |
| ALTO layout                  | `INPUT_ALTO_DIR`, for any document of the same name                                                            | the `alto` part, with a `.csv` or `.xlsx` only (else 422) | the same for a table; the service refuses ALTO with a `.txt` or TEITOK                                                                                                                                                                                                                                                                                           |
| Page images                  | `INPUT_PAGES_DIR`, scaled into the TEITOK file                                                                 | not taken; `POST /rescale` scales a finished TEITOK file  | differs: the images are large. `/rescale` fits a file to `width` × `height` or a `scale`, and repairs `</n>` unless `fix_names=false`; `fix_teitok_bboxes.py` rewrites files in place by a shift (`--dx`, `--dy`) and a scale (`--sx`, `--sy`, or `--dpi` with `--unit` and `--alto-dpi`) and always repairs `</n>`. They share low-level helpers, no parameters |
| The record                   | `--document-json`, `--document-json-out`                                                                       | `document_json`; `include_record` without one             | the same record                                                                                                                                                                                                                                                                                                                                                  |
| The record as the text       | `--text-from-record`                                                                                           | `document_json` without `file`                            | the same                                                                                                                                                                                                                                                                                                                                                         |
| Untrustworthy rows           | `--skip-untrustworthy-lines`, or `SKIP_UNTRUSTWORTHY_LINES`                                                    | `skip_untrustworthy_lines`, the request's only            | the same; the service ignores the environment value                                                                                                                                                                                                                                                                                                              |
| Record projection            | `--teitok-enrichment`, or `TEITOK_ENRICHMENT`                                                                  | `teitok_enrichment`, the request's only                   | the same; the service ignores the environment value                                                                                                                                                                                                                                                                                                              |
| Projection onto a TEITOK     | `api_util/teitok_project.py`; `--force` also takes a TEITOK this writer did not make, or an invalid one        | `POST /project_record`, which refuses those (422)         | the same projection; the service has no `--force`                                                                                                                                                                                                                                                                                                                |
| Language                     | `--lang`, `cs` only                                                                                            | `lang`, `cs` only                                         | the same: the models of `config_api.txt` decide; any other value refused                                                                                                                                                                                                                                                                                         |
| A run that annotates nothing | exit 1 when `FAIL_ON_EMPTY=true`; `--strict-empty` for all-skipped                                             | always `--strict-empty`: a 502                            | differs: one document is one request, so nothing done is a failure                                                                                                                                                                                                                                                                                               |
| A stage that fails           | its exit code; with `--force` the later stages still run, and the run exits with the first failed stage's code | an error status, nothing written                          | the same: a failed stage is never a success; the merged paradata say `failed` (atrium-project#84)                                                                                                                                                                                                                                                                |
| The word limit               | none                                                                                                           | `MAX_WORDS`, counted before the row filter                | differs: the service bounds a request                                                                                                                                                                                                                                                                                                                            |
| Outputs                      | files under `OUTPUT_DIR`                                                                                       | the JSON envelope, or `format=zip` of the same files      | the same files                                                                                                                                                                                                                                                                                                                                                   |
| Paradata                     | a file per stage and a merged one in `PARADATA_DIR`                                                            | the envelope's `paradata`, a `CreateAction`               | the same merged record                                                                                                                                                                                                                                                                                                                                           |

The record names no file and no run on either side (record schema 2.0): the paradata name the record read and
written and the TEITOK, by distribution name and SHA-512 ([paradata](reference/paradata.md)).

## Troubleshooting

### Fixing bounding box alignments

If you have just digitised a batch of archival documents, your first goal may be making sure the annotations line
up with your page images in a web viewer.

Say your original document was processed at a high archival resolution, but the image you serve to your web
frontend is exactly 1200 pixels wide and 1800 pixels high. The TEITOK bounding boxes then do not line up with it.
There are two ways to fix that without re-running the pipeline.

**Method 1: the API (single files or web integrations).** Send the misaligned XML to the service's `/rescale`
endpoint, with the exact dimensions of your target image. Ask for the output as an XML file instead of the default
JSON envelope:

```bash
curl -X POST "http://localhost:8000/rescale" \
     -F "file=@CTX000000001.teitok.xml" \
     -F "width=1200" \
     -F "height=1800" \
     -F "format=xml" \
     -o CTX000000001.rescaled.teitok.xml
```

The service reads each page's coordinate space from its `<surface>` tag and scales the bounding boxes (`bbox`) of
that page to the new 1200×1800 size. A coordinate off its page by one unit (rounding) is snapped onto it; a box
farther off refuses the document (422). A `<change type="rescaled">` in the header records what was done. It also repairs malformed named-entity tags (like `<name>...</n>`) in the document. When the
pages of a document differ in size, width and height would distort some of them. Give a factor instead
(`-F "scale=0.5"`), and every page image is taken to be that fraction of its surface. Every field and the response:
[service/README.md](../service/README.md#post-rescale-multipart-form).

**Method 2: the command line (whole directories).** With hundreds of XML files in a folder and a known scale ratio
or DPI conversion, use `fix_teitok_bboxes.py`. If your web images are exactly 50 % the size of your original scans
(a scale factor of 0.5), process the entire directory at once:

```bash
python3 fix_teitok_bboxes.py -i /path/to/my/teitok_folder/ --sx 0.5 --sy 0.5
```

If your original ALTO OCR data was in tenths of a millimetre (`mm10`) and you need a 72 DPI screen resolution, the
script does that arithmetic:

```bash
python3 fix_teitok_bboxes.py -i my_document.teitok.xml --unit mm10 --dpi 72
```

If the original scans included a scanner bed margin that was cropped out of the final web image, shift everything
left and up. The margin here is 50 pixels on the left and 20 on the top:

```bash
python3 fix_teitok_bboxes.py -i my_document.teitok.xml --dx -50 --dy -20
```

A shift that moves content off the page by more than one unit refuses the file: it is left as it was, with no
`.create-action.json`, and the script exits `5` (D13); it used to clamp the box to the edge, which moved it. A
coordinate off by one unit, the rounding of the scale, is snapped onto the page and counted. Each `<surface>`
is rescaled by its own size, and a `<change type="rescaled">` records the rewrite. Next to each file it rewrites, the
script writes `<doc_id>.create-action.json`: the provenance `/rescale` answers with (the file read and written, by
SHA-512; the snapped coordinates are counted in the TEITOK's `<change>`).

Both methods let you overlay the annotations on the page images without re-running the pipeline. Why boxes can be
off in the first place (image names, ALTO units, the origin, two readers):
[Pitfalls](reference/teitok.md#pitfalls).

### Rewrite files from an older format

A resumed run keeps existing `.teitok.xml` files, also those written by an older writer. After a format change,
rewrite them once with `REGENERATE_TEITOK=true bash api_4_stats.sh`; to correct the pages of a collection written by
v0.21.0 or earlier, follow [Format changes](reference/teitok.md#format-changes).

### When a run stops

The exit code says why ([Exit codes](#exit-codes)); the first line on stderr names a LINDAT service that failed.
`<OUTPUT_DIR>/processing.log` and the paradata's `skipped_files_detail` name the documents and the reasons
([paradata](reference/paradata.md)).
