from budget_api.seed import main as seed


def test_november_matches_the_brief(client):
    seed()
    summary = client.get("/months/2026-11/summary").json()

    assert summary["spent"] == "105500.00"
    assert summary["savings"] == "44500.00"
    assert summary["goal_met"] is True
    assert summary["top_day"] == "2026-11-14"
    assert summary["top_day_spent"] == "81350.00"
    assert summary["by_category"]["Food"] == "4650.00"


def test_budget_warnings(client):
    seed()
    budgets = client.get("/months/2026-11/summary").json()["budgets"]
    warnings = {b["category"]: b["warning"] for b in budgets}

    assert warnings["Food"] is None  # 4,650 of 6,000 = 77.5%
    assert warnings["Utilities"] == "80%"  # 2,350 of 2,500 = 94%
    assert warnings["Electronics"] == "100%"  # 79,900 of 50,000


def test_invalid_month_is_rejected(client):
    assert client.get("/months/2026-13/summary").status_code == 422
