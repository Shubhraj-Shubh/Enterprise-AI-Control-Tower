"""Loads the committed documents and turns them into chunks.

Two chunkers, because the difference between them is one of the things the evaluation
is there to show:

  fixed_chunks      fixed character windows with overlap, the naive baseline
  structure_chunks  split on markdown headings, keep each section whole, and put the
                    document title and section name on every chunk so a chunk carries
                    its own context
"""

import re
from pathlib import Path

DOCS_DIR = Path(__file__).resolve().parents[1] / "documents"


def load_documents(docs_dir=DOCS_DIR):
    docs = []
    for path in sorted(Path(docs_dir).glob("*.md")):
        text = path.read_text(encoding="utf-8").strip()
        title = text.split("\n", 1)[0].lstrip("# ").strip()
        docs.append({"doc_id": path.name, "title": title, "text": text})
    if not docs:
        raise FileNotFoundError(f"no .md documents in {docs_dir}")
    return docs


def fixed_chunks(docs, size=600, overlap=80):
    step = max(1, size - overlap)
    chunks = []
    for doc in docs:
        text, start, index = doc["text"], 0, 0
        while start < len(text):
            window = text[start:start + size].strip()
            if window:
                chunks.append({"chunk_id": f"{doc['doc_id']}#{index}", "doc_id": doc["doc_id"],
                               "section": "", "text": window})
                index += 1
            start += step
    return chunks


def structure_chunks(docs):
    """One chunk per heading section, and the title plus section on every chunk."""
    chunks = []
    for doc in docs:
        sections = re.split(r"\n(?=## )", doc["text"])
        index = 0
        for section in sections:
            body = section.strip()
            if not body:
                continue
            heading = ""
            lines = body.split("\n")
            if lines[0].startswith("## "):
                heading = lines[0].lstrip("# ").strip()
            header = f"[{doc['title']} > {heading}]" if heading else f"[{doc['title']}]"
            chunks.append({"chunk_id": f"{doc['doc_id']}#{index}", "doc_id": doc["doc_id"],
                           "section": heading, "text": f"{header}\n{body}"})
            index += 1
    return chunks
