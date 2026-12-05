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
    xsrf = login_res.cookies.get("XSRF-TOKEN")

    # Call refresh endpoint with cookie and matching CSRF header
    refresh_res = client.post("/api/auth/refresh", headers={"X-CSRF-Token": xsrf} if xsrf else {})
    assert refresh_res.status_code == 200
    assert "access_token" in refresh_res.json()
    assert "refresh_token" in refresh_res.cookies


def test_refresh_token_rotation_prevents_reuse(client, registered_user):
    login_res = client.post(
        "/api/auth/login",
        json={"email": registered_user["email"], "password": registered_user["password"]},
    )
    old_refresh_cookie = login_res.cookies.get("refresh_token")
    xsrf = login_res.cookies.get("XSRF-TOKEN")
    csrf_headers = {"X-CSRF-Token": xsrf} if xsrf else {}

    # First refresh succeeds and rotates
    refresh_1 = client.post("/api/auth/refresh", headers=csrf_headers)
    assert refresh_1.status_code == 200

    # Re-using the old refresh cookie must trigger reuse detection and be rejected
    new_xsrf = refresh_1.cookies.get("XSRF-TOKEN") or xsrf
    client.cookies.set("refresh_token", old_refresh_cookie)
    reuse_attempt = client.post("/api/auth/refresh", headers={"X-CSRF-Token": new_xsrf} if new_xsrf else {})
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


def test_csrf_double_submit_protection(client, registered_user):
    login_res = client.post(
        "/api/auth/login",
        json={"email": registered_user["email"], "password": registered_user["password"]},
    )
    assert login_res.status_code == 200
    xsrf_token = login_res.cookies.get("XSRF-TOKEN")
    assert xsrf_token is not None

    # Refresh with wrong X-CSRF-Token header should be rejected with 403
    mismatch_res = client.post(
        "/api/auth/refresh",
        headers={"X-CSRF-Token": "invalid_csrf_token_value"},
    )
    assert mismatch_res.status_code == 403

    # Refresh with valid matching X-CSRF-Token header should succeed
    match_res = client.post(
        "/api/auth/refresh",
        headers={"X-CSRF-Token": xsrf_token},
    )
    assert match_res.status_code == 200


def test_logout_revokes_jwt_access_token(client, registered_user):
    login_res = client.post(
        "/api/auth/login",
        json={"email": registered_user["email"], "password": registered_user["password"]},
    )
    token = login_res.json()["access_token"]
    xsrf = login_res.cookies.get("XSRF-TOKEN")
    headers = {"Authorization": f"Bearer {token}"}
    if xsrf:
        headers["X-CSRF-Token"] = xsrf

    # Verify token works initially
    me_res = client.get("/api/auth/me", headers=headers)
    assert me_res.status_code == 200

    # Logout and revoke token
    logout_res = client.post("/api/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    # Subsequent access with same token must fail with 401
    revoked_check = client.get("/api/auth/me", headers=headers)
    assert revoked_check.status_code == 401


def test_google_oauth_registration_and_login(client):
    import time
    unique_email = f"google_{int(time.time())}@gmail.com"
    simulated_token = f"simulated_google_token:Google Tester:{unique_email}"
    res = client.post("/api/auth/google", json={"credential": simulated_token})
    assert res.status_code == 200
    data = res.json()
    assert "access_token" in data
    assert data["user"]["email"] == unique_email
    assert data["user"]["is_verified"] is True
    assert "refresh_token" in res.cookies
    assert "XSRF-TOKEN" in res.cookies


def test_google_oauth_rejects_simulated_token_in_production(client, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "environment", "production")
    res = client.post(
        "/api/auth/google",
        json={"credential": "simulated_google_token:Attacker:admin@example.com"},
    )
    assert res.status_code == 400
