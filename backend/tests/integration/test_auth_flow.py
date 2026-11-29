def test_register_creates_user(client):
    response = client.post(
        "/api/auth/register",
        json={"name": "New User", "email": "newuser@example.com", "password": "password123"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "newuser@example.com"
    assert "password" not in data


def test_register_rejects_duplicate_email(client, registered_user):
    response = client.post("/api/auth/register", json=registered_user)
    assert response.status_code == 400


def test_register_rejects_short_password(client):
    response = client.post(
        "/api/auth/register",
        json={"name": "X", "email": "shortpw@example.com", "password": "123"},
    )
    assert response.status_code == 422


def test_login_succeeds_with_correct_credentials(client, registered_user):
    response = client.post(
        "/api/auth/login",
        json={"email": registered_user["email"], "password": registered_user["password"]},
    )
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_login_fails_with_wrong_password(client, registered_user):
    response = client.post(
        "/api/auth/login",
        json={"email": registered_user["email"], "password": "wrongpassword"},
    )
    assert response.status_code == 401


def test_protected_route_rejects_missing_token(client):
    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_protected_route_accepts_valid_token(client, auth_headers):
    response = client.get("/api/auth/me", headers=auth_headers)
    assert response.status_code == 200


def test_login_sets_refresh_cookie_and_can_refresh(client, registered_user):
    login_res = client.post(
        "/api/auth/login",
        json={"email": registered_user["email"], "password": registered_user["password"]},
    )
    assert login_res.status_code == 200
    assert "refresh_token" in login_res.cookies

    # Call refresh endpoint with cookie
    refresh_res = client.post("/api/auth/refresh")
    assert refresh_res.status_code == 200
    assert "access_token" in refresh_res.json()
    assert "refresh_token" in refresh_res.cookies


def test_refresh_token_rotation_prevents_reuse(client, registered_user):
    login_res = client.post(
        "/api/auth/login",
        json={"email": registered_user["email"], "password": registered_user["password"]},
    )
    old_refresh_cookie = login_res.cookies.get("refresh_token")

    # First refresh succeeds and rotates
    refresh_1 = client.post("/api/auth/refresh")
    assert refresh_1.status_code == 200

    # Re-using the old refresh cookie must trigger reuse detection and be rejected
    client.cookies.set("refresh_token", old_refresh_cookie)
    reuse_attempt = client.post("/api/auth/refresh")
    assert reuse_attempt.status_code == 401


def test_change_password_and_login(client, registered_user, auth_headers):
    # Change password
    change_res = client.post(
        "/api/auth/change-password",
        json={
            "current_password": registered_user["password"],
            "new_password": "NewSecurePassword123!",
            "confirm_new_password": "NewSecurePassword123!",
        },
        headers=auth_headers,
    )
    assert change_res.status_code == 200

    # Old password no longer works
    fail_res = client.post(
        "/api/auth/login",
        json={"email": registered_user["email"], "password": registered_user["password"]},
    )
    assert fail_res.status_code == 401

    # New password works
    success_res = client.post(
        "/api/auth/login",
        json={"email": registered_user["email"], "password": "NewSecurePassword123!"},
    )
    assert success_res.status_code == 200


def test_export_user_data(client, auth_headers):
    res = client.get("/api/auth/export-data", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert "user" in data
    assert "monitors" in data
    assert "incidents" in data
