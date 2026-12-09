"""
Pilot Customer Extractor (Module A & C).
Supports keyset-chunked full extraction (bypassing SuiteQL's 100,000-row offset cap),
overlapping-window incremental extraction, and DeletedRecord extraction.
"""
from datetime import datetime, timedelta, timezone
from typing import Any, Iterator, Protocol

CUSTOMER_COLUMNS = (
    "id",
    "entityid",
    "companyname",
    "firstname",
    "lastname",
    "altname",
    "email",
    "phone",
    "mobilephone",
    "isperson",
    "isinactive",
    "entitystatus",
    "currency",
    "balancesearch",
    "overduebalancesearch",
    "datecreated",
    "lastmodifieddate",
)


class SuiteQLBackend(Protocol):
    def iter_pages(self, query: str, limit: int = 1000) -> Iterator[list[dict[str, Any]]]:
        ...


class CustomerExtractor:
    """Extracts Customer records and DeletedRecord events from NetSuite via SuiteQL."""

    def __init__(self, backend: SuiteQLBackend, page_size: int = 1000, overlap_minutes: int = 5):
        self.backend = backend
        self.page_size = page_size
        self.overlap_minutes = overlap_minutes

    def extract_full_keyset(self, start_after_id: int = 0, chunk_size: int = 50_000) -> Iterator[list[dict[str, Any]]]:
        """
        Resumable full extraction using keyset pagination (id > last_id).
        Each chunk stays well below SuiteQL's 100,000-row offset ceiling.
        """
        last_id = int(start_after_id)
        cols = ", ".join(CUSTOMER_COLUMNS)
        while True:
            query = (
                f"SELECT {cols} FROM customer "
                f"WHERE id > {last_id} "
                f"ORDER BY id ASC"
            )
            fetched_in_chunk = 0
            for page in self.backend.iter_pages(query=query, limit=self.page_size):
                if not page:
                    continue
                yield page
                fetched_in_chunk += len(page)
                last_id = max(int(row["id"]) for row in page)
                if fetched_in_chunk >= chunk_size:
                    break

            if fetched_in_chunk < chunk_size:
                break

    def extract_incremental(self, watermark_utc: datetime) -> Iterator[list[dict[str, Any]]]:
        """
        Extract customers modified since (watermark_utc - overlap_minutes).
        Overlapping window prevents missing records from clock skew or in-flight commits.
        """
        if watermark_utc.tzinfo is None:
            watermark_utc = watermark_utc.replace(tzinfo=timezone.utc)
        window_start = watermark_utc - timedelta(minutes=self.overlap_minutes)
        ts_str = window_start.strftime("%Y-%m-%d %H:%M:%S")
        cols = ", ".join(CUSTOMER_COLUMNS)
        query = (
            f"SELECT {cols} FROM customer "
            f"WHERE lastmodifieddate >= TO_DATE('{ts_str}', 'YYYY-MM-DD HH24:MI:SS') "
            f"ORDER BY lastmodifieddate ASC, id ASC"
        )
        yield from self.backend.iter_pages(query=query, limit=self.page_size)

    def extract_deleted_customers(self, watermark_utc: datetime) -> Iterator[list[dict[str, Any]]]:
        """
        Poll NetSuite's DeletedRecord table for deleted parent customer records.
        Note: DeletedRecord has finite retention and tracks parent deletions only.
        """
        if watermark_utc.tzinfo is None:
            watermark_utc = watermark_utc.replace(tzinfo=timezone.utc)
        window_start = watermark_utc - timedelta(minutes=self.overlap_minutes)
        ts_str = window_start.strftime("%Y-%m-%d %H:%M:%S")
        query = (
            "SELECT recordid, type, deleteddate, deletedby, context, name "
            "FROM DeletedRecord "
            "WHERE type = 'customer' "
            f"AND deleteddate >= TO_DATE('{ts_str}', 'YYYY-MM-DD HH24:MI:SS') "
            "ORDER BY deleteddate ASC"
        )
        yield from self.backend.iter_pages(query=query, limit=self.page_size)
