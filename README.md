# Trade Approval API

A workflow engine for submitting, approving, and executing forward contract trades. Built with FastAPI and Pydantic.

## Requirements

- Python 3.12+

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Running the API

```bash
python3 main.py
```

Interactive docs (Swagger UI) are at `http://localhost:8000/docs`.

## Running the Frontend

```bash
cd frontend && python3 -m http.server 3000
```

Then open `http://localhost:3000` in your browser. The API must be running first.                                                                              

## Running Tests

```bash
PYTHONPATH=. pytest tests/ -v
```

---

## Workflow

Trades follow a structured state machine:

```
Draft → PendingApproval → Approved → SentToCounterparty → Executed
                ↓               ↓              ↓
          NeedsReapproval   Cancelled      Cancelled
                ↓
            Approved
```

| State | Description |
|---|---|
| Draft | Trade created, not yet submitted |
| PendingApproval | Submitted, awaiting approver |
| NeedsReapproval | Approver updated details, requester must reapprove |
| Approved | Approved, ready to send to counterparty |
| SentToCounterparty | Sent for execution |
| Executed | Executed and booked |
| Cancelled | Cancelled at any stage |

---

## API Reference

### Trades

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/trades` | Create a new trade in Draft state |
| `GET` | `/trades` | List all trades (optional `?state=` filter) |
| `GET` | `/trades/{trade_id}` | Get a specific trade |

### Actions

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/trades/{trade_id}/submit` | Requester submits the trade |
| `POST` | `/trades/{trade_id}/approve` | Approver approves (or requester reapproves) |
| `POST` | `/trades/{trade_id}/cancel` | Cancel the trade |
| `POST` | `/trades/{trade_id}/update` | Approver updates trade details (requires reapproval) |
| `POST` | `/trades/{trade_id}/send-to-execute` | Send approved trade to counterparty |
| `POST` | `/trades/{trade_id}/book` | Book the trade once executed |

### History

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/trades/{trade_id}/history` | Full action history with timestamps |
| `GET` | `/trades/{trade_id}/versions/{version}` | Trade details snapshot at a specific version |
| `GET` | `/trades/{trade_id}/diff?v1=0&v2=1` | Field-level diff between two versions |

---

## Example Usage
Note: API usage can also be found in tests/test_api.py which shows the full work flow and execution of trades.

### 1. Create a Trade

```bash
curl -X POST http://localhost:8000/trades \
  -H "Content-Type: application/json" \
  -d '{
    "requester_id": "User1",
    "trading_entity": "Acme Corp",
    "counterparty": "Bank of London",
    "direction": "Buy",
    "notional_currency": "EUR",
    "notional_amount": 1000000,
    "underlying": "EURUSD",
    "trade_date": "2026-04-22",
    "value_date": "2026-04-23",
    "delivery_date": "2026-04-24"
  }'
```

### 2. Submit → Approve

```bash
curl -X POST http://localhost:8000/trades/{trade_id}/submit \
  -H "Content-Type: application/json" \
  -d '{"user_id": "User1"}'

curl -X POST http://localhost:8000/trades/{trade_id}/approve \
  -H "Content-Type: application/json" \
  -d '{"user_id": "User2"}'
```

### 3. Send to Counterparty → Book

```bash
curl -X POST http://localhost:8000/trades/{trade_id}/send-to-execute \
  -H "Content-Type: application/json" \
  -d '{"user_id": "User2"}'

curl -X POST http://localhost:8000/trades/{trade_id}/book \
  -H "Content-Type: application/json" \
  -d '{"user_id": "User1", "strike": 1.0850}'
```

### 4. View History and Diff

```bash
curl http://localhost:8000/trades/{trade_id}/history

curl http://localhost:8000/trades/{trade_id}/diff?v1=0&v2=1
```

---

## Trade Fields

| Field | Description |
|---|---|
| `trading_entity` | Legal entity conducting the trade |
| `counterparty` | Entity on the other side of the trade |
| `direction` | `Buy` or `Sell` |
| `style` | Always `forward` |
| `notional_currency` | ISO 4217 currency code (e.g. EUR, USD, GBP) |
| `notional_amount` | Size of the trade, must be > 0 |
| `underlying` | Currency pair (e.g. EURUSD). Notional currency must be part of it |
| `trade_date` | Date trade is initiated |
| `value_date` | Date trade value is realized |
| `delivery_date` | Date trade assets are delivered |
| `strike` | Agreed rate — only set after execution |

**Validation rule:** `trade_date ≤ value_date ≤ delivery_date`

---

## Authorization Rules

| Action | Who can perform it |
|---|---|
| Submit | Requester only |
| Approve | Any user except the requester |
| Reapprove (after update) | Requester only |
| Update | Approver only |
| SendToExecute | Approver only |
| Cancel | Requester or Approver |
| Book | Requester or Approver |

---

## AI Usage Disclosure

Claude (Anthropic) was used for:
- Assistant in creation of the frontend.
- Formatting of this README file.

## Extra Value
- Frontend - to allow user to interact with the API more readily.
- Ability to extract trade data via frontend into csv file, for external usage.


## Furture Development
- Migrate data to Postgres DB or Snowflake depending on size and structure of dataset.
- Link spot/forward fx values from an external validated source into the strike value. Enabling user to switch to live fx values or defining it themselves.
