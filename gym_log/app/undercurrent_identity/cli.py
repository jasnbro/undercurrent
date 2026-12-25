"""`flask identity ...`: the owner's tools, run on ATLAS inside any app's
container, e.g.

    cd ~/services/gym_log
    docker compose exec gym_log flask --app app identity invite friend@example.com --apps gym_log

Every app shares the one identity database, so it doesn't matter which
app's container you use, except that printed links point at that app's
IDENTITY_PUBLIC_URL.
"""
import click
from flask import current_app
from flask.cli import with_appcontext

from . import migrate as migrations
from .people import INVITE_DAYS, send_invite, send_recovery
from .store import LastAdminError, normalize_email


def _identity():
    return current_app.extensions["undercurrent_identity"]


def _base_url() -> str:
    return _identity().public_url or "http://localhost:5000"


def _user_or_exit(email):
    user = _identity().store.get_user_by_email(email)
    if user is None:
        raise click.ClickException(f"No account for {normalize_email(email)}.")
    return user


@click.group("identity")
def identity_cli():
    """Undercurrent accounts: invites, recovery, access."""


@identity_cli.command("migrate")
@with_appcontext
def migrate_cmd():
    """Bring the identity database's schema up to date."""
    before, after = migrations.upgrade(_identity().store)
    click.echo(f"identity database: {before or 'empty'} -> {after}")


@identity_cli.command("current")
@with_appcontext
def current_cmd():
    """Print the identity database's migration revision (empty if none)."""
    click.echo(migrations.current(_identity().store) or "")


@identity_cli.command("invite")
@click.argument("email")
@click.option("--apps", required=True, help="Comma-separated apps to grant, e.g. gym_log,mindless_meals")
@with_appcontext
def invite_cmd(email, apps):
    """Create a single-use invite link (expires in 7 days)."""
    identity = _identity()
    email = normalize_email(email)
    app_list = [a.strip() for a in apps.split(",") if a.strip()]
    existing = identity.store.get_user_by_email(email)
    note = " (existing account: adds access and a passkey)" if existing else ""
    url, sent = send_invite(identity, email, app_list, _base_url())
    click.echo(f"Invite for {email} -> {', '.join(app_list)}{note}")
    click.echo("Sent by email." if sent else "Not emailed (no email service yet). Send this link yourself:")
    click.echo(f"  {url}")
    click.echo(f"It works once and expires in {INVITE_DAYS} days.")


@identity_cli.command("recover")
@click.argument("email")
@with_appcontext
def recover_cmd(email):
    """Create a single-use link to add a new passkey (expires in 24 hours)."""
    identity = _identity()
    user = _user_or_exit(email)
    url, sent = send_recovery(identity, user, _base_url())
    click.echo(f"Recovery link for {user.email}")
    click.echo("Sent by email." if sent else "Not emailed (no email service yet). Send this link yourself:")
    click.echo(f"  {url}")
    click.echo("It works once and expires in 24 hours. Existing passkeys keep working.")


@identity_cli.command("users")
@with_appcontext
def users_cmd():
    """List accounts and the apps each can use."""
    store = _identity().store
    for u in store.list_users():
        state = (" (admin)" if u.is_admin else "") + (" (disabled)" if u.disabled else "")
        n = len(store.passkeys_for(u.id))
        click.echo(f"{u.email}  {u.display_name!r}  apps={','.join(sorted(u.apps)) or '-'}  passkeys={n}  id={u.id}{state}")


@identity_cli.command("grant")
@click.argument("email")
@click.argument("app")
@with_appcontext
def grant_cmd(email, app):
    """Give an existing account access to an app."""
    user = _user_or_exit(email)
    _identity().store.grant(user.id, app)
    click.echo(f"{user.email} can now use {app}.")


@identity_cli.command("revoke")
@click.argument("email")
@click.argument("app")
@with_appcontext
def revoke_cmd(email, app):
    """Remove an account's access to an app (its data is kept)."""
    user = _user_or_exit(email)
    _identity().store.revoke(user.id, app)
    click.echo(f"{user.email} can no longer use {app}.")


@identity_cli.command("disable")
@click.argument("email")
@with_appcontext
def disable_cmd(email):
    """Block an account everywhere and sign it out."""
    user = _user_or_exit(email)
    try:
        _identity().store.set_disabled(user.id, True)
    except LastAdminError as exc:
        raise click.ClickException(str(exc)) from None
    click.echo(f"{user.email} is disabled and signed out everywhere.")


@identity_cli.command("enable")
@click.argument("email")
@with_appcontext
def enable_cmd(email):
    """Re-enable a disabled account."""
    user = _user_or_exit(email)
    _identity().store.set_disabled(user.id, False)
    click.echo(f"{user.email} is enabled.")


@identity_cli.command("sign-out")
@click.argument("email")
@with_appcontext
def sign_out_cmd(email):
    """End every session for an account (e.g. a lost phone)."""
    user = _user_or_exit(email)
    n = _identity().store.end_all_sessions(user.id)
    click.echo(f"Ended {n} session(s) for {user.email}.")


@identity_cli.command("requests")
@with_appcontext
def requests_cmd():
    """List people waiting for a recovery link."""
    waiting = _identity().store.open_recovery_requests()
    for user, at in waiting:
        click.echo(f"{user.email}  asked {at:%Y-%m-%d %H:%M} UTC")
    if not waiting:
        click.echo("No recovery requests.")


@identity_cli.command("make-admin")
@click.argument("email")
@with_appcontext
def make_admin_cmd(email):
    """Let an account manage people at /auth/people. Only possible here."""
    user = _user_or_exit(email)
    if user.disabled:
        raise click.ClickException(f"{user.email} is disabled. Enable it first.")
    _identity().store.set_admin(user.id, True)
    click.echo(f"{user.email} is now an admin. People page: {_base_url()}/auth/people")


@identity_cli.command("remove-admin")
@click.argument("email")
@with_appcontext
def remove_admin_cmd(email):
    """Stop an account being an admin. It keeps its apps and data."""
    user = _user_or_exit(email)
    try:
        _identity().store.set_admin(user.id, False)
    except LastAdminError as exc:
        raise click.ClickException(str(exc)) from None
    click.echo(f"{user.email} is no longer an admin.")
