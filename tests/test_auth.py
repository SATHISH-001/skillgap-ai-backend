from tests.conftest import register


def test_register_login_refresh_rotation_and_logout(client):
    _, d = register(client)
    assert d["user"]["email"] == "a@example.com" and "password" not in str(d)
    assert client.post("/api/v1/auth/register/otp", json={"email": "A@example.com"}).status_code == 409
    assert client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "wrong"}).status_code == 401

    login = client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "Passw0rdX"}).json()
    r1 = client.post("/api/v1/auth/refresh", json={"refresh_token": login["refresh_token"]})
    assert r1.status_code == 200
    # replaying the rotated token revokes the whole family
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": login["refresh_token"]}).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": r1.json()["refresh_token"]}).status_code == 401


def test_logout_revokes_and_protected_routes_need_token(client):
    h, d = register(client)
    assert client.get("/api/v1/users/me").status_code == 401
    assert client.get("/api/v1/users/me", headers=h).json()["profile"]["hours_per_week"] == 8
    client.post("/api/v1/auth/logout", json={"refresh_token": d["refresh_token"]})
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": d["refresh_token"]}).status_code == 401


def test_validation_error_shape(client):
    r = client.post("/api/v1/auth/register", json={"name": "A", "email": "bad", "password": "short"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR" and r.json()["error"]["request_id"]


def test_password_reset(client, monkeypatch):
    from app.services import auth_service
    sent = {}
    monkeypatch.setattr(auth_service, "send_reset_email", lambda e, t: sent.update(token=t))
    register(client)
    assert client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"}).status_code == 202
    assert client.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"}).status_code == 202
    assert client.post("/api/v1/auth/reset-password", json={"token": "bogus", "new_password": "NewPass123"}).status_code == 400
    verify = "/api/v1/auth/verify-reset-code"
    wrong = "000000" if sent["token"] != "000000" else "111111"
    assert client.post(verify, json={"email": "a@example.com", "code": wrong}).status_code == 400
    done = client.post(verify, json={"email": "a@example.com", "code": sent["token"]})
    assert done.status_code == 200
    assert client.post(verify, json={"email": "a@example.com", "code": sent["token"]}).status_code == 400
    sent["token"] = done.json()["token"]
    assert client.post("/api/v1/auth/reset-password", json={"token": sent["token"], "new_password": "NewPass123"}).status_code == 200
    assert client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "NewPass123"}).status_code == 200
    assert client.post("/api/v1/auth/reset-password", json={"token": sent["token"], "new_password": "Another123"}).status_code == 400
