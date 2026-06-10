"""Integration tests for the Postgres + pgvector backends.

These tests only run when ``OWCE_TEST_POSTGRES_DSN`` is set and the
``psycopg`` package is installed. They are skipped on a clean dev box and
in the default CI matrix.

To enable locally::

    docker run --rm -d --name owce-pg -p 5433:5432 \
      -e POSTGRES_PASSWORD=owce ankane/pgvector
    export OWCE_TEST_POSTGRES_DSN=postgresql://postgres:owce@localhost:5433/postgres
    pytest tests/test_storage_postgres.py
"""

from __future__ import annotations

import os
import uuid

import pytest

from owce.models import WorkObject

DSN = os.environ.get("OWCE_TEST_POSTGRES_DSN")
pytestmark = pytest.mark.skipif(not DSN, reason="OWCE_TEST_POSTGRES_DSN not set")

psycopg = pytest.importorskip("psycopg")


@pytest.fixture
def storage():
    from owce.storage.postgres import PostgresStorage

    table = f"owce_test_{uuid.uuid4().hex[:8]}"
    s = PostgresStorage(DSN, model_registry={"workobject": WorkObject}, table=table)
    s.initialize()
    yield s
    with s._require_conn().cursor() as cur:
        cur.execute(f"DROP TABLE {table}")
    s.close()


def test_upsert_get_delete(storage):
    wo = WorkObject(id="wo_1", tenant_id="t1", title="Hello", content="World")
    storage.upsert("workobject", wo)
    out = storage.get("workobject", "wo_1")
    assert out.title == "Hello"
    storage.delete("workobject", "wo_1")
    assert storage.get("workobject", "wo_1") is None


def test_query_filter(storage):
    storage.upsert("workobject", WorkObject(id="a", tenant_id="t1", title="x"))
    storage.upsert("workobject", WorkObject(id="b", tenant_id="t2", title="y"))
    assert len(storage.query("workobject", filters={"tenant_id": "t1"})) == 1
    assert storage.count("workobject") == 2


@pytest.fixture
def vector_index():
    from owce.storage.postgres import PgVectorIndex

    table = f"owce_vec_{uuid.uuid4().hex[:8]}"
    idx = PgVectorIndex(DSN, dim=3, table=table)
    idx.initialize()
    yield idx
    with idx._require_conn().cursor() as cur:
        cur.execute(f"DROP TABLE {table}")
    idx.close()


def test_vector_upsert_and_search(vector_index):
    vector_index.upsert("v1", [1.0, 0.0, 0.0], {"tenant": "t1"})
    vector_index.upsert("v2", [0.0, 1.0, 0.0], {"tenant": "t1"})
    hits = vector_index.search([1.0, 0.0, 0.0], top_k=2)
    assert hits[0][0] == "v1"
    assert hits[0][1] > 0.9


def test_vector_filter(vector_index):
    vector_index.upsert("v1", [1.0, 0.0, 0.0], {"tenant": "t1"})
    vector_index.upsert("v2", [1.0, 0.0, 0.0], {"tenant": "t2"})
    hits = vector_index.search([1.0, 0.0, 0.0], top_k=5, filters={"tenant": "t1"})
    assert [h[0] for h in hits] == ["v1"]
