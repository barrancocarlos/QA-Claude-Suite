# Withdraw 3 EUR · Backoffice approval (any configuration)

A Finance customer withdraws 3 EUR. Then Backoffice approves whatever the withdrawal needs until it completes.

The approval setup on DEV changes over time, so this test does not assume one. Depending on the configuration, the withdrawal may:
- complete with no approval at all (auto-approved)
- stop on a ticket that `admin` approves directly in **Transactions › Transactions › Approvals** (four-eyes off)
- stop on a **four-eyes request** that needs `admin` and then `checker`, in **Pending Approvals** (four-eyes on)
- stop on a **Balance guard** ticket ("Ledger and provider balances differ"), before or after the other approvals, sometimes more than once. A Balance guard can itself be four-eyes or not

Part 2 is a loop: find the next pending item for this withdrawal, approve it the way it asks, and repeat until the withdrawal is Completed.

| Item | Value |
|---|---|
| Apps | Finance, then Backoffice |
| Customer | `finance` (window `chrome-finance`, personal account, header shows the customer's email) |
| First approver | `admin` (window `chrome-admin`, header shows `admin`) |
| Four-eyes approver | `checker` (window `chrome-checker`, header shows `admin-2`) |
| Report | `results/<YYYY-MM-DD>_withdraw-fiat-four-eyes/report.md` |
| Run ID | `QA-AUTO-<YYYYMMDD-HHMM>`, the date and time you start. Use it in every reason or reference field |

> **Real money on DEV.** This moves 3 EUR on a shared DEV account and can't be undone. Submit **one** withdrawal per run. The loop in Part 2 repeats approvals, never the withdrawal.

## Test data

| Item | Value |
|---|---|
| Amount | `3.00` EUR |
| Origin account ("Select account") | EUR account ending in `0000` |
| Destination ("Select Bank Account") | `DE89370400440532013000` |

## Before you start

- All three windows are logged in and show the right user (see `CLAUDE.md`, Credentials and login).
- The `finance` window is in the **personal** account, not a business one.
- The origin account has at least 4 EUR (3 EUR plus the fee).

## Part 1 · Finance: request the withdrawal

| # | Window | Do | Expected |
|---|---|---|---|
| 1 | `chrome-finance` | Check the header shows the customer's email and "ALL SYSTEMS OPERATIONAL" is visible | Right user, personal account |
| 2 | `chrome-finance` | Payments › Withdraw › **Fiat** tab. Note the balance of the origin account shown in "Select account" | Withdraw form opens. Balance noted, ≥ 4 EUR |
| 3 | `chrome-finance` | Amount `3.00`, origin and destination from "Test data", then **Continue**. If it says "Recipient not ready", wait 10 s and click Continue again (up to 3 times) | Review screen: Withdrawal Amount 3 EUR, the fee, Total Debit, the destination, "Payee verified". Note the fee |
| 4 | `chrome-finance` | Click **Confirm Withdrawal** | "Verify operation" dialog opens |
| 5 | `chrome-finance` | If it offers a method, choose **Authenticator app** and Continue. On the code screen, run `python runner/otp_fill.py finance`, then click **Verify** | Dialog closes. Either **"Awaiting approval"** with a reference, or **"Withdrawal complete"**. If it shows "Still processing your withdrawal" first, wait on that screen for up to 1 minute; it changes by itself |
| 6 | `chrome-finance` | Open the transaction history, find the withdrawal and open **View details** | 3 EUR withdrawal. Note the status, date and the full **Operation ID** (= the saga ID used in Backoffice) |

If step 5 shows **"Withdrawal complete"**, or step 6 already shows **Completed**, it was auto-approved. Record `Approval path: auto-approved`, skip Part 2 and go to Part 3.

## Part 2 · Backoffice: approval loop

Repeat **L1–L4** until the withdrawal is Completed (L4), for at most **6 rounds**. Number each round in the report (round 1, round 2…).

### L1 · Check the withdrawal

`chrome-finance`: reload the transaction history.
- **Completed** → leave the loop, go to Part 3.
- **Failed / Rejected / Cancelled** → stop: `RESULT: FAIL`.
- **Pending / processing** → go to L2.

### L2 · Find the next pending item for this withdrawal

Use `chrome-admin` (check the header shows `admin`). Look in **both** places:

| Where | How to tell it is this withdrawal |
|---|---|
| **A.** Sidebar **Transactions › Transactions**, **Approvals** tab, Status = Pending | Row with fiat-withdrawal / `WITHDRAW_FIAT`, the customer, 3,00 EUR, created at the time of step 5. Confirm with Open menu › **View details**: the **Saga ID** equals the Operation ID from step 6 |
| **B.** Sidebar **Pending Approvals** › **All requests** (Status Pending) | Request for this withdrawal (3 EUR, the customer, linked to the saga / Operation ID). Open it to confirm |

Never match by position alone ("first row"): always confirm the saga ID.

- If the row in A says **"Approval request being opened"**, nothing can be clicked yet. Click **Refresh** every 30 s, for up to **10 minutes**.
- If nothing is found in A or B, the saga may still be moving: go back to L1 after 30 s. If the withdrawal is still Pending, nothing is in A or B for **5 minutes**, and no row says "being opened", stop: `RESULT: FAIL`, `withdrawal stuck pending with nothing to approve`.

### L3 · Approve the item the way it asks

Record for every item: where it was (A or B), its kind (**Four eyes** / **Balance guard**, plus the label shown, for example "Ledger and provider balances differ"), its ticket or request ID, the parked step and drift if shown, who approved, and the exact dialog names and messages.

Use reason `<Run ID> approve round <n>`. **Never click Reject.**

**Case 1: direct approval.** The row in A says *"Four-eyes does not apply to this ticket: decide it here."* and has **Approve** / **Reject**.

1. `chrome-admin`: click **Approve** on the row.
2. The **"Approve ticket"** dialog opens. Check that the saga ID in the text matches step 6.
3. Fill the Reason (optional field).
4. If a code field is shown, run `python runner/otp_fill.py admin`.
5. Click **Approve**.

Expected: toast "Ticket approved — saga resumed", and the row leaves the Pending list.

**Case 2: four-eyes request.** The row in A has only **Open request**, or the item is a request in B.

1. **First approval, `admin`** (`chrome-admin`): open the request (Open request in A, or the request in B), then click **Approve**. Fill the reason ("Why do you approve it?"), run `python runner/otp_fill.py admin`, then click **Sign and approve**.
   - Expected: "Approval recorded. Another approver is still needed", **1 of 2**. If it says "Approved and executed" with 1 of 1 instead, this request needed only one approval: skip step 2.
   - If `admin` is shown as the requester, or has no Approve, skip to step 2. The requester can never approve.
2. **Second approval, `checker`** (`chrome-checker`, check the header shows `admin-2`): **Pending Approvals** › **To decide** › open the same request (same ID), then **Approve**. Fill the reason, run `python runner/otp_fill.py checker`, then click **Sign and approve**.
   - Expected: "Approved and executed", **2 of 2**.
3. In **Pending Approvals** › **All requests**, check the request is **Executed**. Note its approvers and its requester.

If a code is rejected, follow `CLAUDE.md` (one retry, then `REASON: OTP_FAILED`).

**Case 3: anything else.** The item looks different from cases 1 and 2 (other buttons, other labels). Don't guess: take a screenshot, describe it, and stop: `RESULT: BLOCKED`, `REASON: unknown approval type`, `USER: admin`, `STEP: L3 round <n>`.

### L4 · Next round

Wait 30 s, then go back to **L1**. A new item, often a Balance guard, can appear after any approval.

If the withdrawal is not Completed after 6 rounds, stop: `RESULT: FAIL`, `too many approval rounds`.

## Part 3 · Result in Finance

| # | Window | Do | Expected |
|---|---|---|---|
| R1 | `chrome-finance` | Reload the transaction history. If it is still processing, check again every 30 s, for up to 3 minutes. Open View details and record the exact final status | Withdrawal **Completed** |
| R2 | `chrome-finance` | Check the origin account balance. If it differs from expected, open the other transactions on that account since step 2 (for example incoming transfers from other tests) and account for them | Balance = step 2 − 3 EUR − fee from step 3 ± other movements on the account during the run, each listed with its ID |
| R3 | `chrome-admin` | In Transactions › Approvals and Pending Approvals, check that nothing is still pending for this saga | Nothing pending for this withdrawal |

## Result rules

- **PASS:** the withdrawal ends **Completed**, the balance adds up (R2), and every item in Part 2 was approved correctly. That includes **auto-approved** (no Backoffice item at all). The number and kind of items, including any Balance guards, do **not** affect the result. Just record them.
- **FAIL:**
  - the withdrawal ends Failed, Rejected or Cancelled, or is not Completed 3 minutes after the last approval
  - a four-eyes request is executed with only one approver's decision when it showed 2 required, or both approvals come from the same user, or an approver is the requester
  - an item stays on "Approval request being opened" for more than 10 minutes
  - the withdrawal is stuck Pending with nothing to approve (L2), or needs more than 6 rounds
  - the balance does not add up after accounting for other movements
- **BLOCKED:** session, user or code problems, as in `CLAUDE.md`. Also:
  - `REASON: no approval permission` if `admin` or `checker` has no Approve where they should have it (screenshot)
  - `REASON: unknown approval type` (L3, case 3)

## Clean-up

- A completed withdrawal can't be reversed. Nothing to undo.
- If the test stopped before Completed, leave the withdrawal and any open tickets or requests as they are. List their IDs under "Left pending" in the report, so a person can approve, reject or cancel them.

## Report

- Use the header from `CLAUDE.md` (Reporting results).
- First line after the header: `Approval path:` and a short summary. Examples:
  - `auto-approved`
  - `Balance guard (direct, admin)`
  - `Four eyes (admin + admin-2) → Balance guard (direct, admin)`
- A table for Part 1: #, result (PASS / FAIL), what you saw.
- A table for Part 2, one row per item: round, where (A / B), kind and label, ticket or request ID, case (1 / 2), approvers, messages seen, result.
- A table for Part 3: R1–R3.
- IDs: withdrawal / saga, every ticket and request. Balances before and after, with any other movements used in R2.
- Screenshots: step 5 (after Verify), step 6, each item in L3 before approving (never while a code is in a field), and R1.
