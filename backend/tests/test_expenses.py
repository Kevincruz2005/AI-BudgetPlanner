def test_create_and_get_expense(client):
    new = {"item": "Cab", "amount": "600", "category": "Travel",
    "spent_on": "2026-11-20"}
    created = client.post("/expenses", json=new)
    assert created.status_code == 201
    expense_id = created.json()["id"]
    fetched = client.get(f"/expenses/{expense_id}")
    assert fetched.status_code == 200
    assert fetched.json()["amount"] == "600.00"


def test_invalid_amount_is_rejected(client):
    bad = {"item": "Cab", "amount": "-5", "category": "Travel",
    "spent_on": "2026-11-20"}
    assert client.post("/expenses", json=bad).status_code == 422


def test_delete_then_missing(client):
    new = {"item": "Cab", "amount": "600", "category": "Travel",
    "spent_on": "2026-11-20"}
    expense_id = client.post("/expenses", json=new).json()["id"]
    assert client.delete(f"/expenses/{expense_id}").status_code ==204
    assert client.get(f"/expenses/{expense_id}").status_code == 404
