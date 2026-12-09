"""
Contract tests for CustomerExtractor (keyset full extract, overlap incremental, DeletedRecord).
"""
from datetime import datetime, timezone
from app.extraction.customer_extractor import CustomerExtractor


class FakeSuiteQLBackend:
    def __init__(self):
        self.queries: list[str] = []

    def iter_pages(self, query: str, limit: int = 1000):
        self.queries.append(query)
        if "WHERE id > 0" in query:
            yield [{"id": 10}, {"id": 20}]
        elif "WHERE id > 20" in query:
            yield [{"id": 30}]
        elif "FROM DeletedRecord" in query:
            yield [{"recordid": 99, "type": "customer"}]
        else:
            yield [{"id": 10, "lastmodifieddate": "2026-12-03 10:00:00"}]


def test_keyset_full_extraction_advances_id_chunks():
    backend = FakeSuiteQLBackend()
    extractor = CustomerExtractor(backend=backend, page_size=2)
    pages = list(extractor.extract_full_keyset(start_after_id=0, chunk_size=2))
    assert pages == [[{"id": 10}, {"id": 20}], [{"id": 30}]]
    assert "WHERE id > 0" in backend.queries[0]
    assert "WHERE id > 20" in backend.queries[1]


def test_incremental_extraction_applies_overlap_window():
    backend = FakeSuiteQLBackend()
    extractor = CustomerExtractor(backend=backend, overlap_minutes=5)
    wm = datetime(2026, 12, 3, 12, 0, 0, tzinfo=timezone.utc)
    rows = list(extractor.extract_incremental(wm))
    assert len(rows) == 1
    assert "2026-12-03 11:55:00" in backend.queries[0]


def test_deleted_customer_extraction_queries_deleted_record():
    backend = FakeSuiteQLBackend()
    extractor = CustomerExtractor(backend=backend, overlap_minutes=5)
    wm = datetime(2026, 12, 3, 12, 0, 0, tzinfo=timezone.utc)
    rows = list(extractor.extract_deleted_customers(wm))
    assert rows == [[{"recordid": 99, "type": "customer"}]]
    assert "FROM DeletedRecord" in backend.queries[0]
