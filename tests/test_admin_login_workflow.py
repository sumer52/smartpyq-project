"""Real admin sign-in/authorization against an isolated, disposable SQLite database."""
import pytest


@pytest.mark.asyncio
async def test_admin_login_issues_token_and_grants_admin_access(client, admin_user):
    response = await client.post("/api/v1/auth/admin-login", json={
        "email": admin_user.email, "password": "AdminPass123!",
    })
    assert response.status_code == 200
    data = response.json()
    assert data["user"]["role"] == "admin"
    assert data["access_token"] and data["refresh_token"]
    headers = {"Authorization": f"Bearer {data['access_token']}"}
    for endpoint in ("/api/v1/admin/stats", "/api/v1/admin/users", "/api/v1/papers/pending-review"):
        response = await client.get(endpoint, headers=headers)
        assert response.status_code == 200, endpoint


@pytest.mark.asyncio
async def test_student_cannot_obtain_admin_token(client, test_user):
    response = await client.post("/api/v1/auth/admin-login", json={
        "email": test_user.email, "password": "SecurePass123!",
    })
    assert response.status_code == 403
    assert "access_token" not in response.json()


@pytest.mark.asyncio
async def test_incorrect_admin_password_and_guest_denied(client, admin_user):
    response = await client.post("/api/v1/auth/admin-login", json={
        "email": admin_user.email, "password": "WrongPass123!",
    })
    assert response.status_code == 401
    assert "access_token" not in response.json()
    for endpoint in ("/api/v1/admin/stats", "/api/v1/admin/users", "/api/v1/papers/pending-review"):
        response = await client.get(endpoint)
        assert response.status_code in (401, 403), endpoint
