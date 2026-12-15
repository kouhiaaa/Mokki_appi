"""Regression coverage for the reflected-XSS fix on GET /join/{token} and
GET /reset/{token}. Both handlers used to build HTML via an f-string that
interpolated the path parameter `token` unescaped into an `action="..."`
attribute, so a token containing `"><` could break out of the attribute and
inject a script. They're now rendered through Jinja2 templates (autoescaped
by default), so the raw payload must never appear unescaped in the body."""

from app.services.group_service import create_group, create_invite_token

PAYLOAD = '"><img src=x onerror=alert(1)>'


def test_join_form_escapes_token_in_html(client):
    resp = client.get(f"/join/{PAYLOAD}")
    assert resp.status_code == 200
    assert PAYLOAD not in resp.text
    assert "<img src=x onerror=alert(1)>" not in resp.text
    # The escaped form should still be present somewhere in the output.
    assert "&lt;img" in resp.text or "&#34;" in resp.text or "&quot;" in resp.text


def test_reset_form_escapes_token_in_html(client):
    resp = client.get(f"/reset/{PAYLOAD}")
    assert resp.status_code == 200
    assert PAYLOAD not in resp.text
    assert "<img src=x onerror=alert(1)>" not in resp.text
    assert "&lt;img" in resp.text or "&#34;" in resp.text or "&quot;" in resp.text


# Regression coverage for a second reflected-XSS spot found in the scoped
# re-review of the above fix: UsernameTakenError's message used to
# interpolate the attacker-controlled username (f"Username '{username}' is
# already taken"), and both POST /groups and POST /join/{token} render that
# message via HTMLResponse(str(exc), ...) — text/html, unescaped. Since
# POST /groups is intentionally public, an attacker could create a group
# with a malicious admin username, then get a victim's browser to
# auto-submit POST /groups (or POST /join/{token}) with that same
# now-taken username, executing the payload same-origin in the 400
# response. The fix drops the username from the message entirely rather
# than escaping it, since it doesn't need to be echoed back.


def test_create_group_does_not_reflect_payload_username_in_duplicate_error(client):
    # First registration of the payload username succeeds and claims it.
    resp = client.post(
        "/groups",
        data={"name": "Mökki A", "admin_username": PAYLOAD, "admin_password": "pw123456"},
    )
    assert resp.status_code in (200, 303)

    # Second attempt with the same (now-taken) username must 400 without
    # reflecting it unescaped.
    resp = client.post(
        "/groups",
        data={"name": "Mökki B", "admin_username": PAYLOAD, "admin_password": "pw999999"},
    )
    assert resp.status_code == 400
    assert PAYLOAD not in resp.text
    assert "<img src=x onerror=alert(1)>" not in resp.text


def test_join_does_not_reflect_payload_username_in_duplicate_error(db, client):
    # Claim the payload username in one group (group A), then mint an
    # invite token for a different group (group B) and try to join it
    # using that already-taken payload username.
    create_group(db, "Mökki A", PAYLOAD, "pw123456")
    group_b, admin_b = create_group(db, "Mökki B", "ville", "pw999999")
    token = create_invite_token(db, group_b, admin_b)

    resp = client.post(f"/join/{token}", data={"username": PAYLOAD, "password": "pw111113"})
    assert resp.status_code == 400
    assert PAYLOAD not in resp.text
    assert "<img src=x onerror=alert(1)>" not in resp.text
