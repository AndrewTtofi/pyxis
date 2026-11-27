"""Bank login hand-back to the iOS app: `POST /bank/connect {"return_to"}` + `GET /bank/return`.

The web callback page only redirects to an app when the API vouches for the state, so the page can
never become an open redirect (docs/ios.md, "Bank login returns to the app").
"""

from urllib.parse import parse_qs, urlparse

import pytest

from app.config import get_settings

APP = "pyxis://bank/callback"


@pytest.fixture
def allow_list(monkeypatch):
    def set_urls(value: str) -> None:
        monkeypatch.setattr(get_settings(), "boc_app_return_urls", value)

    return set_urls


def _query(url: str) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}


def _start(client, return_to: str | None = APP) -> dict[str, str]:
    res = client.post("/bank/connect", json={"return_to": return_to} if return_to else {})
    assert res.status_code == 200, res.text
    return _query(res.json()["authorize_url"])


def test_default_allow_list_is_the_ios_app(client):
    assert get_settings().boc_app_return_urls == APP
    q = _start(client)
    res = client.get("/bank/return", params={"state": q["state"]})
    assert res.status_code == 200
    assert res.json() == {"return_to": APP}


def test_app_completes_the_consent_with_the_handed_back_code(client):
    q = _start(client)
    res = client.post(
        "/bank/callback",
        json={"code": q["code"], "subscription_id": q["subscription_id"], "state": q["state"]},
    )
    assert res.status_code == 200 and res.json()["connected"] is True
    # Once the consent is used, the state no longer resolves.
    assert client.get("/bank/return", params={"state": q["state"]}).status_code == 404


@pytest.mark.parametrize(
    "evil",
    [
        "https://evil.example/steal",
        "pyxis://bank/callback.evil.example",
        "pyxis://bank/callback?next=https://evil.example",
        "PYXIS://bank/callback",
        " pyxis://bank/callback",
        "javascript:alert(1)",
        "//evil.example",
        "",
    ],
)
def test_return_to_must_match_the_allow_list_exactly(client, evil):
    res = client.post("/bank/connect", json={"return_to": evil})
    assert res.status_code in (400, 422)
    assert client.get("/bank/status").json()["connected"] is False


def test_web_flow_is_unchanged(client):
    for body in (None, {}):
        res = (
            client.post("/bank/connect", json=body)
            if body is not None
            else client.post("/bank/connect")
        )
        assert res.status_code == 200
        state = _query(res.json()["authorize_url"])["state"]
        assert "." not in state  # no app marker: the web page completes the consent itself
        assert client.get("/bank/return", params={"state": state}).status_code == 404


def test_forged_state_never_resolves(client):
    q = _start(client)
    token = q["state"].split(".")[0]
    for state in (
        "made-up-token.0",  # well-formed but no such consent
        f"{token}.1",  # points at an app that isn't on the list
        f"{token}.-1",
        f"{token}.x",
        f"{token}",
        f"{token}.0.0",
    ):
        assert client.get("/bank/return", params={"state": state}).status_code == 404, state


def test_a_web_consent_cannot_be_turned_into_an_app_return(client):
    q = _start(client, return_to=None)
    assert client.get("/bank/return", params={"state": q["state"] + ".0"}).status_code == 404


def test_removing_an_app_from_the_list_stops_the_hand_back(client, allow_list):
    q = _start(client)
    allow_list("")
    assert client.get("/bank/return", params={"state": q["state"]}).status_code == 404
    assert client.post("/bank/connect", json={"return_to": APP}).status_code == 400


def test_several_apps_each_get_their_own_address(client, allow_list):
    other = "org.pyxis.other://bank/callback"
    allow_list(f"{APP}, {other}")
    q = _start(client, return_to=other)
    assert client.get("/bank/return", params={"state": q["state"]}).json() == {"return_to": other}


def test_expired_consent_does_not_resolve(client, monkeypatch):
    from app.routers import bank

    q = _start(client)
    monkeypatch.setattr(bank, "PENDING_TTL", bank.timedelta(seconds=-1))
    assert client.get("/bank/return", params={"state": q["state"]}).status_code == 404
