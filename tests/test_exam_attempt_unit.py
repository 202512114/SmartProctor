"""
Offline unit tests for ExamList: live-window gate, answer-key stripping,
proctoring warning persistence, server-side grading, and single-submission lock.
"""
from datetime import datetime, timedelta, timezone
from unit_doubles import create_test_app, register_and_login
import ExamList
import ExamManagement


def _seed_exam(client, admin_headers, offset_minutes, duration_minutes=30):
    scheduled = ExamManagement.to_utc_iso(
        datetime.now(timezone.utc) + timedelta(minutes=offset_minutes)
    )
    payload = {
        "title": "Design Patterns Exam",
        "subject": "IT643",
        "duration_minutes": duration_minutes,
        "total_marks": 10,
        "scheduled_at": scheduled,
        "questions": [
            {
                "question_text": "Q1",
                "option_a": "Alpha",
                "option_b": "Beta",
                "option_c": "Gamma",
                "option_d": "Delta",
                "correct_option": "B",
                "marks": 5,
            },
            {
                "question_text": "Q2",
                "option_a": "One",
                "option_b": "Two",
                "option_c": "Three",
                "option_d": "Four",
                "correct_option": "D",
                "marks": 5,
            },
        ],
    }
    resp = client.post("/api/exams", json=payload, headers=admin_headers)
    assert resp.status_code == 201
    return resp.get_json()["exam_id"]


class TestGradeBoundaries:
    def test_calculate_grade_thresholds(self):
        # Arrange & Act & Assert
        assert ExamList.calculate_grade(80) == "A"
        assert ExamList.calculate_grade(79.99) == "B"
        assert ExamList.calculate_grade(60) == "B"
        assert ExamList.calculate_grade(40) == "C"
        assert ExamList.calculate_grade(39.99) == "F"


class TestLiveWindowAndAnswerKeyStripping:
    def test_upcoming_exam_is_blocked_with_403(self):
        # Arrange
        _, client, _ = create_test_app()
        _, admin_headers = register_and_login(
            client, "Admin", "admin@example.com", "pw", "admin"
        )
        _, student_headers = register_and_login(
            client, "Student", "stu@example.com", "pw", "student"
        )
        exam_id = _seed_exam(client, admin_headers, offset_minutes=60)

        # Act
        resp = client.get(f"/api/exam-list/{exam_id}", headers=student_headers)

        # Assert
        assert resp.status_code == 403
        assert "not live" in resp.get_json()["message"].lower()

    def test_live_exam_returns_questions_without_correct_option_and_creates_attempt(self):
        # Arrange
        _, client, fake_db = create_test_app()
        _, admin_headers = register_and_login(
            client, "Admin", "admin@example.com", "pw", "admin"
        )
        _, student_headers = register_and_login(
            client, "Student", "stu@example.com", "pw", "student"
        )
        exam_id = _seed_exam(client, admin_headers, offset_minutes=-5, duration_minutes=30)

        # Act
        resp = client.get(f"/api/exam-list/{exam_id}", headers=student_headers)
        data = resp.get_json()

        # Assert
        assert resp.status_code == 200
        assert data["attempt_id"].startswith("AT")
        assert len(data["questions"]) == 2
        for question in data["questions"]:
            assert "correct_option" not in question
            assert len(question["options"]) == 4
        assert fake_db.exam_attempts.count_documents({"exam_id": exam_id}) == 1


class TestWarningsGradingAndSingleSubmission:
    def test_proctoring_warning_saved_and_blocked_after_submission(self):
        # Arrange
        _, client, fake_db = create_test_app()
        _, admin_headers = register_and_login(
            client, "Admin", "admin@example.com", "pw", "admin"
        )
        _, student_headers = register_and_login(
            client, "Student", "stu@example.com", "pw", "student"
        )
        exam_id = _seed_exam(client, admin_headers, offset_minutes=-5, duration_minutes=30)
        start_resp = client.get(f"/api/exam-list/{exam_id}", headers=student_headers)
        questions = start_resp.get_json()["questions"]

        # Act: Log proctoring warning while live
        warn_resp = client.post(
            f"/api/exam-list/{exam_id}/warning",
            json={
                "event_type": "tab_switch",
                "severity": "high",
                "message": "Tab Switch Detected!",
            },
            headers=student_headers,
        )

        # Assert warning persisted
        assert warn_resp.status_code == 201
        assert fake_db.proctoring_logs.count_documents({"event_type": "tab_switch"}) == 1

        # Act: Submit answers (1 right, 1 wrong => 5/10 => 50% => grade C)
        submit_resp = client.post(
            f"/api/exam-list/{exam_id}/submit",
            json={
                "answers": [
                    {"question_id": questions[0]["question_id"], "selected_option": "B"},
                    {"question_id": questions[1]["question_id"], "selected_option": "A"},
                ]
            },
            headers=student_headers,
        )
        result = submit_resp.get_json()["result"]

        # Assert grading
        assert submit_resp.status_code == 201
        assert result["total_score"] == 5
        assert result["total_marks"] == 10
        assert result["percentage"] == 50.0
        assert result["grade"] == "C"

        # Act: Duplicate submission and post-submit warning
        dup_resp = client.post(
            f"/api/exam-list/{exam_id}/submit",
            json={"answers": []},
            headers=student_headers,
        )
        late_warn_resp = client.post(
            f"/api/exam-list/{exam_id}/warning",
            json={"event_type": "no_face"},
            headers=student_headers,
        )

        # Assert single-submission enforcement
        assert dup_resp.status_code == 409
        assert late_warn_resp.status_code == 409
