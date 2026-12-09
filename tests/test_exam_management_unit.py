"""
Offline unit tests for ExamManagement: datetime normalization, exam status calculation,
admin-only access control, ownership scoping, and cascade deletion.
"""
from datetime import datetime, timedelta, timezone
from unit_doubles import create_test_app, register_and_login
import ExamManagement


def _sample_exam_payload(scheduled_at, title="Midterm", marks=10):
    return {
        "title": title,
        "subject": "Software Engineering",
        "duration_minutes": 45,
        "total_marks": marks,
        "scheduled_at": scheduled_at,
        "questions": [
            {
                "question_text": "Which principle separates policy from details?",
                "option_a": "DIP",
                "option_b": "Singleton",
                "option_c": "God Object",
                "option_d": "Polling",
                "correct_option": "A",
                "marks": marks,
            }
        ],
    }


class TestDatetimeAndStatusHelpers:
    def test_parse_datetime_interprets_naive_string_as_ist_and_converts_to_utc(self):
        # Arrange: 10:30 IST equals 05:00 UTC
        naive_ist = "2026-05-01T10:30"

        # Act
        parsed = ExamManagement.parse_datetime(naive_ist)

        # Assert
        assert parsed == datetime(2026, 5, 1, 5, 0, tzinfo=timezone.utc)
        assert ExamManagement.to_utc_iso(parsed) == "2026-05-01T05:00:00Z"

    def test_calculate_status_upcoming_live_completed(self):
        # Arrange
        now = datetime.now(timezone.utc)
        future_iso = ExamManagement.to_utc_iso(now + timedelta(hours=2))
        live_iso = ExamManagement.to_utc_iso(now - timedelta(minutes=10))
        past_iso = ExamManagement.to_utc_iso(now - timedelta(hours=3))

        # Act & Assert
        assert ExamManagement.calculate_status(future_iso, 30) == "upcoming"
        assert ExamManagement.calculate_status(live_iso, 30) == "live"
        assert ExamManagement.calculate_status(past_iso, 30) == "completed"


class TestAdminExamCrudAndOwnership:
    def test_student_cannot_create_exam_returns_403(self):
        # Arrange
        _, client, _ = create_test_app()
        _, student_headers = register_and_login(
            client, "Student", "stu@example.com", "pw", "student"
        )
        future = ExamManagement.to_utc_iso(
            datetime.now(timezone.utc) + timedelta(hours=1)
        )

        # Act
        resp = client.post(
            "/api/exams",
            json=_sample_exam_payload(future),
            headers=student_headers,
        )

        # Assert
        assert resp.status_code == 403

    def test_admin_can_create_update_and_delete_exam_with_question_cascade(self):
        # Arrange
        _, client, fake_db = create_test_app()
        _, admin_headers = register_and_login(
            client, "Admin", "admin@example.com", "pw", "admin"
        )
        future = ExamManagement.to_utc_iso(
            datetime.now(timezone.utc) + timedelta(hours=1)
        )

        # Act: Create
        create_resp = client.post(
            "/api/exams",
            json=_sample_exam_payload(future, title="Quiz 1"),
            headers=admin_headers,
        )
        exam_id = create_resp.get_json()["exam_id"]

        # Assert Create
        assert create_resp.status_code == 201
        assert fake_db.questions.count_documents({"exam_id": exam_id}) == 1
        assert fake_db.notifications.count_documents({"exam_id": exam_id}) == 1

        # Act: Update
        update_resp = client.put(
            f"/api/exams/{exam_id}",
            json=_sample_exam_payload(future, title="Quiz 1 Updated"),
            headers=admin_headers,
        )
        assert update_resp.status_code == 200
        assert fake_db.exams.find_one({"exam_id": exam_id})["title"] == "Quiz 1 Updated"

        # Act: Delete
        del_resp = client.delete(f"/api/exams/{exam_id}", headers=admin_headers)

        # Assert Delete cascades to questions
        assert del_resp.status_code == 200
        assert fake_db.exams.count_documents({"exam_id": exam_id}) == 0
        assert fake_db.questions.count_documents({"exam_id": exam_id}) == 0

    def test_admin_cannot_access_or_delete_another_admins_exam(self):
        # Arrange
        _, client, _ = create_test_app()
        _, admin_a_headers = register_and_login(
            client, "Admin A", "a@example.com", "pw", "admin"
        )
        _, admin_b_headers = register_and_login(
            client, "Admin B", "b@example.com", "pw", "admin"
        )
        future = ExamManagement.to_utc_iso(
            datetime.now(timezone.utc) + timedelta(hours=1)
        )
        create_resp = client.post(
            "/api/exams",
            json=_sample_exam_payload(future),
            headers=admin_a_headers,
        )
        exam_id = create_resp.get_json()["exam_id"]

        # Act
        get_resp = client.get(f"/api/exams/{exam_id}", headers=admin_b_headers)
        del_resp = client.delete(f"/api/exams/{exam_id}", headers=admin_b_headers)

        # Assert
        assert get_resp.status_code == 404
        assert del_resp.status_code == 404
