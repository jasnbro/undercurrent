"""Managing people: what the People page and the `flask identity` commands
both do. The page's actions run through `check` (before the admin confirms
with a passkey) and `perform` (after).

Nothing here reads any app's data, and nothing here can make someone an
admin: that is only possible on ATLAS (`flask identity make-admin`)."""
from __future__ import annotations

from .store import User, normalize_email

INVITE_DAYS = 7
RECOVERY_DAYS = 1
# Apps the People page can give access to. Add an app when it adopts sign-in.
GRANTABLE_APPS = ("gym_log", "mindless_meals")


def mask_email(email: str) -> str:
    """"sam@example.com" -> "s•••@example.com". For pages a link opens: enough
    for the right person to recognize, not a full address for anyone else."""
    local, _, domain = email.partition("@")
    return f"{local[0] if len(local) > 1 else ''}•••@{domain}"


def passkey_label(display_name: str | None, email: str) -> str:
    """The name a device or password manager shows for the passkey. Never the
    email, and not its first half, which is the display name of anyone who
    skipped the name box."""
    name = (display_name or "").strip()
    if not name or "@" in name or name.lower() == email.split("@")[0]:
        return "Undercurrent account"
    return name


def send_invite(identity, email: str, apps: list[str], base_url: str) -> tuple[str, bool]:
    """Returns (link, whether it was emailed)."""
    from . import app_label

    email = normalize_email(email)
    url = f"{base_url}/auth/invite/{identity.store.create_link('invite', email, apps, days=INVITE_DAYS)}"
    sent = identity.sender.send(
        email,
        "You're invited to Undercurrent",
        f"Set up your passkey to start using {', '.join(app_label(a) for a in apps)}:\n\n{url}\n\n"
        f"This link works once and expires in {INVITE_DAYS} days.",
    )
    return url, sent


def send_recovery(identity, user: User, base_url: str) -> tuple[str, bool]:
    """Returns (link, whether it was emailed). Closes any open request."""
    url = f"{base_url}/auth/recover/{identity.store.create_link('recovery', user.email, days=RECOVERY_DAYS)}"
    sent = identity.sender.send(
        user.email,
        "Recover your Undercurrent account",
        f"Use this link to add a new passkey:\n\n{url}\n\nIt works once and expires in 24 hours.",
    )
    identity.store.clear_recovery_request(user.id)
    return url, sent


def check(identity, admin: User, body: dict) -> dict:
    """Validate a requested action and return only the fields it needs, to be
    stored with the passkey challenge. Raises ValueError with a message."""
    name = body.get("action")
    if name == "invite":
        email = normalize_email(str(body.get("email") or ""))
        apps = body.get("apps")
        if not isinstance(apps, list) or not apps or any(a not in GRANTABLE_APPS for a in apps):
            raise ValueError("Pick at least one app.")
        if identity.store.get_user_by_email(email):
            raise ValueError("That person already has an account. Use their entry below instead.")
        return {"action": name, "email": email, "apps": sorted(set(apps))}

    if name not in ("grant", "revoke", "recover", "dismiss", "sign_out", "disable", "enable"):
        raise ValueError("Unknown action.")
    user = identity.store.get_user(str(body.get("user_id") or ""))
    if user is None:
        raise ValueError("That account doesn't exist.")
    action = {"action": name, "user_id": user.id}
    if name in ("grant", "revoke"):
        app = body.get("app")
        if app not in (GRANTABLE_APPS if name == "grant" else user.apps):
            raise ValueError("That app isn't available.")
        action["app"] = app
    if name == "disable" and user.id == admin.id:
        raise ValueError("You can't disable your own account.")
    if name == "recover" and user.disabled:
        raise ValueError("Enable this account first.")
    return action


def perform(identity, admin: User, action: dict, base_url: str) -> dict:
    """Do a confirmed action. Re-checks it, since things may have changed."""
    from . import app_label

    action = check(identity, admin, action)
    store, name = identity.store, action["action"]
    if name == "invite":
        url, sent = send_invite(identity, action["email"], action["apps"], base_url)
        return _link_result("Invite", action["email"], url, sent, f"{INVITE_DAYS} days")
    user = store.get_user(action["user_id"])
    who = user.display_name
    if name == "recover":
        url, sent = send_recovery(identity, user, base_url)
        return _link_result("Recovery link", user.email, url, sent, "24 hours")
    if name == "grant":
        store.grant(user.id, action["app"])
        return {"message": f"{who} can now use {app_label(action['app'])}."}
    if name == "revoke":
        store.revoke(user.id, action["app"])
        return {"message": f"{who} can no longer use {app_label(action['app'])}. Their data is kept."}
    if name == "dismiss":
        store.clear_recovery_request(user.id)
        return {"message": f"Dismissed {who}'s request."}
    if name == "sign_out":
        store.end_all_sessions(user.id)
        return {"message": f"{who} is signed out everywhere."}
    store.set_disabled(user.id, name == "disable")
    return {"message": f"{who} is disabled and signed out." if name == "disable" else f"{who} is enabled."}


def _link_result(what: str, email: str, url: str, sent: bool, lasts: str) -> dict:
    how = "It was emailed to them." if sent else "Send it to them yourself."
    return {"message": f"{what} for {email}. {how} It works once and expires in {lasts}.", "url": url}
