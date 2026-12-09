"""
Offline unit tests for StudentManagement, Results isolation, and AdminDashboard stats.
Follows Arrange-Act-Assert (AAA) with an in-memory MongoDB test double.
"""
from datetime import datetime, timedelta, timezone
from unit_doubles import create_test_app, register_and_login
import ExamManagement


def _complete_exam_for_student(client, admin_headers, student_headers):
    scheduled = ExamManagement.to_utc_iso(
        datetime.now(timezone.utc) - timedelta(minutes=5)
    )
    create_resp = client.post(
        "/api/exams",
        json={
            "title": "Unit Test Exam",
            "subject": "Testing",
            "duration_minutes": 30,
            "total_marks": 10,
            "scheduled_at": scheduled,
            "questions": [
                {
                    "question_text": "2+2?",
                    "option_a": "3",
                    "option_b": "4",
                    "option_c": "5",
                    "option_d": "6",
                    "correct_option": "B",
                    "marks": 10,
                }
            ],
        },
        headers=admin_headers,
    )
    exam_id = create_resp.get_json()["exam_id"]
    detail_resp = client.get(f"/api/exam-list/{exam_id}", headers=student_headers)
    q_id = detail_resp.get_json()["questions"][0]["question_id"]
    client.post(
        f"/api/exam-list/{exam_id}/warning",
        json={"event_type": "no_face", "severity": "medium"},
        headers=student_headers,
    )
    client.post(
        f"/api/exam-list/{exam_id}/submit",
        json={"answers": [{"question_id": q_id, "selected_option": "B"}]},
        headers=student_headers,
    )
    return exam_id


class TestStudentManagementAndCascadeDelete:
    def test_delete_student_cascades_across_dependent_collections(self):
        # Arrange
        _, client, fake_db = create_test_app()
        _, admin_headers = register_and_login(
            client, "Admin", "admin@example.com", "pw", "admin"
        )
        student_data, student_headers = register_and_login(
            client, "Riya", "riya@example.com", "pw", "student"
        )
        student_id = student_data["user"]["student_id"]
        _complete_exam_for_student(client, admin_headers, student_headers)

        assert fake_db.results.count_documents({"student_id": student_id}) == 1
        assert fake_db.exam_attempts.count_documents({"student_id": student_id}) == 1
        assert fake_db.proctoring_logs.count_documents({}) == 1

        # Act
        del_resp = client.delete(f"/api/students/{student_id}", headers=admin_headers)

        # Assert
        assert del_resp.status_code == 200
        assert fake_db.students.count_documents({"student_id": student_id}) == 0
        assert fake_db.results.count_documents({"student_id": student_id}) == 0
        assert fake_db.exam_attempts.count_documents({"student_id": student_id}) == 0
        assert fake_db.answers.count_documents({}) == 0
        assert fake_db.proctoring_logs.count_documents({}) == 0
        assert fake_db.users.count_documents({"email": "riya@example.com"}) == 0


class TestResultsAndDashboardIsolation:
    def test_results_endpoint_scopes_student_to_own_records(self):
        # Arrange
        _, client, _ = create_test_app()
        _, admin_headers = register_and_login(
            client, "Admin", "admin@example.com", "pw", "admin"
        )
        _, student1_headers = register_and_login(
            client, "S1", "s1@example.com", "pw", "student"
        )
        _, student2_headers = register_and_login(
            client, "S2", "s2@example.com", "pw", "student"
        )
        _complete_exam_for_student(client, admin_headers, student1_headers)

        # Act
        s1_resp = client.get("/api/results/", headers=student1_headers)
        s2_resp = client.get("/api/results/", headers=student2_headers)
        admin_resp = client.get("/api/results/", headers=admin_headers)

        # Assert
        assert len(s1_resp.get_json()["results"]) == 1
        assert s1_resp.get_json()["results"][0]["warnings"] == 1
        assert len(s2_resp.get_json()["results"]) == 0
        assert len(admin_resp.get_json()["results"]) == 1

    def test_admin_dashboard_stats_computes_metrics_and_blocks_students(self):
        # Arrange
        _, client, _ = create_test_app()
        _, admin_headers = register_and_login(
            client, "Admin", "admin@example.com", "pw", "admin"
        )
        _, student_headers = register_and_login(
            client, "S1", "s1@example.com", "pw", "student"
        )
        _complete_exam_for_student(client, admin_headers, student_headers)

        # Act
        admin_stats = client.get("/api/dashboard/stats", headers=admin_headers)
        student_stats = client.get("/api/dashboard/stats", headers=student_headers)

        # Assert
        assert admin_stats.status_code == 200
        body = admin_stats.get_json()
        assert body["exams"] == 1
        assert body["students"] == 1
        assert body["warnings"] == 1
        assert body["avgScore"] == 100.0
        assert student_stats.status_code == 403
