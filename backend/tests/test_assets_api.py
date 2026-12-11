"""HTTP/input checks with explicit database mocks; persistence is tested separately."""

from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.schemas.assets import AssetCreate


def payload(**overrides):
    return {
        "asset_tag": "demo-lt-001",
        "name": "Synthetic laptop",
        "category": "laptop",
        "department_id": str(uuid4()),
        **overrides,
    }


@pytest.mark.parametrize(
    "change",
    [
        {"asset_tag": " "},
        {"asset_tag": "TAG WITH SPACE"},
        {"asset_tag": "_TAG"},
        {"asset_tag": "A" * 51},
        {"asset_tag": 123},
        {"name": "\t\n "},
        {"name": "x" * 161},
        {"category": "software"},
        {"department_id": None},
        {"department_id": "not-a-uuid"},
        {"location_id": "not-a-uuid"},
        {"serial_number": " "},
        {"serial_number": "x" * 101},
        {"status": "in_stock"},
        {"version": 1},
        {"assigned_user_id": str(uuid4())},
    ],
)
def test_invalid_create_never_reaches_database(client, change):
    db = MagicMock()
    client.app.dependency_overrides[get_db] = lambda: db
    response = client.post("/api/v1/assets", json=payload(**change))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert response.json()["error"]["request_id"] == response.headers["x-request-id"]
    db.get.assert_not_called()
    db.add.assert_not_called()


@pytest.mark.parametrize("field", ["asset_tag", "name", "category", "department_id"])
def test_required_fields(client, field):
    body = payload()
    del body[field]
    assert client.post("/api/v1/assets", json=body).status_code == 422


@pytest.mark.parametrize(
    "query", ["limit=0", "limit=101", "offset=-1", "offset=bad", "q=" + "x" * 101]
)
def test_invalid_pagination_and_search(client, query):
    assert client.get(f"/api/v1/assets?{query}").status_code == 422


def test_normalization_and_optional_fields():
    data = AssetCreate(**payload(asset_tag=" demo-lt-001 ", name=" Synthetic laptop "))
    assert data.asset_tag == "DEMO-LT-001"
    assert data.name == "Synthetic laptop"
    assert data.location_id is None and data.serial_number is None
    assert AssetCreate(**payload(serial_number=" Demo-Abc ")).serial_number == "Demo-Abc"


@pytest.mark.parametrize(
    "method,path", [("GET", "/assets"), ("GET", f"/assets/{uuid4()}"), ("POST", "/assets")]
)
def test_database_failure_is_safe_and_rolls_back(client, method, path):
    db = MagicMock()
    failure = OperationalError("private SQL", {}, Exception("private database detail"))
    db.scalar.side_effect = failure
    db.scalars.side_effect = failure
    db.get.side_effect = failure
    client.app.dependency_overrides[get_db] = lambda: db
    response = client.request(method, f"/api/v1{path}", json=payload())
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert "private" not in response.text
    db.rollback.assert_called_once()


def test_no_asset_update_routes_and_malformed_detail(client):
    assert client.get("/api/v1/assets/not-a-uuid").status_code == 422
    for method in ["PATCH", "DELETE"]:
        assert client.request(method, f"/api/v1/assets/{uuid4()}").status_code == 405
