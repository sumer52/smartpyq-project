"""Admin sign-in regression coverage using isolated test accounts, not production credentials."""
import pytest


@pytest.mark.asyncio
async def test_admin_sign_in_and_protected_stats(client, admin_user):
    result = await client.post("/api/v1/auth/admin-login", json={
        "email": admin_user.email,
        "password": "AdminPass123!",
    })
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["user"]["role"] == "admin"
    assert body["access_token"]
    result = await client.get("/api/v1/admin/stats", headers={
        "Authorization": f"Bearer {body['access_token']}"
    })
    assert result.status_code == 200


@pytest.mark.asyncio
async def test_student_cannot_sign_in_as_admin(client, test_user):
    result = await client.post("/api/v1/auth/admin-login", json={
        "email": test_user.email,
        "password": "SecurePass123!",
    })
    assert result.status_code == 403
    assert "access_token" not in result.json()


@pytest.mark.asyncio
async def test_admin_wrong_password_rejected(client, admin_user):
    result = await client.post("/api/v1/auth/admin-login", json={
        "email": admin_user.email,
        "password": "invalid-test-password",
    })
    assert result.status_code == 401
    assert "access_token" not in result.json()
