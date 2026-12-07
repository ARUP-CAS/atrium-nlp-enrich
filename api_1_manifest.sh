#!/usr/bin/env bash
# api_1_manifest.sh – generate manifest + paradata
set -euo pipefail
# shellcheck disable=SC1090  # config path is dynamic (ATRIUM_CONFIG); not followed at lint time
source "${ATRIUM_CONFIG:-config_api.txt}"

# FLEXICONV_ANNOTATE=true: documents converted by api_flexiconv.sh enter the linguistic
# stages too (their text here; their layout in stage 4, from the same file).
FLEXICONV_INPUT_DIR=""
if [[ "${FLEXICONV_ANNOTATE:-false}" == "true" ]]; then
    FLEXICONV_INPUT_DIR="${TEITOK_FLEXICONV_DIR:-${TEITOK_OUTPUT_DIR}/flexiconv}"
fi

# SKIP_UNTRUSTWORTHY_LINES=true (opt-in, atrium-project#72): a table's rows whose `categ` is
# untrustworthy (Trash, Garbage, Inverted; atrium_vocab) are left out, as the service's
# skip_untrustworthy_lines leaves them out. Off by default: every row with text is read.
SKIP_FLAG=""
if [[ "${SKIP_UNTRUSTWORTHY_LINES:-false}" == "true" ]]; then
    SKIP_FLAG="--skip-untrustworthy-lines"
fi

# P1 FIX: Validate input directory exists before starting (a flexiconv-only run needs
# only the converted documents)
if [[ ! -d "${INPUT_TABLES_DIR}" ]] && [[ ! -d "${FLEXICONV_INPUT_DIR:-/nonexistent}" ]]; then
    echo "[ERROR] Input directory '${INPUT_TABLES_DIR}' does not exist. Aborting." >&2
    exit 1
fi

# ── paradata: start ───────────────────────────────────────────────────────────
PARA_STATE=$(python3 atrium_paradata.py start \
    --program nlp-enrich \
    --paradata-dir "${PARADATA_DIR:-${OUTPUT_DIR}/paradata}" \
    --output-types tsv \
    --config \
        "script=api_1_manifest" \
        "skip_untrustworthy_lines=${SKIP_UNTRUSTWORTHY_LINES:-false}")

# The files this stage reads and writes, named in its paradata by file name and SHA-512, never by
# path (atrium-project#84 decision 1): one `input` and one `output` call before the run finishes.
READ_FILES=()
WRITTEN_FILES=()
name_files() {
    local verb f
    local -a found
    for verb in input output; do
        found=()
        if [ "$verb" = input ]; then
            set -- ${READ_FILES[@]+"${READ_FILES[@]}"}
        else
            set -- ${WRITTEN_FILES[@]+"${WRITTEN_FILES[@]}"}
        fi
        for f in "$@"; do
            if [ -e "$f" ]; then found+=("$f"); fi
        done
        if [ "${#found[@]}" -gt 0 ]; then
            python3 atrium_paradata.py "$verb" --state "$PARA_STATE" --file "${found[@]}"
        fi
    done
}
# ── end paradata start ────────────────────────────────────────────────────────

mkdir -p "${OUTPUT_DIR}"

# Write header if manifest does not exist yet
if [ ! -f "${OUTPUT_DIR}/manifest.tsv" ]; then
    echo -e "file\tpage\tpath" > "${OUTPUT_DIR}/manifest.tsv"
fi

TOTAL=0
TABLE_DOC_IDS=""  # newline-separated (no associative arrays: bash 3.2 on macOS)

# Drop the manifest row of doc_id $1 (exact match on the first column: a grep pattern would
# treat the dots of "report.v2" as wildcards and drop "reportXv2" too).
drop_manifest_row() {
    awk -F'\t' -v id="$1" '$1 != id' "${OUTPUT_DIR}/manifest.tsv" > "${OUTPUT_DIR}/manifest.tmp"
    mv "${OUTPUT_DIR}/manifest.tmp" "${OUTPUT_DIR}/manifest.tsv"
}

# The inputs stage 1 reads from INPUT_TABLES_DIR: tables and plain text (a form feed starts a
# page), read by api_util/line_inputs.py as the service reads its uploads (atrium-project#72).
# Any other file there is named and skipped, not passed over in silence; a TEITOK file is read
# from TEITOK_FLEXICONV_DIR with FLEXICONV_ANNOTATE=true, which also gives stage 4 its layout.
if [[ -d "${INPUT_TABLES_DIR}" ]]; then
    for other in "${INPUT_TABLES_DIR}"/*; do
        [ -f "$other" ] || continue
        lowered=$(printf '%s' "$other" | tr '[:upper:]' '[:lower:]')  # no ${,,}: bash 3.2
        case "$lowered" in
            *.csv|*.xlsx|*.txt) continue ;;
            *.teitok.xml)
                # read below when the two directories are one
                [[ -n "$FLEXICONV_INPUT_DIR" && "${INPUT_TABLES_DIR}" -ef "$FLEXICONV_INPUT_DIR" ]] && continue
                reason="a TEITOK file: put it in TEITOK_FLEXICONV_DIR and set FLEXICONV_ANNOTATE=true" ;;
            *) reason="not an input stage 1 reads (.csv, .xlsx, .txt)" ;;
        esac
        echo "[manifest] skipped ${other}: ${reason}" >&2
        python3 atrium_paradata.py skip --state "$PARA_STATE" --file "$other" --reason "$reason"
    done
fi

for csv_file in "${INPUT_TABLES_DIR}"/*.csv "${INPUT_TABLES_DIR}"/*.xlsx "${INPUT_TABLES_DIR}"/*.txt; do
    [ -f "$csv_file" ] || continue
    TOTAL=$((TOTAL + 1))

    # build_manifest_row.py reads one table or text file, writes a temp .txt, and prints
    # a single TSV row:  doc_id <TAB> page_count <TAB> /path/to/text_file
    if NEW_ROW=$(python3 api_util/build_manifest_row.py "$csv_file" --text-dir "${TEMP_TXT_DIR:-./TEMP/TXT_EXTRACT}" ${SKIP_FLAG:+"$SKIP_FLAG"}); then

        DOC_ID=$(echo "$NEW_ROW" | cut -f1)
        TABLE_DOC_IDS+="${DOC_ID}"$'\n'

        drop_manifest_row "$DOC_ID"
        echo "$NEW_ROW" >> "${OUTPUT_DIR}/manifest.tsv"
        TXT_FILE=$(printf '%s' "$NEW_ROW" | cut -f3)
        READ_FILES+=("$csv_file")
        WRITTEN_FILES+=("$TXT_FILE" "${TXT_FILE%.txt}.rows.tsv")
        python3 atrium_paradata.py success --state "$PARA_STATE" --type tsv
    else
        # D13 (atrium-project#84): a failed input fails the run, recorded as failed (a skip would
        # read as a resumed document), and halts the pipeline.
        python3 atrium_paradata.py fail \
            --state "$PARA_STATE" \
            --error "the manifest row of $(basename "$csv_file") could not be made"
        name_files
        python3 atrium_paradata.py finish --state "$PARA_STATE" --input-total "$TOTAL"

        echo "[CRITICAL ERROR] Manifest generation failed for ${csv_file}. Halting pipeline." >&2
        exit 1
    fi
done

# Converted documents. A table can claim a converted file as its layout
# (api_util/doc_identity.py: the file with its doc_id, else the single file whose name maps
# to it -- alto-postprocess's text-lines route writes DOC_LINE_CATEG/<doc>.csv for the same
# inputs). The table then wins: its lines are categorised, stage 4 takes the layout from the
# converted file, and the converted file is not annotated a second time (issue #38, B).
if [[ -n "$FLEXICONV_INPUT_DIR" ]]; then
    TABLE_IDS_FILE=$(mktemp)
    trap 'rm -f "$TABLE_IDS_FILE"' EXIT
    printf '%s' "$TABLE_DOC_IDS" > "$TABLE_IDS_FILE"
    for teitok_file in "${FLEXICONV_INPUT_DIR}"/*.teitok.xml; do
        [ -f "$teitok_file" ] || continue
        TOTAL=$((TOTAL + 1))
        DOC_ID="" CLAIMANT=""
        IFS=$'\t' read -r DOC_ID CLAIMANT < <(python3 api_util/build_manifest_row.py \
            "$teitok_file" --doc-id-only --table-ids "$TABLE_IDS_FILE") || true
        if [[ -z "$DOC_ID" ]]; then
            echo "[CRITICAL ERROR] no doc_id for ${teitok_file}. Halting pipeline." >&2
            exit 1
        fi
        if [[ -n "$CLAIMANT" ]]; then
            if [[ "$CLAIMANT" == "$DOC_ID" ]]; then
                reason="doc_id ${DOC_ID} already comes from a table input"
            else
                reason="layout of table document ${CLAIMANT}, whose text comes from the table"
            fi
            python3 atrium_paradata.py skip --state "$PARA_STATE" --file "$teitok_file" --reason "$reason"
            continue
        fi
        if NEW_ROW=$(python3 api_util/build_manifest_row.py "$teitok_file" --text-dir "${TEMP_TXT_DIR:-./TEMP/TXT_EXTRACT}"); then
            drop_manifest_row "$DOC_ID"
            echo "$NEW_ROW" >> "${OUTPUT_DIR}/manifest.tsv"
            TXT_FILE=$(printf '%s' "$NEW_ROW" | cut -f3)
            READ_FILES+=("$teitok_file")
            WRITTEN_FILES+=("$TXT_FILE" "${TXT_FILE%.txt}.rows.tsv")
            python3 atrium_paradata.py success --state "$PARA_STATE" --type tsv
        else
            # D13: a converted document without text fails the run, as a table input does. Until
            # 2026-12 it was left out of the manifest with a warning, and the run went on.
            python3 atrium_paradata.py fail \
                --state "$PARA_STATE" \
                --error "no text in the converted document $(basename "$teitok_file")"
            name_files
            python3 atrium_paradata.py finish --state "$PARA_STATE" --input-total "$TOTAL"
            echo "[CRITICAL ERROR] ${teitok_file}: no text to annotate. Halting pipeline." >&2
            exit 1
        fi
    done
fi

WRITTEN_FILES+=("${OUTPUT_DIR}/manifest.tsv")
name_files
python3 atrium_paradata.py finish --state "$PARA_STATE" --input-total "$TOTAL"
echo "[manifest] done: $TOTAL total, 0 errors"
