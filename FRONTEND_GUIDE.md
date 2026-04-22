# Trade Approval — Frontend Guide

![Frontend Overview](FrondEnd.png)

---

## UI Overview

The frontend is a single-page app that communicates directly with the FastAPI backend at `http://localhost:8000`. It is divided into three panels: **New Trade** (left), **Trade List** (centre), and **Trade Detail** (right).

---

## 1 — New Trade Form (Left Panel)

**What it is:** The entry form for creating a new forward contract trade.

**Fields:**

| Field | Description |
|---|---|
| Trading Entity | Your legal entity (e.g. Acme Corp) |
| Counterparty | The bank or entity on the other side |
| Direction | `Buy` or `Sell` |
| Notional Currency | ISO 4217 code — must be part of the underlying pair |
| Notional Amount | Size of the trade (must be > 0) |
| Underlying | Currency pair, e.g. `EURUSD` |
| Trade Date | Date the trade is initiated |
| Value Date | Date value is realised |
| Delivery Date | Date assets are delivered |

**Action:** Clicking **Create Trade** sends a `POST /trades` request. The trade is created in `Draft` state and immediately appears in the centre panel.

> **Rule:** `trade_date ≤ value_date ≤ delivery_date` — the API will reject invalid date sequences.

---

## 2 — Export CSV (Trade List)

**What it is:** The **Export CSV** button sitting above the trade list in the centre panel.

**Function:** Downloads a CSV snapshot of all trades currently visible in the list. Respects the active tab filter — All / Draft / Pending / Reapproval / Approved / Sent / Executed / Cancelled. Useful for reporting or passing trade data to external tools.

---

## 3 — Acting As (User Input, Top Right)

**What it is:** The `Acting as` text field in the top-right corner of the header.

**Function:** Lets you manually type a user ID (e.g. `User1`, `User2`) to simulate different users. Because the system has no authentication layer, this input controls which user ID is sent with every API call — for example, a trade submitted by `User1` must be approved by a different user. Type a new user ID and press Enter to switch.

---

## 4 — Actions Panel (Trade Detail)

**What it is:** The **ACTIONS** block inside the right-hand trade detail panel, shown when a trade is selected.

**Function:** Surfaces the context-aware actions available to the currently active user for the selected trade's state. Buttons change depending on state and user role:

| Action | Visible When | Permitted User |
|---|---|---|
| Submit | Draft | Requester |
| Approve | PendingApproval | Any user except requester |
| Cancel | Most states | Requester or Approver |
| Send to Execute | Approved | Approver |
| Book | SentToCounterparty | Requester or Approver |

Clicking an action sends the corresponding `POST /trades/{id}/<action>` request and refreshes the trade detail in place.

---

## 5 — Export CSV (History)

**What it is:** The **Export CSV** button inside the **HISTORY** section of the trade detail panel.

**Function:** Downloads a CSV of the full audit trail for the selected trade — every action, the user who performed it, the state transition, and the timestamp. Useful for compliance records or post-trade review.

---

## Full Workflow (Quick Reference)

```
User1 fills New Trade Form → Create Trade (Draft)
  → User1 clicks Submit          → PendingApproval
  → User2 clicks Approve         → Approved
  → User2 clicks Send to Execute → SentToCounterparty
  → User1 or User2 clicks Book   → Executed
```

At any point, **Cancel** is available to the requester or approver. If the approver edits trade details via `update`, the trade moves to `NeedsReapproval` and the requester must re-approve before execution.
