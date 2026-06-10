"""Simple CSV connector – useful as a reference implementation and for tests.

Each CSV row becomes a :class:`RawEvent`. The first column is used as the
external object id; remaining columns are added to ``raw_payload``.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable

from owce.connectors.base import Connector
from owce.envelope import RawEvent


class CSVConnector(Connector):
    """Read records from a CSV file.

    Parameters
    ----------
    tenant_id, source_account_id:
        Standard connector parameters.
    path:
        Path to the CSV file. Must have a header row.
    object_type:
        Value assigned to ``source_object_type`` of every emitted event.
    id_column:
        Name of the column to use as ``source_object_id``. Defaults to
        the first column in the header.
    """

    name = "csv"

    def __init__(
        self,
        tenant_id: str,
        source_account_id: str,
        path: str,
        object_type: str = "row",
        id_column: str | None = None,
    ) -> None:
        super().__init__(tenant_id=tenant_id, source_account_id=source_account_id)
        self.path = Path(path)
        self.object_type = object_type
        self.id_column = id_column

    def fetch(self) -> Iterable[RawEvent]:
        """Read every CSV row and emit one :class:`RawEvent` per row."""
        with self.path.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            id_col = self.id_column or (reader.fieldnames[0] if reader.fieldnames else "id")
            for row in reader:
                yield self.make_event(
                    source_object_type=self.object_type,
                    source_object_id=str(row.get(id_col, "")),
                    raw_payload=dict(row),
                )
