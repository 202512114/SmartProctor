"""
Offline unit tests for authentication, registration, role enforcement, and JWT guard.
Follows Arrange-Act-Assert (AAA) using an in-memory MongoDB test double.
"""
import jwt
from unit_doubles import create_test_app, register_and_login


class TestAuthRegistrationAndLogin:
    def test_register_student_creates_student_profile_and_token(self):
        # Arrange
        flask_app, client, fake_db = create_test_app()

        # Act
        resp = client.post(
            "/api/auth/register",
            json={
                "name": "Aarav Patel",
                "email": "aarav@example.com",
                "password": "secret",
                "role": "student",
            },
        )
        data = resp.get_json()

        # Assert
        assert resp.status_code == 201
        assert data["user"]["role"] == "student"
        assert data["user"]["user_id"] == "U001"
        assert data["user"]["student_id"] == "S001"
        assert fake_db.students.count_documents({"student_id": "S001"}) == 1
        decoded = jwt.decode(
            data["token"], flask_app.config["SECRET_KEY"], algorithms=["HS256"]
        )
        assert decoded["student_id"] == "S001"
        assert decoded["role"] == "student"

    def test_register_duplicate_email_returns_400(self):
        # Arrange
        _, client, _ = create_test_app()
        register_and_login(client, "First", "dup@example.com", "pw", "student")

        # Act
        resp = client.post(
            "/api/auth/register",
            json={
                "name": "Second",
                "email": "dup@example.com",
                "password": "pw",
                "role": "student",
            },
        )

        # Assert
        assert resp.status_code == 400
        assert "exists" in resp.get_json()["message"].lower()

    def test_login_rejects_mismatched_selected_role_with_403(self):
        # Arrange
        _, client, _ = create_test_app()
        register_and_login(client, "Student One", "s1@example.com", "pw123", "student")

        # Act
        resp = client.post(
            "/api/auth/login",
            json={
                "email": "s1@example.com",
                "password": "pw123",
                "selectedRole": "admin",
            },
        )

        # Assert
        assert resp.status_code == 403
        assert "wrong role" in resp.get_json()["message"].lower()

    def test_login_rejects_invalid_password_with_400(self):
        # Arrange
        _, client, _ = create_test_app()
        register_and_login(client, "Admin One", "a1@example.com", "rightpw", "admin")

        # Act
        resp = client.post(
            "/api/auth/login",
            json={"email": "a1@example.com", "password": "wrongpw"},
        )

        # Assert
        assert resp.status_code == 400
        assert "invalid password" in resp.get_json()["message"].lower()


class TestTokenGuard:
    def test_me_requires_bearer_token(self):
        # Arrange
        _, client, _ = create_test_app()

        # Act
        resp = client.get("/api/auth/me")

        # Assert
        assert resp.status_code == 401
        assert "missing" in resp.get_json()["message"].lower()

    def test_me_rejects_tampered_jwt(self):
        # Arrange
        _, client, _ = create_test_app()

        # Act
        resp = client.get(
            "/api/auth/me", headers={"Authorization": "Bearer not.a.valid.jwt"}
        )

        # Assert
        assert resp.status_code == 401
        assert "invalid" in resp.get_json()["message"].lower()

    def test_me_returns_authenticated_admin_profile(self):
        # Arrange
        _, client, _ = create_test_app()
        _, admin_headers = register_and_login(
            client, "Prof. Shah", "shah@example.com", "pw123", "admin"
        )

        # Act
        resp = client.get("/api/auth/me", headers=admin_headers)
        data = resp.get_json()

        # Assert
        assert resp.status_code == 200
        assert data["email"] == "shah@example.com"
        assert data["role"] == "admin"
        assert data["admin_id"] == "A001"
