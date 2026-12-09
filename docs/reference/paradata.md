# Paradata, provenance and the record schema

For anyone auditing a run or integrating the document record: what a run records about itself, where to look when
a document was skipped, how a container run is tied to its image, and which schema the record follows. The
licences the paradata lists are in [licences.md](licences.md).

On this page: [paradata logs](#paradata-logs) (the [run logs](#the-run-logs-in-output_dirparadata),
[processing.log](#the-runtime-log-output_dirprocessinglog),
[provenance for containers](#provenance-for-containers), [the service's provenance](#the-services-provenance)) ·
[document record schema](#document-record-schema)

## Paradata logs

Every pipeline script records structured provenance metadata through [atrium_paradata.py](../../atrium_paradata.py).
Two complementary log surfaces are produced after a run.

### The run logs in `OUTPUT_DIR/paradata/`

Each of the four pipeline scripts produces one JSON file here, named with the pattern:

```
YYMMDD-HHmmss-<8 hex>_nlp-enrich.json
```

where the timestamp prefix is the UTC wall-clock time at which the script started. Because every script is an
independent invocation, a complete four-step run creates four separate files, so individual stages can be audited
in isolation. `run_pipeline.py` merges them into one record per run, `YYMMDD-HHmmss-<8 hex>_nlp-enrich_pipeline-run.json`
([What the runner does](../usage.md#what-the-runner-does)).

The paradata logs (the sample run's are committed in `data_samples/paradata/`; the paradata 2.0 samples, with the
calculated licence fields paradata 3.0 dropped, are in git history up to `v1.3.4-beta`) capture key details about each
pipeline stage, including the program name, run ID, execution duration, configuration parameters (`config`: the
settings only, never a path or a file name), the files read and written (by file name and SHA-512), input and output
statistics, and performance
metrics. They also document skipped files with reasons and provide a breakdown of output types and processing rates
for benchmarking. This structured metadata makes the pipeline's execution traceable and auditable.

The declared output types per stage are:

| Script              | Types recorded                                                                   |
|---------------------|----------------------------------------------------------------------------------|
| `api_1_manifest.sh` | `tsv` (one entry per input CSV/XLSX processed into the manifest)                 |
| `api_2_udp.sh`      | `conllu` (one per document)                                                      |
| `api_3_nt.sh`       | `tsv` (one per page; the count reflects individual page TSV files)               |
| `api_4_stats.sh`    | `csv` always; `conllu` when `SAVE_CONLLU_NE=true`; `xml` when `SAVE_TEITOK=true` |

**Resumed runs.** When resuming an interrupted run, stages 2–4 skip the documents an earlier run finished and
record each of them in `skipped_files_detail` ("output already exists"), so `skipped_files +
successfully_processed` is `input_files_total`, and a fully resumed stage reads as a resume, not as an empty run.
Stage 4 rebuilds the entity summary's rows of the documents it skips, since it writes the summary afresh.

**Paradata state files.** While a pipeline script is running, [atrium_paradata.py](../../atrium_paradata.py) stores
intermediate state in a plain-text JSON file inside `<OUTPUT_DIR>/paradata/` (named `.state_<runid>-<8 hex>_<program>.json`).
This file is removed when the script completes. Because it is plain JSON it can be inspected with any text editor if
a run is interrupted unexpectedly; `run_pipeline.py --clean-state` sweeps stale ones.

**Paradata schema 3.0.** What a run read and wrote is named by AMČR distribution name and SHA-512, never by a
path:

- `config` holds only what shaped the output (atrium-project#84 decision 1): the stage, its models (by name), the
  service URLs and the settings; never a folder or a file. So the per-stage records in the service's `format=zip`
  carry no path of its temporary workspace.
- Every file a stage reads or writes that is not a distribution is an `inputs`/`outputs` entry by file name and
  SHA-512, `stored: false` (the shared CLI's `input`/`output` without `--name`, one call per stage): stage 1 the
  tables and texts read, the extracted texts and the manifest written; stage 2 the manifest and texts read, the
  CoNLL-U written; stage 3 the CoNLL-U read, the NameTag TSVs written; stage 4 the CoNLL-U, the TSVs, the layout and
  the page images read, the CSVs and merged CoNLL-U written; the flexiconv step the documents read and the TEITOK
  written.
- `api_4_stats.sh` records the record version read (`inputs`, `atrium/document-json`), the record written
  (`outputs`, with `record_fields`: the blocks and fields the run wrote) and the TEITOK written (`atr/teitok-xml`);
  the projection stage records the TEITOK and the record it read (hashed before the in-place rewrite) and the
  TEITOK it rewrote. The record itself carries no run data.
- `limits` holds sampling and splitting only: `api_2_udp.sh` notes `word_chunk_limit` `split` for a text sent to
  UDPipe in chunks. A limit that would trim, skip or stop content fails the run. `/rescale` and
  `fix_teitok_bboxes.py` record no limit: the coordinates they snap onto a page (by one unit of rounding) are box
  geometry, not text, and are counted in the TEITOK's `<change>`; a box farther off its page fails the call.
- A failed document fails its stage: the stage's record says `action_status: failed` with the `error`, and the run
  stops, so nothing reaches AMČR. So does a failed step of a document (UDPipe answering nothing for a part of its
  text, NameTag tagging a different number of words, a CSV, summary row or TEITOK not written, a layout source that
  cannot be used in full) and a failed conversion or projection; none of them is recorded as a skip.
- The CoNLL-U, the CSV tables and the entity summary are development outputs: counted, never named as outputs.

**Components and licences.** Each record lists the components the run used, each with its own licence or terms, as
declared in [para_config.txt](../../para_config.txt), as facts (`components`). No licence of the output is computed
or recorded: [licences.md](licences.md).

### The runtime log, `OUTPUT_DIR/processing.log`

[api_common.sh](../../api_util/api_common.sh) exposes a `log()` helper that timestamps a message and `tee`-appends it
to this flat file; any script that sources `api_common.sh` can write here. The LINDAT clients print their failures
to stderr, and the first line names the service, for example:

```
LINDAT UDPipe did not answer after 5 retries: …
```

The service puts that line first in the error's `detail`.

This file accumulates across reruns; it is the first place to check when a document appears in
`skipped_files_detail` but the reason is terse.

### Provenance for containers

When the runner (or its Docker entrypoint) is started with the `ATRIUM_RUNNER_IMAGE`, `ATRIUM_RUNNER_REPO`, and
`ATRIUM_RUNNER_REF` environment variables set, those values are forwarded to every stage subprocess and end up in
each stage's paradata record (and therefore the merged record). This ties a run back to the exact image and commit
that produced it.

```bash
ATRIUM_RUNNER_IMAGE="ghcr.io/ufal/atrium-nlp-enrich:<version>" \
ATRIUM_RUNNER_REF="v<version>" \
python3 run_pipeline.py
```

`ATRIUM_RUNNER_IMAGE` names the image with its tag, the release without its leading `v`; `ATRIUM_RUNNER_REF` is the
git ref and keeps the `v` (or a commit: `"$(git rev-parse --short HEAD)"`). `docker-compose.yaml` sets all three for
its services. The published images: [usage, Run it in Docker](../usage.md#run-it-in-docker).

### The service's provenance

Over HTTP, every `/enrich` response carries `paradata`: the call's Process Run Crate `CreateAction`, built from the
run's merged pipeline-run record: the upload as `original` and the record version read as its `object`, the record
written and the TEITOK as its `result` ([service/README.md, JSON envelope](../../service/README.md#json-envelope)).
`format=zip` carries the same action as `paradata/<doc_id>.create-action.json`, and a run that left no merged record
fails the call (500). `/rescale` and `/project_record` answer with their own action and `limits_applied`: the TEITOK
(`atr/teitok-xml`) and, for the projection, the record (`atrium/document-json`) sent, and the TEITOK written; no
component, since no model runs. `fix_teitok_bboxes.py` writes the same action as `<doc_id>.create-action.json` next to
each file it rewrites.

**One action, two distributions.** A run that writes the record and the TEITOK file is one `CreateAction`, and in
AMČR it belongs to the paradata of both: `paradata/atrium/document-json` and `paradata/atr/teitok-xml` (ARÚP's output
contract of 12 November 2026, atrium-project#84). Its `result` names both outputs. This tool writes one paradata
file per run and returns the action with each call; filing it under each distribution is the pipeline's step
(the hub's [paradata schema](https://github.com/ufal/atrium-project/blob/main/docs/paradata_schema.md)).

### The document's job crate

The pipeline collects a document's runs in one file, its *job crate* (atrium-project#84 Q23): an RO-Crate with one
block per service, which the hub's `scripts/merge_paradata.py` merges into each stored distribution's paradata
([RO-Crate guide §5.4](https://github.com/ufal/atrium-project/blob/main/docs/rocrate_export.md)). This tool adds its
own runs only:

- **Command line.** With `ATRIUM_PARADATA_JOB` naming the file, each stage adds its record to nlp-enrich's block,
  and `run_pipeline.py`'s merged record then takes its stages' place there. The merged record names the run's own
  `inputs` and `outputs`: what a stage read that no earlier stage wrote, and the last version written under each
  name that no later stage read. So the CoNLL-U and the TSVs between the stages are not among them.
- **Service.** Every call that answers with `paradata` also takes the job crate (`paradata_job`) and returns it with
  its run added, every other block as sent ([service/README.md](../../service/README.md#json-envelope)). The
  pipeline a request starts never reads `ATRIUM_PARADATA_JOB`: the service removes it from that command's
  environment.
- **Re-runs.** A run of the same step on the same inputs follows `ATRIUM_PARADATA_JOB_ON_RERUN`: `replace` (the
  default) keeps the later run, `keep` the earlier one, `fail` refuses it (a command line fails; the service
  answers 409).

## Document record schema

The per-document record this tool reads and writes, `<doc_id>.document.json`, the pair of the paradata above,
follows [atrium_document.schema.json](../../atrium_document.schema.json), record schema **2.0**. The tools write
record schema 2.0. The published schema is `doc-schema-v1`, frozen as the hub tag
[`doc-schema-v1`](https://github.com/ufal/atrium-project/releases/tag/doc-schema-v1) (ufal/atrium-project@`544298b`);
2.0 is published as `doc-schema-v2` once the pilot has proven it:

* [tests/test_schema_freeze.py](../../tests/test_schema_freeze.py) checks this repository's schema against the frozen
  copy beside it, [atrium_document.schema.doc-schema-v1.json](../../atrium_document.schema.doc-schema-v1.json): the
  copy is exactly the tagged file, nothing declared at the freeze has been removed or renamed, and every change made
  since is registered;
* all three files, like `atrium_document.py`, are vendored from the hub and kept byte-identical to its `v1` tag by
  the `para-drift` CI check, so they are never edited in this repository. The hub additionally checks that every
  record shape the tools write validates under both the frozen and the current schema.

In the record, nlp-enrich owns the `entities` block: each entity points at its `<name>` in the TEITOK file
(`teitok_ref`), and each page with a surface at its `<surface>` (`pages[].teitok_surface`, keyed by `page_index`).
With the record as the layout it also writes `lines[].lemma`, `upos`, `feats` and `teitok_ref` (the `<s>` of the
line's head token). Record schema 2.0 holds no run data: no stamps, no `derived_from`, no licence; this tool reads a
1.x record through the hub's migration. Until `doc-schema-v2` is tagged, the citation below stays `doc-schema-v1`. How the service accretes
onto a record it is sent: [service/README.md, The document_json accretion part](../../service/README.md#the-document_json-accretion-part).

What may change after the freeze, and what a new major version takes, is in the hub's
[Freeze & conformance](https://github.com/ufal/atrium-project/blob/main/docs/document_schema.md#freeze--conformance).
[CITATION.cff](../../CITATION.cff) carries the same reference under `references`.
