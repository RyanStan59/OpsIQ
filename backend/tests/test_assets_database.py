"""Real PostgreSQL constraints and authenticated asset requests; synthetic data only."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApplicationError
from app.db.session import get_db
from app.models import Asset, Department, Location
from app.schemas.assets import AssetCreate
from app.services.assets import create_asset, get_asset
from app.services.auth import csrf_token, new_session

pytestmark = pytest.mark.integration


@pytest.fixture
def api(anonymous_client, db, actor):
    # Real session/current_user/CSRF checks; only replace the request DB with a test session.
    _, secret = new_session(db, actor, anonymous_client.app.state.settings)
    db.commit()
    anonymous_client.app.dependency_overrides[get_db] = lambda: db
    anonymous_client.cookies.set("opsiq_session", secret)
    anonymous_client.headers.update(
        {"Origin": "http://localhost:5173", "X-CSRF-Token": csrf_token(secret)}
    )
    return anonymous_client


def body(owning_department_id, **changes):
    return {
        "asset_tag": f"DEMO-{uuid4().hex}",
        "name": "Synthetic laptop",
        "category": "laptop",
        "department_id": str(owning_department_id),
        **changes,
    }


def test_authenticated_create_detail_and_minimal_references(api, db, actor):
    location = Location(name=f"Synthetic room {uuid4()}", address="Synthetic private address")
    db.add(location)
    db.commit()
    response = api.post(
        "/api/v1/assets",
        json=body(actor.department_id, asset_tag=" demo-lt-001 ", location_id=str(location.id)),
    )
    assert response.status_code == 201
    saved = response.json()
    assert saved["asset_tag"] == "DEMO-LT-001" and saved["status"] == "in_stock"
    assert saved["serial_number"] is None
    assert set(saved) == {
        "id",
        "asset_tag",
        "name",
        "category",
        "department_id",
        "location_id",
        "serial_number",
        "status",
        "created_at",
        "department",
        "location",
    }
    assert set(saved["department"]) == set(saved["location"]) == {"id", "name"}
    assert saved["department"]["id"] == saved["department_id"]
    assert saved["location"]["id"] == saved["location_id"]
    assert "address" not in response.text and "email" not in response.text
    db.expire_all()
    detail = api.get(f"/api/v1/assets/{saved['id']}")
    assert detail.json() == saved
    assert detail.headers["cache-control"] == "no-store"
    row = db.get(Asset, UUID(saved["id"]))
    assert row.created_at.utcoffset().total_seconds() == 0
    assert api.get(f"/api/v1/assets/{uuid4()}").json()["error"]["code"] == "asset_not_found"


def test_duplicate_tag_rollback_and_serial_duplicates_allowed(api, db, actor):
    data = body(actor.department_id, serial_number="SYNTHETIC-SERIAL")
    assert api.post("/api/v1/assets", json=data).status_code == 201
    conflict = api.post("/api/v1/assets", json={**data, "asset_tag": data["asset_tag"].lower()})
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "asset_tag_exists"
    assert data["asset_tag"] not in conflict.text
    assert db.scalar(select(func.count()).select_from(Asset)) == 1
    assert (
        api.post(
            "/api/v1/assets", json=body(actor.department_id, serial_number="SYNTHETIC-SERIAL")
        ).status_code
        == 201
    )


@pytest.mark.parametrize("field", ["department_id", "location_id"])
def test_missing_reference_saves_nothing(api, db, actor, field):
    response = api.post("/api/v1/assets", json=body(actor.department_id, **{field: str(uuid4())}))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_asset_reference"
    assert db.scalar(select(func.count()).select_from(Asset)) == 0


def test_list_search_literal_characters_and_pagination(api, db, actor):
    assert api.get("/api/v1/assets").json() == {"items": [], "total": 0, "limit": 50, "offset": 0}
    for tag, name in [
        ("FIND_A", "Synthetic laptop"),
        ("FINDB", "100% spare\\room"),
        ("FINDC", "Plain monitor"),
    ]:
        assert (
            api.post(
                "/api/v1/assets", json=body(actor.department_id, asset_tag=tag, name=name)
            ).status_code
            == 201
        )
    # Equal timestamps deliberately exercise the UUID tie-breaker.
    db.execute(text("UPDATE assets SET created_at = '2026-12-09T12:00:00Z'"))
    db.commit()
    first = api.get("/api/v1/assets", params={"q": " find ", "limit": 2}).json()
    last = api.get("/api/v1/assets", params={"q": "FIND", "limit": 2, "offset": 2}).json()
    ids = [item["id"] for item in first["items"] + last["items"]]
    assert ids == sorted(ids, reverse=True) and len(set(ids)) == 3
    assert first["total"] == last["total"] == 3
    assert api.get("/api/v1/assets", params={"offset": 99}).json() == {
        "items": [],
        "total": 3,
        "limit": 50,
        "offset": 99,
    }
    for query, expected in [("lApToP", "FIND_A"), ("_", "FIND_A"), ("%", "FINDB"), ("\\", "FINDB")]:
        page = api.get("/api/v1/assets", params={"q": query}).json()
        assert page["total"] == 1 and page["items"][0]["asset_tag"] == expected
    assert api.get("/api/v1/assets", params={"q": "no matches"}).json()["total"] == 0
    assert api.get("/api/v1/assets", params={"q": "  "}).json()["total"] == 3


@pytest.mark.parametrize("invalid", ["missing_token", "wrong_token", "bad_origin", "inactive"])
def test_real_auth_and_csrf_reject_asset_writes(api, db, actor, invalid):
    if invalid == "missing_token":
        del api.headers["X-CSRF-Token"]
    elif invalid == "wrong_token":
        api.headers["X-CSRF-Token"] = "0" * 64
    elif invalid == "bad_origin":
        api.headers["Origin"] = "https://untrusted.example.test"
    else:
        actor.active = False
        db.commit()
    response = api.post("/api/v1/assets", json=body(actor.department_id))
    assert response.status_code == (401 if invalid == "inactive" else 403)
    assert db.scalar(select(func.count()).select_from(Asset)) == 0
    if invalid == "inactive":
        assert api.get("/api/v1/assets").status_code == 401


@pytest.mark.parametrize(
    "changes",
    [
        {"asset_tag": "lowercase"},
        {"asset_tag": "BAD TAG"},
        {"asset_tag": "_BAD"},
        {"name": "\t\n "},
        {"serial_number": "\t "},
        {"category": "software"},
        {"status": "in_use"},
        {"department_id": None},
        {"department_id": uuid4()},
        {"location_id": uuid4()},
    ],
)
def test_database_rejects_invalid_rows_without_api(db, actor, changes):
    values = {**body(actor.department_id), "department_id": actor.department_id, **changes}
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(Asset(**values))
        db.flush()


def test_references_cannot_be_deleted_while_asset_exists(db):
    department = Department(name=f"Synthetic asset-only department {uuid4()}")
    location = Location(name=f"Synthetic {uuid4()}")
    db.add_all([department, location])
    db.flush()
    create_asset(db, AssetCreate(**body(department.id, location_id=str(location.id))))
    for model, identity, constraint in [
        (Department, department.id, "fk_assets_department_id_departments"),
        (Location, location.id, "fk_assets_location_id_locations"),
    ]:
        with pytest.raises(IntegrityError) as failure, db.begin_nested():
            db.execute(delete(model).where(model.id == identity))
        assert failure.value.orig.diag.constraint_name == constraint


@pytest.mark.parametrize("removed_model", [Department, Location])
def test_reference_deleted_after_read_returns_safe_error(database_engine, removed_model):
    with Session(database_engine) as db:
        department = Department(name=f"Synthetic deletion {uuid4()}")
        location = Location(name=f"Synthetic deletion {uuid4()}")
        db.add_all([department, location])
        db.commit()
        department_id, location_id = department.id, location.id
    try:
        with Session(database_engine) as writer:
            # Keep both cached objects alive: another connection deletes one after this read.
            references = [writer.get(Department, department_id), writer.get(Location, location_id)]
            with Session(database_engine) as remover:
                removed_id = department_id if removed_model is Department else location_id
                remover.execute(delete(removed_model).where(removed_model.id == removed_id))
                remover.commit()
            assert all(references)
            with pytest.raises(ApplicationError) as failure:
                create_asset(
                    writer, AssetCreate(**body(department_id, location_id=str(location_id)))
                )
            assert failure.value.status_code == 422
            assert failure.value.code == "invalid_asset_reference"
            assert (
                writer.scalar(
                    select(func.count())
                    .select_from(Asset)
                    .where(Asset.department_id == department_id)
                )
                == 0
            )
    finally:
        with Session(database_engine) as db:
            db.execute(delete(Asset).where(Asset.department_id == department_id))
            db.execute(delete(Location).where(Location.id == location_id))
            db.execute(delete(Department).where(Department.id == department_id))
            db.commit()


def test_two_connections_compete_for_tag_and_fresh_connection_reads(database_engine):
    # Owned committed rows allow independent connections; clean up only these records.
    with Session(database_engine) as db:
        department = Department(name=f"Synthetic concurrent {uuid4()}")
        db.add(department)
        db.commit()
        department_id = department.id
    data = AssetCreate(**body(department_id))
    barrier = Barrier(2)

    def save():
        with Session(database_engine) as db:
            barrier.wait(timeout=10)
            try:
                return create_asset(db, data).id
            except ApplicationError as exc:
                return exc.code

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(save) for _ in range(2)]
            results = [future.result(timeout=20) for future in futures]
        assert results.count("asset_tag_exists") == 1
        asset_id = next(value for value in results if isinstance(value, UUID))
        with Session(database_engine) as reader:
            asset = get_asset(reader, asset_id)
            assert asset.asset_tag == data.asset_tag
            assert asset.department_id == department_id
            assert (
                reader.scalar(
                    select(func.count())
                    .select_from(Asset)
                    .where(Asset.department_id == department_id)
                )
                == 1
            )
    finally:
        with Session(database_engine) as db:
            db.execute(delete(Asset).where(Asset.department_id == department_id))
            db.execute(delete(Department).where(Department.id == department_id))
            db.commit()
