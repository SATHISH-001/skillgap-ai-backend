def test_admin_routes_reject_students(client, auth):
    for path in ("/stats", "/users", "/questions"):
        assert client.get("/api/v1/admin" + path, headers=auth).status_code == 403


def test_student_notifications_start_empty_and_are_private(client, auth):
    assert client.post("/api/v1/notifications/read-all", headers=auth).status_code == 204
    assert client.post("/api/v1/notifications/nope/read", headers=auth).status_code == 404
    assert client.post("/api/v1/admin/notifications", headers=auth, json={"title": "a", "body": "b"}).status_code == 403
