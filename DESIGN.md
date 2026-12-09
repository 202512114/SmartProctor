# Design Document — SmartProctor

All domain terminology in this document strictly follows [`UBIQUITOUS_LANGUAGE.md`](UBIQUITOUS_LANGUAGE.md).

## 1. Five Core Product Rules

1. **Role-Scoped Login & Administrator Authorization**: Every **User** authenticates through **Login** with credentials matching their selected **Role** (`student` or `admin`) to obtain a 24-hour HS256 **JSON Web Token (JWT)** (`backend/Login.py:43-111`), and **Administrator**-only **Protected Endpoint** routes (**Exam** CRUD, **Student** listing/deletion, admin dashboard stats) reject non-**Administrator** callers with HTTP `403` (`backend/ExamManagement.py:226-228`, `backend/StudentManagement.py:14-15`, `backend/AdminDashboard.py:29-31`).
2. **Live-Window Gate on Exam Attempt**: A **Student** may load an **Exam** and initiate an **Exam Attempt** only when its UTC **Exam Status** is `live` (`scheduled_at <= now <= scheduled_at + duration_minutes`) and no **Result Record** already exists for that **Student** and **Exam ID** (`backend/ExamList.py:257-271`).
3. **Correct Option Stripping During Active Exam Attempts**: When delivering a `live` **Exam** to a **Student**, the **Backend** omits `correct_option` (**Correct Option**) from every **Question** payload and returns only the four **Answer Options** (`backend/ExamList.py:273-289`).
4. **Single-Submission Lock & Server-Side Score Calculation**: A **Student** can generate at most one **Result Record** per **Exam**—repeat submissions or post-submission **Proctoring Event** warnings return HTTP `409` (`backend/ExamList.py:331-332, 391-397`)—and the **Backend** calculates **Score**, percentage, and grade (`A` >= 80, `B` >= 60, `C` >= 40, `F` < 40) from `questions.correct_option` and **Question Marks** (`backend/ExamList.py:94-101, 422-477`).
5. **Proctoring Warning Threshold & Cascade Cleanup**: During a `live` **Exam Attempt**, **Frontend** **Face Detection** (6-second intervals via `face-api.js`) and **Tab-Switch Event** listeners post each **Proctoring Event** to `/api/exam-list/<exam_id>/warning` and auto-submit the **Exam** when **Warning Count** reaches 5 (`frontend/src/pages/ExamTaking.jsx:120-137, 191-236`; `backend/ExamList.py:311-369`). Deleting an **Exam** removes its **Question** records (`backend/ExamManagement.py:549-550`), and deleting a **Student** cascades across **Result Record**, **Exam Attempt**, **Answer**, **Proctoring Event** logs, notifications, and **User** records (`backend/StudentManagement.py:61-75`).

## 2. Three Concrete Design Decisions

### Decision 1: Parse, Don't Validate — Canonical UTC Timezone Normalization for Exam Status
- **Principle Applied**: *Parse, Don't Validate* & *Single Source of Truth* for temporal state (Design Judgement).
- **Location**: `backend/ExamManagement.py:38-121` (`parse_datetime`, `to_utc_iso`, `calculate_status`), `backend/ExamList.py:14-91` (`parse_datetime`, `get_exam_status`), `backend/StudentDashboard.py:14-72`, and `frontend/src/pages/ExamManagement.jsx:37-54` (`istLocalToUtcIso`, `utcIsoToIstLocal`).
- **Before**: Prior to commit `8715a71`, the **Backend** stored raw `<input type="datetime-local">` strings (e.g., `"2026-04-27T16:00"`) in **Exam Schedule** (`scheduled_at`) without timezone offsets, parsed them into naive `datetime` objects, and compared them against naive `datetime.utcnow()`. On UTC cloud hosts (Railway) while an **Administrator** entered IST wall-clock times, **Exam Status** drifted by 5 hours 30 minutes.
- **Why Changed**: `parse_datetime` parses **Exam Schedule** into timezone-aware UTC `datetime` values (interpreting legacy naive strings as `Asia/Kolkata` IST via `ZoneInfo` and normalizing to UTC), `to_utc_iso` persists canonical `Z`-suffixed UTC strings, and API responses expose explicit UTC `scheduledAt` and `endsAt` fields so **Frontend** and **Backend** agree on `upcoming` / `live` / `completed` transitions.

### Decision 2: Environment-Driven API Boundary Configuration
- **Principle Applied**: *Dependency Inversion / Configuration Externalization* across the **Frontend**–**Backend** **API Request** boundary.
- **Location**: `frontend/src/config.js:1-14`, `frontend/src/pages/Proctoring.jsx:3,12`, `frontend/src/pages/Results.jsx:3,27`, `tests/conftest.py:9`, `tests/test/test_auth.py:9`, `tests/test/test_exam_attempt.py:16`.
- **Before**: Prior to commit `ec8b1c3`, **Frontend** pages (`Proctoring.jsx`, `Results.jsx`) and integration tests hardcoded `"http://localhost:5000"` inline, causing production Vercel builds to send **API Request** calls to localhost instead of the deployed Railway **Backend**.
- **Why Changed**: All API URLs were centralized behind `API_BASE_URL` in `frontend/src/config.js` (reading `import.meta.env.VITE_API_URL` and logging a console error in production if unset) and `BASE_URL = os.getenv("BASE_URL", "http://localhost:5000")` in tests so the same codebase targets local, staging, and production environments without edits.

### Decision 3: Centralized JWT Guard & Ownership-Filtered Administrator Queries
- **Principle Applied**: *Single Responsibility Principle (SRP)* and *Information Hiding* at the **Protected Endpoint** boundary.
- **Location**: `backend/utils.py:6-39` (`token_required`) and `backend/ExamManagement.py:124-187` (`get_logged_in_admin`, `get_exam_owner_filter`).
- **Before**: Without a shared decorator and owner-filter helper, every **Blueprint** route would duplicate Bearer-header parsing, **JSON Web Token (JWT)** decoding, and **User** lookup, and **Administrator** queries could leak another **Administrator**'s **Exam** documents or fail to match legacy records where `created_by` held `user_id` or **MongoDB Object ID** instead of `admin_id`.
- **Why Changed**: **JSON Web Token (JWT)** extraction, HS256 signature verification, and `users` Collection lookup live once in `token_required` (attaching `request.current_user`), while `get_exam_owner_filter` encapsulates multi-key ownership matching (`admin_id`, `user_id`, `mongo_user_id`) behind one reusable filter across `GET`, `PUT`, and `DELETE` **Exam** routes.

## 3. Architectural Boundary

- **Core Logic vs. MongoDB & Browser Hardware Boundary**:
  - **Persistence Boundary**: Domain helpers (`parse_datetime`, `calculate_status`, `calculate_grade`, `serialize_exam`) are pure functions with zero **MongoDB** imports (`backend/ExamManagement.py:38-121, 206-216`; `backend/ExamList.py:14-101`). Flask **Blueprint** handlers access **MongoDB** solely through `current_app.mongo.db` (`PyMongo`, wired in `backend/app.py:23-24`), isolating application logic from a live **MongoDB** server and enabling offline testing by swapping `app.mongo.db` with an in-memory `FakeDatabase` (`tests/unit_doubles.py:134-162`).
  - **Proctoring Boundary**: Browser camera streams (`navigator.mediaDevices.getUserMedia`) and **Face Detection** (`face-api.js` TinyFaceDetector) remain isolated inside `frontend/src/pages/ExamTaking.jsx:157-214`, crossing into the **Backend** only as JSON **Proctoring Event** payloads over HTTP (`API_BASE_URL`).

## 4. AI Use Disclosure

- **AI Tools Used**: AI coding assistants were used to scaffold **Frontend** React pages, **Backend** **Blueprint** boilerplate, test doubles & AAA unit tests (`tests/*_unit.py`), and draft/verify documentation (`DESIGN.md`, `TESTING.md`).
- **Rejected AI Suggestion**: The AI assistant suggested streaming webcam frames every 6 seconds from `ExamTaking.jsx` to a Flask endpoint as base64 snapshots, storing them in `proctoring_logs.snapshot_url`, and running server-side OpenCV/deep-learning **Face Detection** in Python.
- **Why Rejected**: Processing continuous video frames on a free-tier Railway Python container would exhaust RAM/CPU under concurrent **Exam Attempt** load, bloat **MongoDB** documents with base64 images, and add high upload latency during timed tests. We kept **Face Detection** client-side using static `TinyFaceDetector` weights (`frontend/public/models/`) and send only lightweight JSON **Proctoring Event** metadata (`snapshot_url: ""`) to the **Backend** (`frontend/src/pages/ExamTaking.jsx:107-113`).
