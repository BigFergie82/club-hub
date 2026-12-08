from datetime import date, datetime, timezone
from decimal import Decimal
import re

import pytest

from clubhub.extensions import db
from clubhub.models import Event, Expense


def csrf(client, path):
    response = client.get(path)
    assert response.status_code == 200
    return re.search(r'name="csrf_token"[^>]*value="([^"]+)"', response.text).group(1)


def login(client, username="officer"):
    response = client.post("/login", data={
        "username": username, "password": "test-account-password", "csrf_token": csrf(client, "/login"),
    })
    assert response.status_code == 302


def expense_data(**changes):
    return {"amount": "0.10", "category": "Travel", "date": "2026-11-20", "description": "Bus fare",
            "event_id": "0", **changes}


@pytest.fixture()
def event_id(app):
    with app.app_context():
        event = Event(club_id=1, title="Away tournament", starts_at=datetime(2026, 11, 20, tzinfo=timezone.utc),
                      location="Gym", description="Tournament")
        db.session.add(event)
        db.session.commit()
        return event.id


def test_officer_can_record_edit_and_delete_expense(client, app, event_id):
    login(client)
    assert "Away tournament (2026-11-19)" in client.get("/expenses/new").text
    response = client.post("/expenses/new", data=expense_data(
        csrf_token=csrf(client, "/expenses/new"), event_id=str(event_id), category=" Travel "
    ), follow_redirects=True)
    assert response.status_code == 200
    assert "Expense recorded." in response.text
    assert "Bus fare" in response.text
    assert "Away tournament" in response.text
    with app.app_context():
        expense = db.session.execute(db.select(Expense)).scalar_one()
        assert (expense.amount, expense.category, expense.event_id) == (Decimal("0.10"), "Travel", event_id)
        expense_id = expense.id

    edit_path = f"/expenses/{expense_id}/edit"
    response = client.post(edit_path, data=expense_data(
        amount="15.25", description="Updated fare", csrf_token=csrf(client, edit_path)
    ))
    assert response.status_code == 302
    with app.app_context():
        expense = db.session.get(Expense, expense_id)
        assert (expense.amount, expense.description, expense.event_id) == (Decimal("15.25"), "Updated fare", None)

    delete_path = f"/expenses/{expense_id}/delete"
    token = csrf(client, delete_path)
    with app.app_context():
        assert db.session.get(Expense, expense_id) is not None
    assert client.post(delete_path).status_code == 400
    assert client.post(delete_path, data={"csrf_token": token}).status_code == 302
    with app.app_context():
        assert db.session.get(Expense, expense_id) is None


def test_filters_and_totals_include_all_matching_entries(client, app, event_id):
    login(client)
    with app.app_context():
        db.session.add_all([
            Expense(club_id=1, amount=Decimal("0.10"), category="Travel", event_id=event_id,
                    date=date(2026, 11, 20), description="Tournament ticket") for _ in range(21)
        ])
        db.session.add(Expense(club_id=1, amount=Decimal("0.20"), category="Food", date=date(2026, 11, 20),
                               description="Team snacks"))
        db.session.commit()

    response = client.get(f"/expenses?category=Travel&event={event_id}&page=2")
    assert response.status_code == 200
    assert "Page 2 of 2" in response.text
    assert "Filtered total <strong>2.10</strong>" in response.text
    assert "Totals by category" in response.text and "Totals by event" in response.text
    assert "Team snacks" not in response.text
    response = client.get("/expenses?event=-1")
    assert "Filtered total <strong>0.20</strong>" in response.text
    assert "Team snacks" in response.text
    assert "Tournament ticket" not in response.text
    assert "Total recorded <strong>2.30</strong>" in client.get("/expenses").text


@pytest.mark.parametrize("changes", [
    {"amount": "0"}, {"amount": "-1.00"}, {"amount": "0.011"}, {"amount": "NaN"},
    {"amount": "Infinity"}, {"amount": "10000000000.00"}, {"amount": "abc"}, {"date": "2026-02-30"},
    {"category": " "}, {"description": " "}, {"event_id": "500"},
])
def test_invalid_expense_fields_are_rejected(client, app, changes):
    login(client)
    response = client.post("/expenses/new", data=expense_data(csrf_token=csrf(client, "/expenses/new"), **changes))
    assert response.status_code == 422
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(Expense)) == 0


def test_expense_routes_require_officer_and_post_requires_csrf(client, app):
    assert client.get("/expenses").status_code == 302
    login(client, "member")
    for path in ("/expenses", "/expenses/new", "/expenses/1/edit", "/expenses/1/delete"):
        assert client.get(path).status_code == 403
    token = csrf(client, "/")
    for path in ("/expenses/new", "/expenses/1/edit", "/expenses/1/delete"):
        assert client.post(path, data=expense_data(csrf_token=token)).status_code == 403
    assert "View expense history" not in client.get("/").text
    client.post("/logout", data={"csrf_token": token})
    login(client)
    assert client.post("/expenses/new", data=expense_data()).status_code == 400
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(Expense)) == 0


def test_event_removal_keeps_expense_in_history(client, app, event_id):
    login(client)
    client.post("/expenses/new", data=expense_data(csrf_token=csrf(client, "/expenses/new"), event_id=str(event_id)))
    path = f"/events/{event_id}/delete"
    assert client.post(path, data={"csrf_token": csrf(client, path)}).status_code == 302
    with app.app_context():
        assert db.session.execute(db.select(Expense)).scalar_one().event_id is None
    response = client.get("/expenses?event=-1")
    assert "Bus fare" in response.text
    assert "Filtered total <strong>0.10</strong>" in response.text
