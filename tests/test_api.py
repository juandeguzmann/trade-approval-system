"""
End to End tests covering:
- 4 Example scenarios stated in the document.
"""

from fastapi.testclient import TestClient
from main import app
from trade_approval.request_models import CreateTradeRequest, UserRequest, UpdateTradeRequest

client = TestClient(app)

trade = CreateTradeRequest(
    requester_id="User1",
    trading_entity="Acme Corp",
    counterparty="Bank of London",
    direction="Buy",
    notional_currency="EUR",
    notional_amount=1000000,
    underlying="EURUSD",
    trade_date="2026-04-20",
    value_date="2026-04-21",
    delivery_date="2026-04-22"
)

requester = UserRequest(user_id="User1")
approver = UserRequest(user_id="User2")
update_request = UpdateTradeRequest(user_id="User2", notional_amount=1200000)

#  A user submits a trade for approval, and it is approved.
def test_trade_created_submitted_approved():
    draft_response = client.post("/trades", json=trade.model_dump(mode="json"))
    trade_id = draft_response.json()["id"]

    assert draft_response.status_code == 200
    assert draft_response.json()["state"] == "Draft"

    submission_response = client.post(
        f"/trades/{trade_id}/submit",
        json=requester.model_dump(mode="json")
    )

    assert submission_response.status_code == 200
    assert submission_response.json()["state"] == "PendingApproval"

    approve_response = client.post(
        f"/trades/{trade_id}/approve",
        json=approver.model_dump(mode="json")
    )

    assert approve_response.status_code == 200
    assert approve_response.json()["state"] == "Approved"

    historical_response = client.get(f"/trades/{trade_id}/history")

    assert historical_response.status_code == 200
    assert len(historical_response.json()) == 2
    assert historical_response.json()[0]["action"] == "submit"
    assert historical_response.json()[1]["action"] == "approve"

# An approver updates the trade details, requiring reapproval.
def test_trade_update_and_reapprove():
    draft_response = client.post("/trades", json=trade.model_dump(mode="json"))
    trade_id = draft_response.json()["id"]

    assert draft_response.status_code == 200
    assert draft_response.json()["state"] == "Draft"

    submission_response = client.post(
        f"/trades/{trade_id}/submit",
        json=requester.model_dump(mode="json")
    )

    assert submission_response.status_code == 200
    assert submission_response.json()["state"] == "PendingApproval"

    update_response = client.post(
        f"/trades/{trade_id}/update",
        json=update_request.model_dump(mode="json")
    )

    assert update_response.status_code == 200
    assert update_response.json()["state"] == "NeedsReapproval"
    assert update_response.json()["details"]["notional_amount"] == 1200000

    reapprove_response = client.post(
        f"/trades/{trade_id}/approve",
        json=requester.model_dump(mode="json")
    )

    assert reapprove_response.status_code == 200
    assert reapprove_response.json()["state"] == "Approved"

    diff_response = client.get(f"/trades/{trade_id}/diff?v1=0&v2=1")

    assert diff_response.status_code == 200
    assert "notional_amount" in diff_response.json()
    assert diff_response.json()["notional_amount"] == [1000000, 1200000]

# An approved trade is sent to the counterparty and marked as executed.
def test_trade_execution():
    draft_response = client.post("/trades", json=trade.model_dump(mode="json"))
    trade_id = draft_response.json()["id"]

    assert draft_response.status_code == 200
    assert draft_response.json()["state"] == "Draft"

    submission_response = client.post(
        f"/trades/{trade_id}/submit",
        json=requester.model_dump(mode="json")
    )

    assert submission_response.status_code == 200
    assert submission_response.json()["state"] == "PendingApproval"

    approve_response = client.post(
        f"/trades/{trade_id}/approve",
        json=approver.model_dump(mode="json")
    )

    assert approve_response.status_code == 200
    assert approve_response.json()["state"] == "Approved"

    send_response = client.post(
        f"/trades/{trade_id}/send-to-execute",
        json=approver.model_dump(mode="json")
    )

    assert send_response.status_code == 200
    assert send_response.json()["state"] == "SentToCounterparty"

    book_response = client.post(
        f"/trades/{trade_id}/book",
        json={"user_id": "User1", "strike": 1.0850}
    )

    assert book_response.status_code == 200
    assert book_response.json()["state"] == "Executed"
    assert book_response.json()["details"]["strike"] == 1.0850

# Viewing History and Differences
def test_trade_history_and_diff():
    draft_response = client.post("/trades", json=trade.model_dump(mode="json"))
    trade_id = draft_response.json()["id"]

    client.post(f"/trades/{trade_id}/submit", json=requester.model_dump(mode="json"))
    client.post(f"/trades/{trade_id}/update", json=update_request.model_dump(mode="json"))
    client.post(f"/trades/{trade_id}/approve", json=requester.model_dump(mode="json"))

    history_response = client.get(f"/trades/{trade_id}/history")

    assert history_response.status_code == 200
    assert len(history_response.json()) == 3
    assert history_response.json()[0]["action"] == "submit"
    assert history_response.json()[1]["action"] == "update"
    assert history_response.json()[2]["action"] == "approve"

    diff_response = client.get(f"/trades/{trade_id}/diff?v1=0&v2=1")

    assert diff_response.status_code == 200
    assert "notional_amount" in diff_response.json()
    assert diff_response.json()["notional_amount"] == [1000000, 1200000]
