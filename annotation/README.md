# Archaeo NER Annotation (Label Studio Setup & Workflow)

Standalone [Label Studio](https://labelstud.io/) environment and conversion utilities for building human-corrected **IOB2 training data** for domain-specific NameTag 3 models.

> **Status:** research, outside the service and the AMČR pipeline. A domain NER model is an S4 item (spring 2027,
> D5.2), and nothing is decided on it ([#7](https://github.com/ufal/atrium-nlp-enrich/issues/7)); the annotation
> tool itself is not chosen either ([#18](https://github.com/ufal/atrium-nlp-enrich/issues/18)).

The core campaign workflow consists of:
**Tokenised Input → Pre-Annotation Conversion → Label Studio Correction → Export → IOB2 Re-alignment → NameTag 3 Model Training**.

---

## Contents

| File                                | Purpose                                                                                                                                                                     |
|-------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `docker-compose.yml`, `env.example` | Standalone Label Studio campaign deployment (host port 8001); `env.example` also lists the `DOCCANO_*` settings of a doccano server you run yourself (no compose file here) |
| `archaeo_labels.xml`                | 6-type XML label configuration for Label Studio interface                                                                                                                   |
| `archaeo_labels.json`               | The same six types as a doccano label configuration (doccano → Labels → Import)                                                                                             |
| `GUIDELINES.md`                     | Boundary rules and entity definitions for annotators                                                                                                                        |
| `conllu_to_ls.py`                   | Converts UDPipe CoNLL-U or NameTag TSV into Label Studio task JSON                                                                                                          |
| `ls_to_iob2.py`                     | Converts Label Studio JSON exports back into NameTag-compatible IOB2 format                                                                                                 |
| `conllu_to_doccano.py`              | The same input as a doccano JSONL import file (`text` + `label` spans)                                                                                                      |
| `doccano_to_iob2.py`                | Converts a doccano JSONL export back into NameTag-compatible IOB2 format                                                                                                    |
| `data_samples_converted/`           | Label Studio import files made from `data_samples/` with the pipeline's own OntoNotes labels (not the six archaeo types), to try an import                                  |

The annotation tool is not chosen yet ([#18](https://github.com/ufal/atrium-nlp-enrich/issues/18)): Label Studio is the
deployed one, the doccano pair is the lighter alternative, and both read and write the same IOB2.
`tests/test_annotation_kit.py` keeps this table, the label sets (XML, JSON, `GUIDELINES.md`,
`api_util/ner_types.py`) and the converted samples consistent.

---

## 1. Quick Start & Deployment

Deploy the campaign server using Docker Compose:

```bash
cd annotation
cp env.example .env           # Edit LS_ADMIN_USERNAME and LS_ADMIN_PASSWORD
docker compose up -d          # Access interface at http://localhost:8001
```

Once online, create a project, select **Labeling Setup → Custom Template**, and paste the contents of `archaeo_labels.xml` into the template configuration.

---

## 2. Converting Data Samples to Label Studio Format

Below are the commands to convert raw and pre-annotated repository data samples into Label Studio JSON import files.

### Command 1: Converting Raw CoNLL-U Files

```bash
python annotation/conllu_to_ls.py \
    --conllu data_samples/UDP/CTX000000001.conllu \
    -o import_raw.json
```

* **Explanation:** Reads tokenised UDPipe output (`.conllu`) without existing entity tags and packages the text into a Label Studio import JSON array.

* **Justification:** Ensures that raw text is rendered by joining tokens with single spaces and sentences with newlines. This deterministic token joining guarantees exact character-to-token alignment when annotations are later exported.

---

### Command 2: Converting CoNLL-U Files with Pre-Annotations

```bash
python annotation/conllu_to_ls.py \
    --conllu data_samples/UDP_NE/CTX000000001/CTX000000001.conllu \
    --ner-from-misc \
    -o import_preannotated.json
```

* **Explanation:** Parses CoNLL-U files that contain pre-existing entity annotations stored inside the `MISC` column's `NER=` feature (e.g., `NER=B-ARTEFACT`).

* **Justification:** Pre-populates the Label Studio tasks with `predictions`. Importing pre-annotations shifts the annotator's task from manual span creation to fast verification and correction, drastically reducing annotation time per document.

---

### Command 3: Converting IOB2 TSV Files

```bash
cat data_samples/NE/CTX000000001/CTX000000001-1.tsv \
    data_samples/NE/CTX000000001/CTX000000001-2.tsv > CTX000000001.tsv
python annotation/conllu_to_ls.py \
    --tsv CTX000000001.tsv \
    -o import_tsv.json
```

The two TSVs are page chunks of one document; the `cat` is what makes `data_samples_converted/import_tsv.json`.

* **Explanation:** Ingests two-column or three-column IOB2 TSV files (written by `api_util/call_nametag.py`, or by pre-annotation scripts outside this repository) and formats them into Label Studio task JSONs.

* **Justification:** Provides seamless interoperability with legacy model outputs and LLM pre-labeling pipelines, translating token-level `B-` / `I-` tags into character offset spans (`start`, `end`) expected by Label Studio.

---

## 3. Exporting Annotations Back to NameTag IOB2

Once annotation or correction is complete in Label Studio, export the dataset via **Export → JSON**. Run the exporter command below:

```bash
python annotation/ls_to_iob2.py \
    -i export.json \
    -o archaeo_gold.iob2
```

* **Explanation:** Reads Label Studio's exported JSON array, extracts character-level spans from `annotations`, re-aligns them to whitespace tokens, and outputs vertical IOB2 format.

* **Justification:** NameTag 3 requires token-level IOB2 files with two tab-separated columns (`token\tlabel`), `-DOCSTART-` document boundaries, and `|`-joined labels for overlapping/nested entities (e.g., `B-MATERIAL|B-ARTEFACT`). This script restores exact pipeline token alignment for direct model training.

---

## 4. Format & Design Guarantees

1. **Token Alignment Preservation:** Text strings in `data.text` are constructed deterministically from tokens. The export parser re-tokenises on identical whitespace rules, keeping span offsets 100% token-aligned with UDPipe and NameTag.

2. **Multi-Label / Overlap Handling:** Nested or overlapping spans marked in Label Studio are exported as pipe-separated IOB2 tags, fully compatible with `api_util/call_nametag.py` and `api_util/summarize_nt_udp.py`.