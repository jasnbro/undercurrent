"""Admins, the People page, and recovery requests."""
from datetime import timedelta

import pytest
from sqlalchemy import select, update

from undercurrent_identity import store as st
from undercurrent_identity.testing import SoftPasskey, create_user

from .conftest import ORIGIN, post, register, sign_in


@pytest.fixture
def admin(client, identity):
    """(passkey, user id) for a signed-in admin on `client`."""
    passkey, _ = register(client, identity.store.create_link("invite", "owner@example.com", ["gym_log"]))
    uid = identity.store.get_user_by_email("owner@example.com").id
    identity.store.set_admin(uid, True)
    return passkey, uid


def act(client, passkey, **action):
    begin = post(client, "/auth/api/people/begin", action)
    if begin.status_code != 200:
        return begin
    return post(client, "/auth/api/people/finish", {
        "challenge_id": begin.json["challenge_id"], "credential": passkey.get(begin.json["options"])})


def ask(client, email):
    return client.post("/auth/recover", data={"email": email}, headers={"Origin": ORIGIN})


def cli(app, *args):
    return app.test_cli_runner().invoke(args=["identity", *args])


# --- who can get in -------------------------------------------------------------

def test_only_admins_reach_the_people_page_and_actions(client, identity, app):
    assert client.get("/auth/people").status_code == 302
    assert post(client, "/auth/api/people/begin", {"action": "invite"}).status_code == 404
    register(client, identity.store.create_link("invite", "friend@example.com", ["gym_log"]))
    assert client.get("/auth/people").status_code == 404
    assert post(client, "/auth/api/people/begin", {"action": "invite"}).status_code == 404
    assert post(client, "/auth/api/people/finish", {}).status_code == 404
    assert "/auth/people" not in client.get("/auth/account").get_data(as_text=True)


def test_admin_is_set_and_removed_only_by_command(client, identity, app, admin):
    passkey, _ = admin
    friend = create_user(identity, "friend@example.com")
    for name in ("make_admin", "make-admin", "set_admin"):
        assert act(client, passkey, action=name, user_id=friend).status_code == 400
    assert not identity.store.get_user(friend).is_admin
    r = cli(app, "make-admin", "friend@example.com")
    assert r.exit_code == 0 and "/auth/people" in r.output
    assert identity.store.get_user(friend).is_admin
    assert "(admin)" in cli(app, "users").output
    assert cli(app, "remove-admin", "friend@example.com").exit_code == 0
    assert not identity.store.get_user(friend).is_admin


def test_admin_flag_does_not_grant_apps(client, identity, app):
    uid = create_user(identity, "owner@example.com")
    identity.store.set_admin(uid, True)
    client.set_cookie("uc_session", identity.store.create_session(uid))
    assert client.get("/auth/people").status_code == 200
    assert client.get("/api/private").status_code == 403


def test_demoted_admin_loses_access_at_once_even_mid_action(client, identity, admin):
    passkey, uid = admin
    create_user(identity, "friend@example.com")
    begin = post(client, "/auth/api/people/begin", {"action": "invite", "email": "x@example.com", "apps": ["gym_log"]})
    identity.store.set_admin(identity.store.get_user_by_email("friend@example.com").id, True)
    identity.store.set_admin(uid, False)
    r = post(client, "/auth/api/people/finish", {
        "challenge_id": begin.json["challenge_id"], "credential": passkey.get(begin.json["options"])})
    assert r.status_code == 404
    assert client.get("/auth/people").status_code == 404


# --- there's always an admin ------------------------------------------------------

def test_last_active_admin_cannot_be_removed_or_disabled(client, identity, app, admin):
    _, uid = admin
    for cmd in ("remove-admin", "disable"):
        r = cli(app, cmd, "owner@example.com")
        assert r.exit_code != 0 and "only active admin" in r.output
    other = create_user(identity, "second@example.com")
    identity.store.set_admin(other, True)
    identity.store.set_disabled(other, True)
    with pytest.raises(st.LastAdminError):  # a disabled admin doesn't count
        identity.store.set_admin(uid, False)
    identity.store.set_disabled(other, False)
    identity.store.set_disabled(uid, True)
    assert identity.store.get_user(uid).disabled


def test_admin_cannot_disable_themselves(client, identity, admin):
    passkey, uid = admin
    r = act(client, passkey, action="disable", user_id=uid)
    assert r.status_code == 400 and not identity.store.get_user(uid).disabled


# --- the passkey check ---------------------------------------------------------------

def test_a_session_without_the_passkey_changes_nothing(client, identity, admin):
    friend = create_user(identity, "friend@example.com", ["gym_log"])
    begin = post(client, "/auth/api/people/begin", {"action": "disable", "user_id": friend})
    assert begin.json["options"]["userVerification"] == "required"
    cid = begin.json["challenge_id"]
    assert post(client, "/auth/api/people/finish", {"challenge_id": cid}).status_code == 400
    assert act(client, SoftPasskey(), action="disable", user_id=friend).status_code == 401
    assert not identity.store.get_user(friend).disabled


def test_someone_elses_passkey_is_refused(client, identity, app, admin):
    other = app.test_client()
    theirs, _ = register(other, identity.store.create_link("invite", "friend@example.com", ["gym_log"]))
    friend = identity.store.get_user_by_email("friend@example.com").id
    assert act(client, theirs, action="disable", user_id=friend).status_code == 401
    assert not identity.store.get_user(friend).disabled


def test_confirmation_covers_one_action_once(client, identity, admin):
    passkey, _ = admin
    a = create_user(identity, "a@example.com")
    b = create_user(identity, "b@example.com")
    begin = post(client, "/auth/api/people/begin", {"action": "disable", "user_id": a})
    body = {"challenge_id": begin.json["challenge_id"], "credential": passkey.get(begin.json["options"]),
            "action": "disable", "user_id": b}  # extra fields are ignored
    assert post(client, "/auth/api/people/finish", body).status_code == 200
    assert identity.store.get_user(a).disabled and not identity.store.get_user(b).disabled
    assert post(client, "/auth/api/people/finish", body).status_code == 400


def test_a_sign_in_challenge_cannot_confirm_an_action(client, identity, admin):
    passkey, _ = admin
    begin = post(client, "/auth/api/sign-in/begin")
    r = post(client, "/auth/api/people/finish", {
        "challenge_id": begin.json["challenge_id"], "credential": passkey.get(begin.json["options"])})
    assert r.status_code == 400


def test_old_admin_session_cannot_add_a_passkey(client, identity, app, admin):
    """Otherwise a stolen session could add its own passkey, then confirm with it."""
    passkey, _ = admin
    _, r = register(client)
    assert r.status_code == 200  # just signed in
    with identity.store.engine.begin() as c:
        c.execute(update(st.sessions).values(created_at=st.now() - timedelta(minutes=11)))
    r = post(client, "/auth/api/register/begin", {})
    assert r.status_code == 403 and "10 minutes" in r.json["error"]
    sign_in(client, passkey)
    assert post(client, "/auth/api/register/begin", {}).status_code == 200


def test_actions_need_an_allowed_origin(client, admin):
    for path in ("/auth/api/people/begin", "/auth/api/people/finish"):
        assert post(client, path, {}, origin="https://evil.example").status_code == 403


# --- what admins can do ---------------------------------------------------------------

def test_invite_from_the_page_works_end_to_end(client, identity, app, admin):
    passkey, _ = admin
    r = act(client, passkey, action="invite", email="New@Example.com", apps=["gym_log"])
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    token = r.json["url"].rsplit("/auth/invite/", 1)[1]
    _, done = register(app.test_client(), token, display_name="New")
    assert done.status_code == 200
    user = identity.store.get_user_by_email("new@example.com")
    assert user.apps == {"gym_log"} and not user.is_admin


@pytest.mark.parametrize("body", [
    {"email": "not-an-email", "apps": ["gym_log"]},
    {"email": "x@example.com", "apps": []},
    {"email": "x@example.com", "apps": ["made_up"]},
    {"email": "x@example.com", "apps": [{}]},
    {"email": "x@example.com"},
    {"email": "owner@example.com", "apps": ["gym_log"]},  # already has an account
])
def test_bad_invites_are_refused(client, admin, body):
    assert act(client, admin[0], action="invite", **body).status_code == 400


def test_access_sign_out_disable_enable(client, identity, admin):
    passkey, _ = admin
    uid = create_user(identity, "friend@example.com", ["gym_log"])
    session = identity.store.create_session(uid)
    do = lambda name, **kw: act(client, passkey, action=name, user_id=uid, **kw)  # noqa: E731
    assert do("grant", app="mindless_meals").status_code == 200
    assert do("revoke", app="gym_log").status_code == 200
    assert identity.store.get_user(uid).apps == {"mindless_meals"}
    assert do("grant", app="made_up").status_code == 400
    assert do("sign_out").status_code == 200
    assert identity.store.user_for_session(session) is None
    assert do("disable").status_code == 200 and identity.store.get_user(uid).disabled
    assert do("recover").status_code == 400  # enable first
    assert do("enable").status_code == 200 and not identity.store.get_user(uid).disabled
    assert act(client, passkey, action="sign_out", user_id="nobody").status_code == 400


def test_page_lists_people_and_escapes_names(client, identity, admin):
    create_user(identity, "friend@example.com", ["gym_log"], display_name="<script>x</script>")
    r = client.get("/auth/people")
    html = r.get_data(as_text=True)
    assert r.headers["Cache-Control"] == "no-store"
    assert "friend@example.com" in html and "<script>x" not in html and "Gym Log" in html


# --- asking for a recovery link ----------------------------------------------------------

def test_request_shows_up_and_a_link_resolves_it(client, identity, app, admin):
    passkey, _ = admin
    uid = create_user(identity, "friend@example.com", ["gym_log"])
    anon = app.test_client()
    assert "/auth/recover" in anon.get("/auth/sign-in").get_data(as_text=True)
    assert anon.get("/auth/recover").status_code == 200
    assert ask(anon, " Friend@example.com ").status_code == 200
    ask(anon, "friend@example.com")  # asking twice is still one request
    assert [u.id for u, _ in identity.store.open_recovery_requests()] == [uid]
    assert "1 waiting" in client.get("/auth/account").get_data(as_text=True)
    assert "Waiting for a recovery link" in client.get("/auth/people").get_data(as_text=True)
    assert "friend@example.com" in cli(app, "requests").output
    r = act(client, passkey, action="recover", user_id=uid)
    _, done = register(anon, r.json["url"].rsplit("/auth/recover/", 1)[1])
    assert done.status_code == 200 and anon.get("/").json["user"] == "friend@example.com"
    assert identity.store.open_recovery_requests() == []
    assert "No recovery requests" in cli(app, "requests").output


def test_answer_does_not_reveal_who_has_an_account(client, identity):
    create_user(identity, "real@example.com")
    gone = create_user(identity, "gone@example.com")
    identity.store.set_disabled(gone, True)
    answers = {ask(client, e).data for e in ("real@example.com", "gone@example.com", "nobody@example.com")}
    assert len(answers) == 1
    assert len(identity.store.open_recovery_requests()) == 1
    with identity.store.engine.connect() as c:  # a request never creates a link by itself
        assert c.execute(select(st.links)).first() is None


def test_bad_request_email_and_foreign_origin(client):
    assert ask(client, "nope").status_code == 400
    assert client.post("/auth/recover", data={"email": "a@b.c"}, headers={"Origin": "https://evil.example"}).status_code == 403


def test_dismiss_and_command_line_recovery_clear_the_request(client, identity, app, admin):
    uid = create_user(identity, "friend@example.com")
    ask(client, "friend@example.com")
    assert act(client, admin[0], action="dismiss", user_id=uid).status_code == 200
    assert identity.store.open_recovery_requests() == []
    ask(client, "friend@example.com")
    assert cli(app, "recover", "friend@example.com").exit_code == 0
    assert identity.store.open_recovery_requests() == []


# --- emails stay private ------------------------------------------------------------------

def test_link_pages_mask_the_email(client, identity):
    create_user(identity, "sam.lee@example.com", display_name="Sam")
    for kind, path in (("invite", "invite"), ("recovery", "recover")):
        for email in ("sam.lee@example.com", "new.person@example.com"):
            token = identity.store.create_link(kind, email, ["gym_log"] if kind == "invite" else [])
            html = client.get(f"/auth/{path}/{token}").get_data(as_text=True)
            assert email not in html and email.split("@")[0] not in html
            assert f"{email[0]}•••@example.com" in html


@pytest.mark.parametrize("typed, label", [
    ("Sam", "Sam"), (None, "Undercurrent account"), ("  ", "Undercurrent account"),
    ("Sam.Lee", "Undercurrent account"), ("sam.lee@example.com", "Undercurrent account"),
])
def test_passkeys_are_saved_without_the_email(client, identity, typed, label):
    token = identity.store.create_link("invite", "sam.lee@example.com", ["gym_log"])
    begin = post(client, "/auth/api/register/begin", {"token": token, "display_name": typed})
    assert "sam.lee" not in begin.get_data(as_text=True).lower()
    assert begin.json["options"]["user"]["name"] == begin.json["options"]["user"]["displayName"] == label


def test_existing_accounts_also_get_passkeys_without_the_email(client, identity):
    register(client, identity.store.create_link("invite", "sam.lee@example.com", ["gym_log"]))  # skipped the name box
    token = identity.store.create_link("recovery", "sam.lee@example.com")
    for body in ({}, {"token": token}):  # adding one while signed in, and recovering
        assert "sam.lee" not in post(client, "/auth/api/register/begin", body).get_data(as_text=True)


def test_a_one_letter_email_is_fully_masked():
    from undercurrent_identity.people import mask_email

    assert mask_email("a@example.com") == "•••@example.com"
