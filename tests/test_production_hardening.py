"""Regression coverage for the 512 MiB deployment and safe OCR logging."""
import logging
import math
from PIL import Image
import pytest

from app.core import logging as app_logging
from app.core.config import settings
from app.services import document_analyzer, vision_ocr
from app.services.analysis_service import _cluster_similar
from app.services.sparse_tfidf import normalized_vectors, cosine


def test_sparse_tfidf_matches_previous_vectorizer():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    texts = [
        "Define database normalization and explain first normal form.",
        "Explain database normalization and define first normal form.",
        "Compute kurtosis for a binomial distribution.",
        "and the or",
    ]
    vectors = normalized_vectors(texts)
    expected = cosine_similarity(TfidfVectorizer(stop_words="english").fit_transform(texts))
    for i, a in enumerate(vectors):
        for j, b in enumerate(vectors):
            assert math.isclose(cosine(a, b), expected[i, j], abs_tol=1e-12)


def test_sparse_complete_link_avoids_false_numeric_matches():
    texts = [
        "Explain the advantages of database normalization.",
        "Explain advantages of database normalization.",
        "Explain database normalization without advantages.",
        "Calculate the sum of the first 20 natural numbers.",
        "Calculate the sum of the first 30 natural numbers.",
    ]
    assert _cluster_similar(texts, .65) == [[0, 1]]


def test_gemini_auth_is_header_only(monkeypatch):
    secret = "fake-test-key-never-production"
    monkeypatch.setattr(settings, "GEMINI_API_KEY", secret)
    def post(url, **kwargs):
        assert "?" not in url and secret not in url
        assert "params" not in kwargs
        assert kwargs["headers"]["x-goog-api-key"] == secret
        class Response:
            def raise_for_status(self): pass
            def json(self): return {"candidates": [{"content": {"parts": [{"text": "Example"}]}}]}
        return Response()
    monkeypatch.setattr(vision_ocr.httpx, "post", post)
    assert vision_ocr._gemini_request("encoded", "image/jpeg", 5)[0] == "Example"


def test_secrets_redacted_even_in_traceback(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "mock-secret-gemini")
    try:
        raise ValueError("https://provider.invalid/?key=hidden-test-token")
    except ValueError:
        import sys
        record = logging.LogRecord("app", logging.ERROR, __file__, 1,
            "key was %s and database postgresql://owner:fake-db-password@host/db",
            ("mock-secret-gemini",), sys.exc_info())
    assert app_logging.SecretSafeFilter().filter(record)
    rendered = app_logging.SecretSafeFormatter().format(record)
    assert all(value not in rendered for value in ("mock-secret-gemini","hidden-test-token","fake-db-password"))
    assert "[REDACTED]" in rendered


def test_local_ocr_cannot_run_when_disabled(monkeypatch):
    monkeypatch.setattr(settings, "ENABLE_OCR", False)
    with pytest.raises(ValueError, match="Local OCR is disabled"):
        document_analyzer.ocr_image("unused.jpg")


def test_large_image_processing_bounds_working_image():
    from app.services.image_pipeline import load_image, MAX_SIDE
    with Image.new("RGB", (4000, 3000), "white") as im:
        with load_image(im) as bounded:
            assert max(bounded.size) <= MAX_SIDE
        assert im.size == (4000, 3000)


def test_production_retrieval_is_sparse_and_honestly_labeled(monkeypatch):
    from app.ai.retrieval.semantic import SemanticIndex
    monkeypatch.setattr(settings, "ENV", "production")
    index = SemanticIndex([{"question_id": 1, "text": "database normalization"},
                           {"question_id": 2, "text": "calculate mean and variance"}])
    assert index.available
    assert index.info().backend == "sparse-tfidf"
    assert index.search("database")[0]["question_id"] == "1"
    assert index.pair_cosine(0, 1) is None


def test_storage_backup_verifies_nested_objects(monkeypatch, tmp_path):
    import io
    import json
    import zipfile
    from hashlib import sha256
    from app.scripts import backup_supabase_storage as storage
    files = {"one.pdf": b"%PDF-1.7\na", "nested/two.pdf": b"%PDF-1.7\nb"}
    def fake_request(url, key, body=None):
        if body is not None:
            prefix = body["prefix"]
            entries = (
                [{"name": "one.pdf", "id": "a", "metadata": {"size": len(files["one.pdf"])}},
                 {"name": "nested", "id": None}] if not prefix else
                [{"name": "two.pdf", "id": "b", "metadata": {"size": len(files["nested/two.pdf"])}}]
            )
            return io.BytesIO(json.dumps(entries).encode())
        return io.BytesIO(files[url.split("/bucket/")[1]])
    monkeypatch.setattr(storage, "request", fake_request)
    dest = tmp_path / "backup.zip"
    storage.backup("https://example.invalid/storage/v1", "fake", "bucket", dest)
    with zipfile.ZipFile(dest) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert len(manifest["objects"]) == 2
        for obj in manifest["objects"]:
            assert archive.read(obj["archive_path"]) == files[obj["key"]]
            assert obj["sha256"] == sha256(files[obj["key"]]).hexdigest()
    assert not dest.with_suffix(".partial").exists()


def test_storage_backup_rejects_changed_inventory(monkeypatch, tmp_path):
    import io
    from app.scripts import backup_supabase_storage as storage
    before = {"a.pdf": {"size": 3, "id": "a"}}
    after = {"a.pdf": {"size": 3, "id": "b"}}
    inventories = iter([before, after])
    monkeypatch.setattr(storage, "inventory", lambda *args: next(inventories))
    monkeypatch.setattr(storage, "request", lambda *args: io.BytesIO(b"abc"))
    output = tmp_path / "backup.zip"
    with pytest.raises(RuntimeError, match="Bucket changed"):
        storage.backup("https://example.invalid/storage/v1", "fake", "bucket", output)
    assert not output.exists() and not output.with_suffix(".partial").exists()
