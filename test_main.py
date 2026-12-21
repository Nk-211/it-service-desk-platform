import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import main


@pytest.fixture()
def client():
    """Use a throwaway in-memory database so tests never touch service_desk.db."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    main.Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine)

    def override_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    main.app.dependency_overrides[main.db] = override_db
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "impact, urgency, expected",
    [
        ("High", "High", "Critical"),
        ("High", "Low", "High"),
        ("Low", "High", "High"),
        ("Medium", "Low", "Medium"),
        ("Low", "Medium", "Medium"),
        ("Low", "Low", "Low"),
    ],
)
def test_priority_from_impact_and_urgency(impact, urgency, expected):
    assert main.priority(impact, urgency) == expected


def test_create_ticket_sets_priority_and_defaults(client):
    response = client.post(
        "/tickets",
        json={
            "title": "Cannot print",
            "description": "Printer offline on level 2",
            "category": "Printer",
            "impact": "High",
            "urgency": "High",
        },
    )
    assert response.status_code == 200
    ticket = response.json()
    assert ticket["priority"] == "Critical"
    assert ticket["status"] == "Open"
    assert ticket["assigned_to"] == "Unassigned"


def test_list_tickets_can_filter_by_status(client):
    client.post("/tickets", json={"title": "A", "description": "first"})
    second = client.post("/tickets", json={"title": "B", "description": "second"}).json()
    client.patch(f"/tickets/{second['id']}", json={"status": "Resolved"})

    resolved = client.get("/tickets", params={"status": "Resolved"}).json()
    assert [t["title"] for t in resolved] == ["B"]
    assert len(client.get("/tickets").json()) == 2


def test_update_ticket_records_resolution(client):
    created = client.post("/tickets", json={"title": "VPN", "description": "Cannot connect"}).json()
    response = client.patch(
        f"/tickets/{created['id']}",
        json={"status": "Resolved", "assigned_to": "Sam", "resolution": "Reset VPN profile"},
    )
    assert response.status_code == 200
    updated = response.json()
    assert updated["status"] == "Resolved"
    assert updated["assigned_to"] == "Sam"
    assert updated["resolution"] == "Reset VPN profile"


def test_missing_ticket_returns_404(client):
    assert client.get("/tickets/999").status_code == 404
    assert client.patch("/tickets/999", json={"status": "Closed"}).status_code == 404
