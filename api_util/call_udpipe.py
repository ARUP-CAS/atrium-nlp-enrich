#!/usr/bin/env python3
"""
call_udpipe.py  –  Send pre-chunked text files to the UDPipe 2 API,
automatically retry on network failures, and write a single merged CoNLL-U file.

Exit codes (``api_util/lindat_errors.py``, atrium-nlp-enrich#41): 0 written; 1 nothing to send, or
a chunk with text answered empty (the document is not written: the merge would leave its text out);
6 UDPipe did not answer after the retries; 7 every attempt timed out; 8 UDPipe refused the request
(a 4xx). For 6, 7 and 8 the first line on stderr names the cause.
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import sys
from functools import lru_cache
from typing import Any

try:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
except ImportError:
    print(
        "[Error] 'requests' library is required. Run: pip install requests urllib3", file=sys.stderr
    )
    sys.exit(1)

from pathlib import Path  # noqa: E402

_project_root = Path(__file__).resolve().parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from api_util import lindat_errors  # noqa: E402

UDPIPE_URL = "https://lindat.mff.cuni.cz/services/udpipe/api/process"


@lru_cache(maxsize=1)
def _lazy_load_transformers():
    from transformers import pipeline  # type: ignore

    return pipeline


def run_udpipe_like_workflow(text: str) -> Any:
    """
    Load heavy dependencies only when this function is called.
    """
    pipeline = _lazy_load_transformers()

    # Replace with the repository's actual model/task name.
    nlp = pipeline("text-classification")
    return nlp(text)


def get_robust_session(retries: int) -> requests.Session:
    """Configures a requests session with exponential backoff for 429/5xx errors."""
    session = requests.Session()
    retry_strategy = Retry(
        total=retries,
        backoff_factor=1.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["POST"],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def process_chunk(
    session: requests.Session,
    text: str,
    model: str,
    timeout: int,
    url: str = UDPIPE_URL,
) -> str:
    """Send a single text chunk to UDPipe.

    *url* is the endpoint to POST to (atrium-project#63). It is appended after
    *timeout* rather than placed before it as in ``call_nametag.call_nametag``
    so that the existing four-positional-argument callers keep working; the
    default preserves the pre-#63 behaviour for any caller that omits it.
    """
    data = {
        "model": model,
        "tokenizer": "",
        "tagger": "",
        "parser": "",
        "data": text,
    }
    # If the session exhausts retries or hits a timeout, this will raise a RequestException
    response = session.post(url, data=data, timeout=timeout)
    response.raise_for_status()

    # "" when UDPipe answered nothing: main() fails the document then (D13, atrium-project#84).
    return response.json().get("result", "")


def merge_conllu_chunks(chunks: list[str]) -> str:
    """Merges multiple UDPipe CoNLL-U outputs, recalculating sent_id.

    Every chunk after the first starts with ``# chunk_start = K`` (K = 2, 3, ...). A chunk is
    ~WORD_CHUNK_LIMIT words cut at a line end (``chunk.py``), not a page: pages come from the
    rows file stage 1 writes (``api_util/page_rows.py``). Until 2026-09 this marker was
    ``# page_break = true`` and every stage read it as a page break (issue #38, A); readers
    still accept the old form, as a chunk start."""
    out_lines: list[str] = []
    global_sent_offset = 0

    for chunk_no, chunk_text in enumerate(chunks, start=1):
        lines = chunk_text.splitlines(keepends=True)
        chunk_sent_ids: list[int] = []

        for line in lines:
            if line.startswith("# sent_id"):
                try:
                    val = int(line.split("=", 1)[1].strip())
                    chunk_sent_ids.append(val)
                except ValueError:
                    pass

        chunk_max = max(chunk_sent_ids, default=0)

        for line in lines:
            if line.startswith("# sent_id"):
                try:
                    val = int(line.split("=", 1)[1].strip())
                    if val == 1 and global_sent_offset > 0:
                        out_lines.append(f"# chunk_start = {chunk_no}\n")
                    new_val = val + global_sent_offset
                    out_lines.append(f"# sent_id = {new_val}\n")
                except ValueError:
                    out_lines.append(line)
            else:
                out_lines.append(line)

        global_sent_offset += chunk_max

    return "".join(out_lines)


def main():
    parser = argparse.ArgumentParser(description="Call UDPipe API with retries.")
    parser.add_argument(
        "--chunk-dir", required=True, help="Directory containing chunk_X.txt files."
    )
    parser.add_argument("--model", required=True, help="UDPipe model identifier.")
    parser.add_argument("--output", required=True, help="Output merged CoNLL-U file.")
    parser.add_argument(
        "--url",
        # `or` rather than a get() default: a container started from
        # docker-compose.yaml always HAS this variable, possibly empty (the
        # `${UDPIPE_URL:-}` passthrough), and get(key, default) returns the
        # empty string in that case — which would POST to "". Empty means
        # "unset" here, matching bash's ${VAR:-default} in config_api.txt.
        default=os.environ.get("UDPIPE_URL") or UDPIPE_URL,
        help="UDPipe API endpoint URL.",
    )
    parser.add_argument("--timeout", type=int, default=60, help="Request timeout in seconds.")
    parser.add_argument("--retries", type=int, default=5, help="Max retry attempts for 5xx errors.")
    args = parser.parse_args()

    # Find and sort chunks numerically (chunk_0.txt, chunk_1.txt...)
    chunk_files = glob.glob(os.path.join(args.chunk_dir, "chunk_*.txt"))
    chunk_files.sort(key=lambda x: int(re.search(r"chunk_(\d+)", x).group(1)))

    if not chunk_files:
        print(f"[Error] No chunk files found in {args.chunk_dir}", file=sys.stderr)
        sys.exit(lindat_errors.EXIT_EMPTY)

    session = get_robust_session(args.retries)
    processed_chunks = []

    for idx, cfile in enumerate(chunk_files):
        with open(cfile, "r", encoding="utf-8") as f:
            text = f.read().strip()

        if not text:
            continue

        try:
            print(f"  [UDPipe] Processing chunk {idx + 1}/{len(chunk_files)}...")
            result = process_chunk(session, text, args.model, args.timeout, args.url)
        except requests.exceptions.RequestException as e:
            # The cause first, as one line the service puts at the start of its error (#41).
            print(
                lindat_errors.describe("UDPipe", e, timeout=args.timeout, retries=args.retries),
                file=sys.stderr,
            )
            print(f"[CRITICAL] UDPipe API failed permanently on chunk {idx + 1}.", file=sys.stderr)
            sys.exit(lindat_errors.classify(e))
        if not result:
            # D13 (atrium-project#84): a chunk with text that UDPipe answered empty would leave that
            # text out of the merged CoNLL-U. The document fails; nothing is written for it. Until
            # 2026-12 the chunk was skipped with a warning, and only an all-empty run failed.
            print(
                f"[Error] UDPipe returned nothing for chunk {idx + 1}/{len(chunk_files)} of "
                f"{args.chunk_dir}; the document is not written.",
                file=sys.stderr,
            )
            sys.exit(lindat_errors.EXIT_EMPTY)
        processed_chunks.append(result)

    if not processed_chunks:
        print(f"[Error] The chunks in {args.chunk_dir} have no text to send.", file=sys.stderr)
        sys.exit(lindat_errors.EXIT_EMPTY)

    merged_conllu = merge_conllu_chunks(processed_chunks)

    # Ensure output directory exists
    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as out_f:
        out_f.write(merged_conllu)

    print(f"  [UDPipe] Successfully merged {len(processed_chunks)} chunks into {args.output}")


if __name__ == "__main__":
    main()
