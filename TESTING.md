# Testing Strategy & Coverage — SmartProctor

All unit tests follow the **Arrange–Act–Assert (AAA)** pattern and run offline against the **Backend** Flask `test_client()` using an in-memory **MongoDB** test double (`tests/unit_doubles.py:134-162`), keeping tests deterministic and independent of a live **MongoDB** instance or port 5000.

## Rule-to-Test Mapping

| Rule (from `DESIGN.md`) | Test File & Line | Status & What Stops Us (if Untested) |
| :--- | :--- | :--- |
| **1. Role-Scoped Login & Administrator Authorization** | `tests/test_auth_unit.py:10-133`<br>`tests/test_exam_management_unit.py:57-75, 117-142`<br>`tests/test_students_and_results_unit.py:108-130` | **Tested** — covers registration, role-mismatch `403`, missing/invalid **JSON Web Token (JWT)** `401`, **Administrator**-only `403` guards, and **Exam** ownership isolation. |
| **2. Live-Window Gate on Exam Attempt** | `tests/test_exam_management_unit.py:32-53`<br>`tests/test_exam_attempt_unit.py:58-98` | **Tested** — covers IST-to-UTC `parse_datetime`, `upcoming`/`live`/`completed` **Exam Status** calculation, `403` on non-live **Exam** requests, and **Exam Attempt** creation when `live`. |
| **3. Correct Option Stripping During Active Exam Attempts** | `tests/test_exam_attempt_unit.py:76-98` | **Tested** — verifies `"correct_option" not in question` for every **Question** returned by `GET /api/exam-list/<exam_id>`. |
| **4. Single-Submission Lock & Server-Side Score Calculation** | `tests/test_exam_attempt_unit.py:48-54, 102-164`<br>`tests/test_students_and_results_unit.py:83-106` | **Tested** — covers grade thresholds (`A`/`B`/`C`/`F`), server-side **Score** calculation, `409` on duplicate submission, and per-**Student** **Result History** isolation. |
| **5. Proctoring Warning Threshold & Cascade Cleanup** | **Backend** **Proctoring Event** persistence & cascade deletes: `tests/test_exam_attempt_unit.py:115-128, 156-164`, `tests/test_exam_management_unit.py:109-115`, `tests/test_students_and_results_unit.py:53-79`<br>**Frontend** 5-warning auto-submit & **Face Detection** loop: **Untested** | **Partially Tested (Frontend Untested)** — What stops us from testing the 5-warning auto-submit, **Tab-Switch Event**, and **Face Detection** loop (`frontend/src/pages/ExamTaking.jsx:120-236`): `frontend/package.json` has no Jest/Vitest/Playwright runner configured, and `face-api.js` + `navigator.mediaDevices.getUserMedia` require browser WebGL/Canvas and camera stream stubs. |

## Summary Metrics

- **Rules Tested**: **4 of 5** product rules are fully tested end-to-end across the **Backend**; Rule 5's **Backend** **Proctoring Event** storage and cascade deletions are tested, while its **Frontend** 5-warning auto-submit trigger remains untested due to the missing **Frontend** test harness.
- **Unit Test Run**: `19 passed` offline via `pytest` (`tests/test_auth_unit.py`, `tests/test_exam_management_unit.py`, `tests/test_exam_attempt_unit.py`, `tests/test_students_and_results_unit.py`).
- **Legacy Live-Server Integration Tests**: `tests/test/test_auth.py`, `tests/test/test_exam_attempt.py`, and `backend/test/test_.py` target a live Flask server (`BASE_URL`) with seeded **MongoDB** test users and `requests`/`httpx`.

## Weak Test Critique

- **Weak Test**: `test_submit_exam_invalid_format` in `tests/test/test_exam_attempt.py:155-162` (and similarly `test_multiple_logins` in `backend/test/test_.py:16-45`).
- **Why It Is Weak**:
  1. `test_submit_exam_invalid_format` sends an invalid payload to a hardcoded `"EX001"` **Exam ID** and asserts `assert resp.status_code in (400, 404)`. If `"EX001"` does not exist in **MongoDB**, the route exits early at `backend/ExamList.py:389` with `404` ("Exam not found") and the test **still passes** without ever exercising the invalid-answers validation check (`400`) at line 402.
  2. `backend/test/test_.py:16-45` ignores the HTTP status of its 5 `/api/auth/register` setup calls (lines 25-30) and only asserts `status_code == 200` on **Login** without validating **JSON Web Token (JWT)** claims, **User** **Role**, or cleanup of randomly created test users.
