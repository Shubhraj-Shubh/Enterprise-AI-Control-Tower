from retrieval.corpus import fixed_chunks, load_documents, structure_chunks


def test_five_documents_are_committed():
    docs = load_documents()
    assert len(docs) == 5
    assert all(d["doc_id"] and d["text"] for d in docs)


def test_fixed_chunks_respect_size_and_keep_the_document_id():
    docs = load_documents()
    chunks = fixed_chunks(docs, size=400, overlap=50)
    assert len(chunks) > len(docs)
    assert all(len(c["text"]) <= 400 for c in chunks)
    assert {c["doc_id"] for c in chunks} == {d["doc_id"] for d in docs}


def test_structure_chunks_carry_a_section():
    docs = load_documents()
    chunks = structure_chunks(docs)
    assert len(chunks) >= len(docs)
    assert "section" in chunks[0]
    # only a document's preamble, before its first heading, has no section name
    assert sum(1 for c in chunks if c["section"]) >= len(chunks) - len(docs)
