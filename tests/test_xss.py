"""Regression coverage for the reflected-XSS fix on GET /join/{token} and
GET /reset/{token}. Both handlers used to build HTML via an f-string that
interpolated the path parameter `token` unescaped into an `action="..."`
attribute, so a token containing `"><` could break out of the attribute and
inject a script. They're now rendered through Jinja2 templates (autoescaped
by default), so the raw payload must never appear unescaped in the body."""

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
