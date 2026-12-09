from app.api.routes.intelligence import _chunks


def test_chunks_preserve_content_and_overlap():
    source = ("بند اول قرارداد و تعهدات مالی شرکت. " * 100)
    chunks = _chunks(source, size=300, overlap=50)
    assert len(chunks) > 1
    assert all(chunk.strip() for chunk in chunks)
    assert chunks[0][:40] in source
    assert chunks[-1][-30:] in source


def test_chunks_empty_input():
    assert _chunks("   ") == []
