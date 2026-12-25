# Undercurrent identity

One account and one passkey for every Undercurrent app (#50). Sign up is
**invite-only**, and each app needs its own **grant**. There's no email
service yet: invites and recovery are single-use links you create, on the
People page or on ATLAS, and send yourself. Email (Resend) is #80.

| | |
|---|---|
| Sign in | Passkeys only (Face ID, Touch ID, PIN, security key). One passkey works on every `*.undercurrentlabs.dev` app |
| Session | Cookie `uc_session` on `.undercurrentlabs.dev`: Secure, HttpOnly, SameSite=Lax, 90 days. Only its SHA-256 hash is stored |
| Data | Its own database, `undercurrent_identity`, separate from every app's. Apps refer to people only by `users.id` |
| Pages | `/auth/sign-in`, `/auth/invite/<token>`, `/auth/recover` (ask for a link), `/auth/recover/<token>`, `/auth/account`, `/auth/people` (admins) on every app that uses it |

## How apps use it

The package lives here and is **copied** into each app (each app's Docker
build only sees its own folder):

```
shared/undercurrent-identity/sync.sh gym_log            # after editing anything here
shared/undercurrent-identity/sync.sh --check gym_log    # CI does this
```

In the app:

```python
from .undercurrent_identity import Identity
identity = Identity(app, app_name="gym_log")

identity.current_user()     # User(id, email, display_name, apps) or None
identity.has_access()       # signed in, not disabled, and granted this app
@identity.require_access    # for JSON endpoints: 401 signed out, 403 no grant
```

Tests use `undercurrent_identity.testing.sign_in(client, identity, email)`,
plus `SoftPasskey`, a software passkey that makes real signatures.

## One-time setup on ATLAS

1. **Database.** From a checkout on ATLAS:
   `postgres/scripts/create_app_database.sh undercurrent_identity`.
   It prints a `DATABASE_URL` once; you'll use it as `IDENTITY_DATABASE_URL`.
   It connects as the Postgres container's own superuser. If it says
   `role "postgres" does not exist`, you have an older copy of the script;
   prefix the command with `POSTGRES_ADMIN_USER=<POSTGRES_USER from
   ~/services/postgres/.env>`.
2. **Each app's settings** get these lines: its Doppler `prd` config, or
   `~/services/<app>/.env` if it still uses one (`deploy/README.md` →
   *Settings*). The first three are the same for every app, so they can
   live once in a Doppler project `undercurrent-identity` and be referenced
   from each app.
   ```
   IDENTITY_DATABASE_URL=postgresql+psycopg2://undercurrent_identity_app:<password>@postgres:5432/undercurrent_identity
   IDENTITY_RP_ID=undercurrentlabs.dev
   IDENTITY_COOKIE_DOMAIN=.undercurrentlabs.dev
   IDENTITY_PUBLIC_URL=https://gym.undercurrentlabs.dev      # that app's own address
   ```
   Deploys refuse to run for an app that uses sign-in without these.
3. **Backups.** Add `undercurrent_identity` to the nightly job
   (`postgres/README.md` → *Backups*).
4. **Deploy** (merge, or Actions → Run workflow). The deploy backs up the
   identity database and runs `flask identity migrate` before switching.
5. **Your own account:**
   ```
   cd ~/services/gym_log
   docker compose exec gym_log flask --app app identity invite you@example.com --apps gym_log,mindless_meals
   ```
   Open the printed link on your iPad and create a passkey. To add your
   phone, open `/auth/account` there after signing in, or use a recovery link.
6. **Make yourself an admin** (after step 5):
   `docker compose exec gym_log flask --app app identity make-admin you@example.com`

## Admins and the People page

Admins get `/auth/people` on every app that uses sign-in, linked from
`/auth/account`. There they can invite people, change which apps they can
use, create recovery links, sign them out, and disable or enable accounts.

- **Only ATLAS can make or remove an admin** (`make-admin`, `remove-admin`).
  No web page can.
- **Every change asks for the admin's passkey**, and that check covers only
  the change shown. A signed-in browser alone can't change anything there.
- **Adding a passkey to an admin account** works only within 10 minutes of
  signing in. Otherwise a stolen session could add its own passkey.
- **The last active admin can't be removed or disabled.**
- **Being an admin doesn't show anyone's app data.** But whoever holds a
  recovery link can sign in as that person, so an admin could misuse one.
  The new passkey would show on that person's account page.
- A new app has to be added to `GRANTABLE_APPS` in `people.py`.

**Lost passkeys:** the sign-in page links to `/auth/recover`, where anyone
can ask for a recovery link. The request waits on the People page; it never
creates a link by itself, and the answer is the same whether or not the
email has an account. Check with the person before sending a link. If the
only admin loses her passkey, use `recover` on ATLAS.

## Day to day (any app's container; they share the database)

| I want to… | Run `flask --app app identity …` |
|---|---|
| Invite someone | `invite friend@example.com --apps gym_log` (link works once, 7 days) |
| Give an existing account another app | `grant friend@example.com mindless_meals` |
| Take an app away (keeps their data) | `revoke friend@example.com gym_log` |
| Help someone who lost their passkey | `recover friend@example.com` (link works once, 24 hours) |
| Lost phone: end every session | `sign-out friend@example.com` |
| Block an account | `disable friend@example.com` (and `enable`) |
| See accounts | `users` |
| See who asked for a recovery link | `requests` |
| Make someone an admin (or stop) | `make-admin friend@example.com` (or `remove-admin`) |

Inside a container: `docker compose exec <app> flask --app app identity …`.

## Security notes

- Sign-up is invite-only, and links are single use, even if two devices
  race on one link (tested).
- Every `POST` must come from `https://undercurrentlabs.dev` or a
  subdomain. This covers the cross-subdomain case that SameSite=Lax
  doesn't.
- **Emails** appear in full only to the person themselves and to admins.
  Invite and recovery pages show `s•••@example.com`, and passkeys are saved
  under the display name. Passkeys made before 2026-12-25 keep the email in
  their label until they're replaced.
- Raw session and link tokens are never stored. Passkeys are stored as
  public keys only.
- `next=` redirects only go to paths on the same site.
- Not yet: rate limiting (sign-in has no shared secret to guess) and
  email-code sign-in (#80).
