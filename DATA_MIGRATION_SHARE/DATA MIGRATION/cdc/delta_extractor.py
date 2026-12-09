"""
Delta Extractor for NetSuite Change Data Capture (CDC).
Queries NetSuite for records modified after a given high-watermark timestamp.
"""
from typing import List, Dict, Any, Optional
from connectors.netsuite_odbc import NetSuiteODBCConnector

class DeltaExtractor:
    """
    Extracts delta records from NetSuite using timestamp escape queries.
    """
    def __init__(self, odbc_connector: Optional[NetSuiteODBCConnector] = None):
        self.odbc = odbc_connector or NetSuiteODBCConnector()

    def extract_delta(self, table: str = "customer", watermark: str = "2024-01-01 00:00:00",
                      limit: int = 50) -> List[Dict[str, Any]]:
        """
        Executes an incremental change query against the specified NetSuite table.
        """
        # Ensure timestamp format: YYYY-MM-DD HH:MM:SS
        wm = watermark.strip()
        if len(wm) == 10:
            wm = f"{wm} 00:00:00"

        if table.lower() == "customer":
            cols = ("id, entityid, firstname, lastname, altname, email, phone, "
                    "mobilephone, custentity_nickname, custentity_professional_title, "
                    "custentity_website, comments, datecreated, lastmodifieddate")
        else:
            cols = "id, lastmodifieddate"

        query = f"""
            SELECT TOP {int(limit)} {cols}
            FROM {table}
            WHERE lastmodifieddate > {{ts '{wm}'}}
            ORDER BY lastmodifieddate ASC, id ASC
        """
        col_names, rows = self.odbc.execute_query(query)
        delta_records = []
        for r in rows:
            rec = {col_names[i]: r[i] for i in range(len(col_names))}
            delta_records.append(rec)

        return delta_records
