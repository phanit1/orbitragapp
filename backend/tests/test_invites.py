from fastapi.testclient import TestClient

from app.main import app, db


def setup_function():
    for collection in ["users", "profiles", "team_invites"]:
        try:
            db.db[collection].delete_many({})
        except Exception:
            pass


def test_invite_flow_creates_and_accepts_invite():
    client = TestClient(app)

    admin_resp = client.post(
        "/api/auth/register",
        json={"email": "admin@example.com", "password": "secret123", "name": "Admin User"},
    )
    assert admin_resp.status_code == 200, admin_resp.text
    admin_token = admin_resp.json()["data"]["access_token"]

    invite_resp = client.post(
        "/api/team/invite",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"email": "newmember@example.com", "role": "member"},
    )
    assert invite_resp.status_code == 200, invite_resp.text
    invite_payload = invite_resp.json()["data"]
    assert invite_payload["email"] == "newmember@example.com"
    assert invite_payload["status"] == "pending"
    assert invite_payload["invite_url"].startswith("http")

    invited_user = client.post(
        "/api/auth/register",
        json={
            "email": "newmember@example.com",
            "password": "securepass",
            "name": "Invited Member",
            "invite_token": invite_payload["invite_token"],
        },
    )
    assert invited_user.status_code == 200, invited_user.text
    member_token = invited_user.json()["data"]["access_token"]
    assert member_token

    me_resp = client.get(
        "/api/me",
        headers={"Authorization": f"Bearer {member_token}"},
    )
    assert me_resp.status_code == 200, me_resp.text
    me_payload = me_resp.json()["data"]
    assert me_payload["profile"]["role"] == "member"
