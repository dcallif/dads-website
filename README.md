# YourPersonalInformation.com — concept redesign

A concept redesign of [YourPersonalInformation.com](https://yourpersonalinformation.com), built around the original 1998 story and the depth of the real vault behind the login. The static concept lives at the repository root; the Django rebuild is under way in `server/`.

The idea: **the family strongbox**. Archival paper, ink navy, brass, engraved labels, and one memorable vault dial. The public site stays warm and human; the vault preview shows how the real app's 30 record types can feel organized instead of overwhelming (the demo models 24 of them).

> **Status:** design concept for review, not deployed. Direction approved: the “family strongbox” look stays. Rebuild decision: replace the current Laravel app with Django + PostgreSQL. The Django build serves every page, stores encrypted records per account, logs activity, records designated people, offers optional TOTP MFA with recovery codes, and has a manual release workflow. Last updated: November 27, 2026.

## Preview the static concept

No build step. On Windows, double-click **`preview.cmd`**. On macOS, double-click **`preview.command`**. Either one starts a small local server and opens `http://localhost:4173` in your browser. Leave the terminal window open while you browse; close it or press `Ctrl+C` when you are done.

If macOS will not run a `.command` file, see the [macOS notes](#macos-notes) below.

You can also open `index.html` directly, or serve the folder yourself:

```powershell
npx serve .
# or
python -m http.server 8000
```

A local server is best if you want the demo vault's browser storage to behave consistently.

## Django build

The rebuild lives in `server/` and reuses this concept's CSS, JavaScript, and page content as Django templates. On Windows, double-click **`server/preview.cmd`**; on macOS, double-click **`server/preview.command`**. Either one creates the virtual environment on first run, applies migrations, and opens `http://127.0.0.1:8000`.

### macOS notes

- If the folder was copied from Windows, macOS may remove the executable bit. Open Terminal in the project folder once and run:

  ```bash
  chmod +x preview.command server/preview.command
  ```

- If macOS blocks a downloaded `.command` file, right-click it and choose **Open**, or clear the download quarantine:

  ```bash
  xattr -d com.apple.quarantine preview.command server/preview.command
  ```

- The Django preview's first run downloads Python packages, so it needs internet access and may take a few minutes. Leave the Terminal window open while it works.
- A Windows `.venv` copied along with the folder is detected and rebuilt automatically on macOS.
- If Python 3.12 or newer is missing, install it from [python.org](https://www.python.org/downloads/). The Django preview uses `python3` and `.venv/bin/python`; no Homebrew setup is required.

Manually:

```powershell
cd server
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

On macOS, use `python3` and the virtual environment's `bin` folder:

```bash
cd server
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

What is in place:

- All public pages render through one base template (`server/templates/base.html`); legacy `.html` URLs redirect to the new routes.
- A custom email-based user model, Argon2 password hashing, CSRF protection, and secure cookie/HTTPS defaults.
- Real register, login, and logout. `/vault/` requires a signed-in account.
- A server-rendered vault: all 24 drawers, per-account records, add/edit/delete, and search. New accounts start empty and can load a sample set with one click.
- The vault overview includes a four-step **Set up your vault** walkthrough: add a record, choose designated people, write the release plan, and enable MFA. Progress is computed from real data, every step is clickable, and the guide can be hidden and restored.
- Record details and file attachments are encrypted at rest with Fernet (`server/vault/crypto.py`). Names and drawers stay searchable; details are decrypted only when the owner opens or searches their own vault.
- Attachments can be added from the add-record dialog or a record's edit page: PDF, PNG, JPEG, WebP, or plain text up to 10 MB. Multiple files can be selected when adding a record. Uploads are checked by extension, content type, size, and file signature. Downloads are owner-only, forced to download rather than render, and audited.
- New registrations must verify their email before the vault opens. Verification emails can be resent, and the link expires after three days.
- Password reset works from the sign-in page. A completed reset also verifies the email address, since the link proves ownership.
- Optional TOTP two-factor authentication lives at `/vault/security/`: scan a QR code, confirm a six-digit code, and the vault requires that code after the password. It can be turned off again with the account password.
- The same Security page supports changing the account password and signing out every other browser session. Changing the password signs out other sessions automatically; the current session stays active.
- `/vault/account/` can export a zip of the account, records, designated people, release plan, activity, and decrypted attachments after password confirmation. The export itself is deliberately not encrypted.
- The same page can permanently delete the account after password and “DELETE” confirmation. Records, attachments, designated people, release plans, evidence, and MFA devices are removed; a final user-less audit event records the deletion.
- Enabling MFA generates ten one-time recovery codes, shown once. They can replace the authenticator code at sign-in, are consumed on use, and can be regenerated with the account password (which invalidates the old set).
- A release plan at `/vault/release/` can be armed once at least one designated person has drawers selected. Disarming cancels pending and approved access.
- A designated person can submit a public request at `/release/request/` using the owner's email and the email recorded for them. The response is generic, and matching requests enter manual review.
- Requesters can attach an optional death certificate or supporting document. Evidence is checked by extension, content type, size, and file signature, encrypted, downloadable only by staff, and shown inline in the admin request page.
- If `CLAMAV_HOST` is configured, attachments and evidence are scanned with ClamAV before storage. Scanning fails closed: if ClamAV is unreachable, the upload is rejected.
- Staff review requests in Django admin. Approval requires the identity-verification checklist; when evidence exists, it must also be marked reviewed. A verification reference and encrypted review notes can be recorded. Status is read-only so it can only change through the approve/deny actions. Approval issues a signed time-limited link to only that person's chosen drawers and files, and emails it to the requester. If email fails, the link is still shown to staff to deliver manually. Access is audited. Nothing releases automatically.
- A scheduled maintenance job marks approved links as expired after `RELEASE_ACCESS_DAYS` and emails the requester. It can be run manually with `manage.py expire_release_requests`; `--dry-run` previews and `--no-email` skips notifications.
- Login, registration, and password-reset requests are throttled per IP; the limits use Django's cache and should move to a shared cache (Redis) for multiple workers.
- In development, verification and reset emails print in the preview window through Django's console email backend.
- An audit log at `/vault/activity/` records sign-ins, sign-outs, drawer views, record changes, sample loading, designated-person changes, attachment uploads/downloads/deletes, email verification, password resets, two-factor changes, exports, and session revocation. It stores summaries, never record details or file contents.
- Designated-people planning at `/vault/people/`: name, relationship, contact, encrypted notes, and which drawers each person would receive. No access is granted yet.
- SQLite locally; PostgreSQL switches on when `POSTGRES_DB` is set. Production also requires `FIELD_ENCRYPTION_KEY` (see `server/.env.example`).
- Encryption keys can be rotated in place: old keys stay available for decryption while `manage.py rotate_field_key` rewrites record details, designated-person notes, and attachment files with the new primary key.
- 151 automated tests cover pages, auth, email verification, password reset, password change, session revocation, account export/deletion, throttling, MFA setup/login/disable, recovery codes, key rotation, backups/restore verification, release arming/requests/access, release evidence, review checklist enforcement, access-link email delivery, expiry jobs, upload signature and malware scanning checks, multi-owner share isolation, setup-walkthrough progress, encryption at rest, vault ownership, CRUD, search, seeding, audit logging, designated people, encrypted attachments, readiness/request IDs, Sentry configuration, structural and contrast accessibility checks, the test-account commands, route protection, `robots.txt`, and legacy redirects: `python manage.py test`.

Authentication uses Django's built-in login and password-reset views with custom email verification, a verification gate, cache-based throttling, `django-otp` TOTP, and recovery codes. The release plan, request intake, staff approval, and time-limited access flow are in place.

**Identity verification decision:** manual staff review only. The reviewer guide is `docs/manual-release-review.md`; approval requires the checklist, a verification reference, and encrypted review notes.

### Test account

For local review, create or reset a known account with sample data:

```powershell
cd server
.\.venv\Scripts\python.exe manage.py create_test_account
```

- **Email:** `test@yourpersonalinformation.test`
- **Password:** `PreviewOnly-2026!`

The command creates 8 sample records and 2 designated people, marks the account's email as verified, and removes any MFA device so the known password works. Re-running it resets the password and only adds missing sample data. Use `--no-data` for an empty vault, or `--email` / `--password` to override the defaults. It is disabled unless local development is allowed (`ALLOW_TEST_ACCOUNT`; production turns it off automatically).

Set the SMTP variables in `server/.env.example` for real email delivery. Without them, development uses the console backend, so verification and reset links appear in the preview window.

### Multi-role test accounts

For release and secure-share testing, create several accounts at once:

```powershell
cd server
.\.venv\Scripts\python.exe manage.py create_test_accounts
```

- **Owner A:** `test@yourpersonalinformation.test` / `PreviewOnly-2026!`
- **Owner B:** `other@yourpersonalinformation.test` / `PreviewOnly-2026!`
- **Reviewer:** `reviewer@yourpersonalinformation.test` / `PreviewOnly-2026!` (staff/superuser)

The command seeds separate vaults for both owners, gives Owner A an armed plan, creates a pending request and an approved request, and prints a working time-limited access link for Marcus. Owner B has separate records and a disarmed plan, so share isolation can be checked manually. Re-running it is safe; use `--no-release` to skip the release requests and link.

Keep `FIELD_ENCRYPTION_KEY` stable and backed up: losing it means the encrypted records cannot be read. Changing `SECRET_KEY` in development also invalidates the derived local key, so existing local records will need to be reset. The local database at `server/db.sqlite3` also holds your account and records; back it up before deleting or moving the project.

### Rotating the encryption key

1. Generate a new key:

   ```powershell
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```

2. Set `FIELD_ENCRYPTION_KEY` to the new key and `FIELD_ENCRYPTION_OLD_KEYS` to the previous key(s), comma-separated.
3. Restart the app, then dry-run and rotate:

   ```powershell
   cd server
   .\.venv\Scripts\python.exe manage.py rotate_field_key --dry-run
   .\.venv\Scripts\python.exe manage.py rotate_field_key
   ```

4. Confirm sign-in and a few records/attachments open, then remove `FIELD_ENCRYPTION_OLD_KEYS` and restart.

Back up the database and `server/media/` before rotating. The command is safe to re-run; it re-encrypts every value with the current primary key and reports any record it cannot decrypt.

### Using the release workflow

1. Add a designated person with at least one drawer selected.
2. Open `/vault/release/` and arm the plan.
3. Set `RELEASE_REVIEW_EMAIL` so requests reach the reviewer.
4. The designated person submits `/release/request/` using the owner's email and the email recorded for them, optionally attaching a death certificate or supporting document.
5. A staff reviewer opens the request in Django admin, downloads any evidence, records the verification reference/notes, marks identity and evidence reviewed, saves, and chooses **Approve and issue time-limited access**. The link is emailed to the requester and also shown in the admin message for manual delivery if email fails.
6. The link expires after `RELEASE_ACCESS_DAYS` (7 by default) and is limited to that person's drawers and files.
7. Disarming the plan cancels pending and approved access immediately.

## Deploy with Docker

The repository includes a small production stack: the Django app under gunicorn, PostgreSQL, and Caddy for TLS and reverse proxying.

1. Copy the production environment examples and fill in every secret:

   ```powershell
   Copy-Item server\.env.production.example server\.env.production
   Copy-Item deploy\caddy.env.example deploy\caddy.env
   ```

   Set `DJANGO_SECRET_KEY`, the PostgreSQL password, `FIELD_ENCRYPTION_KEY`, and SMTP settings. Set `DOMAIN` in `deploy/caddy.env`. For a local container check, use `DOMAIN=localhost`; Caddy will use its internal certificate authority. Keep `localhost` in `DJANGO_ALLOWED_HOSTS` and `https://localhost` in `DJANGO_CSRF_TRUSTED_ORIGINS` for that case.

2. Build and start:

   ```powershell
   docker compose up -d --build
   ```

3. Create the first reviewer account:

   ```powershell
   docker compose exec app python manage.py createsuperuser
   ```

4. Open `https://DOMAIN/` and check `https://DOMAIN/healthz`.

Useful operations:

```powershell
docker compose logs -f app
docker compose build app
docker compose up -d app
docker compose down
```

Back up the PostgreSQL volume, the `media_data` volume, and `FIELD_ENCRYPTION_KEY` together. A database backup without the key cannot decrypt the vault. The app also has a `backups_data` volume for the backup command below.

The app container runs migrations and collects static files on start. `ALLOW_TEST_ACCOUNT=0` keeps the local test-account commands disabled in production. The CI workflow in `.github/workflows/ci.yml` runs the suite against PostgreSQL, runs Django's production checks, and runs the Playwright/axe accessibility audit.

## Monitoring

- `/healthz` is a liveness check that does not touch the database.
- `/readyz` checks the database and returns `503` when it is unavailable. The container health check uses this endpoint.
- Every response includes `X-Request-ID`; an incoming value is echoed, otherwise a new ID is generated. Log lines include the same ID.
- Application logs go to stdout, and Caddy logs requests to its own stdout. In Docker, use `docker compose logs -f app` / `caddy`.
- Optional Sentry error reporting is enabled with `SENTRY_DSN`; PII is disabled, and tracing is controlled by `SENTRY_TRACES_SAMPLE_RATE`.
- Point an external uptime monitor at `/readyz` and alert on non-200 responses. Alert when the `backup` or `maintenance` container restarts or exits, since a failed backup, verification, or expiry job stops its loop.

## Malware scanning

ClamAV scanning is optional. To enable it with Docker:

```powershell
# In server/.env.production: CLAMAV_HOST=clamav
docker compose --profile clamav up -d
```

When `CLAMAV_HOST` is empty, scanning is disabled. When it is set, a scanner failure rejects the upload rather than accepting an unscanned file. The scanner connection is controlled by `CLAMAV_HOST`, `CLAMAV_PORT`, and `CLAMAV_TIMEOUT`; the ClamAV container handles signature updates and uses the `clamav_data` volume.

## Accessibility

`server/core/test_accessibility.py` renders the public, vault, release, and account pages and checks for:

- a language attribute, page title, and exactly one `h1`
- a skip link
- accessible names on links and buttons
- labels or accessible names on form controls
- `alt` text on images

`server/core/test_contrast.py` checks the key palette pairs (body text, muted text, brass accents, dark surfaces) against WCAG contrast thresholds, and the stylesheet honors `prefers-reduced-motion`.

For a real-browser pass, run the Playwright + axe audit in `a11y/`:

```powershell
npm --prefix a11y install
npx --prefix a11y playwright install chromium

# in another terminal, with the Django server running on 8020
cd server
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8020

# back in another terminal
npm --prefix a11y run audit
npm --prefix a11y run responsive
```

The axe audit signs in as the test account, checks public, vault, security, account, release, and activity pages, and fails on serious/critical WCAG A/AA violations. The responsive audit checks six viewports from 320px phones to 1920px desktops for horizontal overflow, body text below 18px, and visible text below 12px. Override `BASE_URL`, `A11Y_EMAIL`, or `A11Y_PASSWORD` if needed. The latest runs found no violations.

These are automated checks, not a substitute for a manual audit. Keyboard navigation, focus order, screen-reader output, and cross-browser behavior still need review.

## Cookie notice

The public pages show a small essential-cookies notice. The site currently uses only session and CSRF cookies for sign-in and security — no advertising or analytics cookies. The dismissal is stored in the browser's local storage, not in another cookie. If analytics or third-party scripts are added later, replace this notice with a real consent mechanism.

## Backups

Create an encrypted archive of the database and uploaded files:

```powershell
cd server
.\.venv\Scripts\python.exe manage.py backup
```

- SQLite uses `VACUUM INTO`; PostgreSQL uses `pg_dump`.
- Media files are included by default (`--skip-media` to omit them).
- `BACKUP_ENCRYPTION_KEY` encrypts the archive; use a key separate from `FIELD_ENCRYPTION_KEY`.
- `BACKUP_KEEP` controls retention (14 by default, or `--keep`).
- Without `BACKUP_ENCRYPTION_KEY`, the command warns and writes an unencrypted zip.

Verify that a backup can actually be restored, and optionally extract it:

```powershell
.\.venv\Scripts\python.exe manage.py verify_backup backups\vault-backup-....zip.fernet --extract-to ..\restore-check
```

The verifier checks the archive CRC, the database checksum, database integrity/restore readability, and the media count. It does not touch the live database.

In Docker:

```powershell
docker compose exec app python manage.py backup
docker compose exec app python manage.py verify_backup /app/backups/vault-backup-... --extract-to /tmp/restore-check
```

The Compose stack includes a `backup` service that runs a backup, verifies the latest archive, then sleeps for `BACKUP_INTERVAL_SECONDS` (24 hours by default). It writes to the `backups_data` volume and has read-only access to media. Outside Docker, schedule `manage.py backup` with cron, Task Scheduler, or the platform scheduler. Keep the backup archive, `BACKUP_ENCRYPTION_KEY`, `FIELD_ENCRYPTION_KEY`, and the media volume in separate secure storage. To restore, stop the app, verify/extract the archive, restore the database dump, replace `server/media/`, and restart with the original field key.

## Deploy to Render

`render.yaml` at the repository root is a Render Blueprint for a Docker web service with a persistent disk. It replaces the Compose stack: Render terminates TLS, runs no Caddy or ClamAV sidecar, and its cron jobs cannot see the web service's disk.

The blueprint creates:

- a `yourpersonalinformation` Docker web service from `server/Dockerfile`, built with the repository root as context so the shared `assets/` directory is included
- a `ypi-db` Render Postgres instance (`0.1c-256mb`, 1 GB disk, about $6/month)
- a 10 GB persistent disk mounted at `/var/data`, with media at `/var/data/media` and backups at `/var/data/backups`
- generated `DJANGO_SECRET_KEY`, `FIELD_ENCRYPTION_KEY`, and `BACKUP_ENCRYPTION_KEY`
- a `/readyz` health check
- automatic trust for `RENDER_EXTERNAL_HOSTNAME` in `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`

The `0.5c-512mb` web service, the database, and the disk come to roughly $16/month on the Hobby workspace plan. Persistent disks require a paid web service, so the free tier cannot run this configuration.

### First deployment

1. Make sure the repository is pushed to GitHub, GitLab, or Bitbucket. Render Blueprints deploy from a Git repository; this project is already initialized as one.
2. In Render, choose **New > Blueprint**, connect the repository, and apply `render.yaml`.
3. When Render prompts for the `sync: false` values, fill in the email settings (`EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`, and `RELEASE_REVIEW_EMAIL`). Any SMTP provider works. Email is required for sign-up verification, password resets, and release access links.
4. Deploy and watch the logs for `migrate` and `collectstatic`, then confirm `https://<service>.onrender.com/readyz` returns `200`.
5. Open a Render Shell and create the reviewer account: `python manage.py createsuperuser`.
6. Sign in at `/login/` and open `/admin/` or the manual release review page.

To use a custom domain, add it in Render and set `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` in the service environment, for example `DJANGO_ALLOWED_HOSTS=example.com,www.example.com` and `DJANGO_CSRF_TRUSTED_ORIGINS=https://example.com,https://www.example.com`. The `onrender.com` hostname is trusted automatically.

For a quick demo without SMTP, set `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend` and read verification and reset links in the Render logs instead. Release emails to other people will not be delivered in that mode, so use real SMTP before demonstrating the full release flow.

### Disk and permissions

`server/entrypoint.sh` starts as root only long enough to create and `chown` the disk directories, then drops to the non-root `app` user before migrations and gunicorn. If the mounted media path is not writable, startup fails with a clear error instead of failing later on the first upload. The disk is single-instance and prevents zero-downtime deploys; move media to S3-compatible object storage before scaling.

### Backups and keys

- Use Render's managed Postgres backups and point-in-time recovery for the database.
- Use Render disk snapshots for uploaded files. A disk snapshot and a database backup are only useful together.
- The app-level `manage.py backup` command writes inside `/var/data/backups`, but a Render cron job cannot access that disk. Run it manually from a Shell if needed; it does not replace platform snapshots.
- Store `FIELD_ENCRYPTION_KEY` and `BACKUP_ENCRYPTION_KEY` outside Render as well. The generated values are visible in the dashboard, but losing them makes existing records and backups unreadable.

### Other Render differences

- **Caddy is not used.** Render terminates TLS and forwards `X-Forwarded-Proto`; Django already trusts it.
- **ClamAV is not bundled.** Leave `CLAMAV_HOST` empty or point it at an external scanner.
- **Expiry can run as a Render cron job:** `python manage.py expire_release_requests` daily, with the same database environment variables. It does not need the disk.
- **Cache throttling is process-local.** One instance is fine for a first deployment; multiple instances need Render Key Value and a shared `CACHES` setting.

## Sharing the concept

The static concept is the set of files at the repository root — upload those as-is to any static host (Netlify, Cloudflare Pages, S3, GitHub Pages, or the existing server) with no build step. Leave `server/` and `a11y/` off any static host; they are application and test tooling, not public assets.

1. Upload the root site files to a staging URL for review.
2. Keep `robots.txt` set to `Disallow: /` so the concept is not indexed.
3. Keep the “Concept redesign — not the live site.” footer note in place.

Do not point the production domain at the concept build until the build checklist below is complete.

## Static concept pages

| File | What it is |
| --- | --- |
| `index.html` | Marketing home: hero vault dial, six drawers, privacy promise, release plan, story, testimonials |
| `about.html` | The longer family story, including the boxes, the 100+ names, and the vigilance |
| `contact.html` | Four real contact routes (account, advertising, hiring, hello) |
| `login.html` | Members' entrance, with a demo sign-in |
| `register.html` | Open a vault, with a demo registration |
| `vault.html` | **Demo vault** — 24 drawers, sample records, search, add-record dialog, release plan |
| `privacy.html` | The existing privacy policy, reformatted |
| `terms.html` | The existing terms & conditions, reformatted |

Shared assets live in `assets/css/site.css`, `assets/js/site.js`, and `assets/favicon.svg`. The Django routes mirror this table at `/`, `/about/`, `/contact/`, `/login/`, `/register/`, `/vault/`, `/privacy/`, and `/terms/`.

## What is interactive

- **Vault dial**: hover or focus a drawer and the brass needle turns to it, with the matching engraved label lighting up.
- **Mobile menu**: keyboard and Escape support, closes on outside click.
- **Demo auth**: in the static concept, the sign-in and registration forms validate, then open the sample vault. Nothing is sent. The Django build has real accounts and sessions.
- **Demo vault**: category navigation (hash-routed, so `vault.html#wills` works, or `/vault/#wills` in the Django build), search, add record, and a working release-plan panel. Added records use `localStorage` and stay in that browser only.
- **Legal pages**: sticky contents on desktop, horizontal topic scroller on mobile, print styles.

## Design direction

- **Palette**: paper `#F1EEE5`, ink navy `#182538`, vault navy `#17263F`, brass `#A97E3F` / `#C9A260`, oxide `#9B4A34`.
- **Type**: Newsreader for display (a literary, slightly archival serif) and Archivo for UI and body. Both from Google Fonts. The base scale is 18px with a 19px body and a 12px floor for secondary text.
- **Layout**: an asymmetric hero built around the vault dial; a drawer wall that echoes safety-deposit boxes and card catalogs; a dark privacy band with rubber-stamp promises; a release plan as a numbered sequence because it genuinely is one.
- **Details**: engraved plate labels, brass drawer pulls, a key tag, a monogram seal, and a footer line preserved from the original: “Data Spelunker — Caving your Data Information.”

This direction is approved. Treat the palette, type, and dial as the baseline rather than an option to re-explore.

## Rebuild stack

The rebuild replaces Laravel with **Django + PostgreSQL**, server-rendered, reusing this concept's HTML and CSS as templates. It was chosen because it is the lightest option that is still secure by default:

- **Lightweight:** one Python service and one database. No SPA build, no separate API tier. The existing pages become Django templates, and a small `vault.js` handles the dialog and mobile drawer picker.
- **Fast:** server-rendered pages, Postgres indexes, and ordinary HTTP caching. This is a low-traffic, record-oriented site, so most pages need no client-side JavaScript at all.
- **Secure by default:** Django provides parameterized queries, template escaping, CSRF protection, clickjacking headers, secure session cookies, and Argon2 password hashing out of the box. Email verification, password reset, auth throttling, `django-otp` TOTP, one-time recovery codes, and staged Fernet key rotation are in place; vault access is audited, sensitive fields are encrypted, and database and object-storage encryption stay enabled. Per-record key isolation is next.

Deployment shape: one app container behind Caddy (automatic TLS and security headers), managed PostgreSQL, S3-compatible storage with server-side encryption, and daily backups with restore tests.

Alternatives rejected: Next.js and SvelteKit add a JavaScript build chain and a much larger dependency surface; FastAPI and Flask leave authentication, sessions, and CSRF to hand-written code; Go is fast but slower to build and still leaves auth to you.

## Picking this up tomorrow

Everything is in this folder. The static concept still needs no build step; the Django build has its own virtual environment and local SQLite database under `server/`.

1. Static concept: double-click **`preview.cmd`** on Windows or **`preview.command`** on macOS (or open `index.html` directly). Django build: double-click **`server/preview.cmd`** on Windows or **`server/preview.command`** on macOS.
2. The direction is settled: keep the “family strongbox” look. The rebuild uses Django + PostgreSQL; Laravel is out. The scaffold in `server/` already renders every page and handles real accounts, so start there rather than from a blank project.
3. The remaining open decisions are scope (which of the real 30 record types ship first), legal copy, and where the rebuilt app will be hosted. When those are settled, work through “Before this goes live” below.
4. For a client review link, see “Sharing the concept” above.

Neither preview server is a background system service — each runs only while its window is open. Static demo records live in the browser's `localStorage`; Django accounts live in `server/db.sqlite3` locally.

## Important demo notes

The static concept at the repository root is a front-end preview, **not a production vault**:

- There is no backend, authentication, database, file upload, or encryption in the static concept. Its sign-in forms are demonstrations.
- The Django build has real accounts, sessions, optional MFA, encrypted records, encrypted attachments, audit logging, and a manual release workflow.
- The static sample data is invented. Do not enter real personal information into the static preview.
- Records added in the static preview are stored in `localStorage` in that browser. Clear site data to remove them. Django records live in the server database.
- The legal pages reproduce the **existing** policy and terms text (last modified May 2022), reformatted only. They need a legal review before publishing.
- The marketing promises (“not sold, not rented, not shared”) are carried over from the current site. The current privacy policy includes some disclosure exceptions (for example, email marketing providers and a merger/acquisition). Reconcile the marketing copy with the policy before launch.
- The footer marks the site as a concept. Remove that note when it becomes the real site.
- The site is set to be `Disallow: /` in `robots.txt` while it is a concept.

## Known limitations

These are expected for a concept, but state them plainly so nobody assumes more than exists:

- `vault.html` (static concept) can be opened directly and is not gated by its demo sign-in. In the Django build, `/vault/` requires login.
- MFA is optional. Recovery codes are shown once when generated; losing both the authenticator and the codes requires an administrator to delete the device.
- Account exports are unencrypted zips containing decrypted data. Store them securely and delete them when no longer needed. Backups may retain account data until they expire after deletion.
- Release identity verification is deliberately manual. `docs/manual-release-review.md` defines the accepted process; no independent identity provider is used. Evidence is optional; when present, it must be marked reviewed before approval.
- ClamAV scanning is optional and disabled unless `CLAMAV_HOST` is set. Upload validation still checks signatures when scanning is off.
- Release access is a signed bearer link: anyone who has it can view the selected drawers until it expires. Delivery depends on SMTP; staff can copy the link from admin when email fails.
- Record details and attachments are encrypted, but names, drawer choices, and audit summaries are not.
- Throttling is process-local by default and keys on `REMOTE_ADDR`. Use Redis or another shared cache before running multiple app workers, and configure trusted proxy headers so limits see the real client IP.
- Attachments are limited to PDF/PNG/JPEG/WebP/text and 10 MB. They are virus-scanned only when `CLAMAV_HOST` is configured, and there is no versioning. `MEDIA_ROOT` is private; do not configure the web server to serve `server/media/` directly.
- Designated people do not have accounts. They submit a request with the email recorded for them, and a staff reviewer decides whether to issue access.
- Audit IP addresses come from the direct connection. Behind a proxy, the server must be configured to record the real client address.
- Encryption is field-level, not end-to-end. The server holds the key, so a server compromise can expose records. Rotation is a manual command; per-record keys and automated rotation are not implemented.
- Sample record dates are fixed (for example “Nov 12”) and do not move with the calendar.
- Search filters only the drawer currently open, not all drawers at once.
- There is no `404.html` or `sitemap.xml`.
- Structural, palette-contrast, and Playwright/axe checks are automated. A manual screen-reader, keyboard, and cross-browser audit is still needed. The concept targets current evergreen browsers.
- Fonts load from Google Fonts, which makes a third-party request on every page.

## Before this goes live

### Decisions still open

1. **First-release scope.** The demo models 24 drawers; the real app has 30 record types. Decide which records ship first and how much of the existing feature set is in scope.
2. **Legal copy.** Review the policy, terms, and public privacy claims together. Reconcile “not sold, not rented, not shared” with the policy's disclosure exceptions.
3. **Hosting target.** Choose the host and domain. A Docker Compose stack with PostgreSQL and Caddy is included; a managed platform is also possible.

### Build checklist

1. **Authenticated Django app** (**started**): accounts, Argon2 hashing, CSRF, session handling, email verification, password reset, throttling, MFA with recovery codes, staged key rotation, field-level encryption, and audit logging are in place. Still needed: per-record key isolation and automated rotation.
2. **Replace the sample vault** (**started**): records are real, per-account, encrypted, and can hold encrypted attachments; designated people and drawer-level intent are recorded. Still needed: attachment versioning and a scanner deployment decision.
3. **Release workflow** (**started**): arming, public request intake, encrypted supporting-document upload, staff review/download, an enforced manual verification checklist and reviewer guide, approval, emailed and copyable time-limited access links, selected drawers and files, attachment access, optional ClamAV scanning, an audit trail, and scheduled expiry with requester notifications are in place. Still needed: richer reviewer operations.
4. **Add production essentials** (**started**): the container stack, TLS proxy, production checks, CI, scheduled encrypted backups with restore verification, readiness/request-ID monitoring, Sentry hooks, an essential-cookies notice, and structural/contrast/axe accessibility checks are in place. Still needed: a manual screen-reader/keyboard audit, a consent system if analytics are added, and an external alert destination.
5. **Self-host the fonts** and remove the Google Fonts dependency.
6. **Switch over**: remove the concept footer note and change `robots.txt` to allow indexing.
7. **Photography**: the concept is deliberately image-free; the dial and typography carry it. If photography is added, keep it to real family documents, hands, and archive boxes rather than stock office imagery.

## File notes

- `assets/css/site.css` contains the whole design system and all page styles.
- `assets/js/site.js` contains the small public-site interactions and the demo vault.
- `server/` is the Django rebuild. `server/preview.cmd` (Windows) or `server/preview.command` (macOS) runs it; `server/.env.example` documents PostgreSQL, encryption key, email, and production settings.
- `server/vault/` holds the record, attachment, and designated-person models, Fernet helpers, drawer definitions, CRUD views, and templates.
- Encrypted uploads live under `server/media/`, which is gitignored. Back it up together with `FIELD_ENCRYPTION_KEY`; lose either and the files cannot be opened.
- `server/auditlog/` holds the audit-event model, login/logout signals, and the activity page.
- `server/vault/upload_validation.py` checks upload extensions against file signatures; `server/vault/scanning.py` performs optional ClamAV scans.
- `server/accounts/` holds the custom user, verification tokens/emails, throttling, the verification and MFA gates, TOTP setup/verification views, recovery-code generation, password change, session revocation, account export/deletion, and the related templates.
- `server/accounts/test_security.py` covers password changes and signing out other sessions; `server/accounts/test_account_data.py` covers export and deletion.
- `server/vault/management/commands/rotate_field_key.py` re-encrypts records, designated-person notes, and attachments during key rotation.
- `server/release/` holds the release plan, request, evidence, signed access link, access email, staff review, and release templates.
- `docs/manual-release-review.md` is the accepted reviewer procedure for identity and evidence verification.
- `render.yaml`, `server/Dockerfile`, `server/entrypoint.sh`, `compose.yaml`, and `deploy/Caddyfile` make up the deployment stack. Docker builds use the repository root as context so the shared `assets/` directory is included; `.dockerignore` keeps local environments and media out of the image. `.github/workflows/ci.yml` runs tests, production checks, the browser accessibility audit, a production image build that verifies the static assets, and syntax/executable-bit checks for the macOS preview scripts.
- `backup` and `verify_backup` live in `server/core/management/commands/`; tests are in `server/core/test_backup.py`.
- `server/core/middleware.py` adds request IDs and logging context; `server/core/monitoring.py` initializes optional Sentry reporting; `assets/js/onboarding.js` handles setup-guide dismissal; `assets/js/cookie-note.js` handles the essential-cookie notice.
- `server/backup-loop.sh` drives the scheduled backup container; `server/maintenance-loop.sh` runs the release-expiry job. `server/core/test_accessibility.py` and `server/core/test_contrast.py` run the structural checks.
- `a11y/` contains the Playwright + axe audit used for the real-browser accessibility pass.
- `create_test_accounts` seeds Owner A, Owner B, a reviewer, and a sample release flow for local secure-share testing.
- Django tests live in `server/core/tests.py`, `server/accounts/tests.py`, `server/accounts/test_accounts.py`, `server/accounts/test_account_data.py`, `server/accounts/test_mfa.py`, `server/accounts/test_security.py`, `server/vault/tests.py`, `server/vault/test_rotation.py`, `server/auditlog/tests.py`, `server/release/tests.py`, and `server/core/test_backup.py`.
- Legal pages were generated from the site's existing text; edit the Django templates (or the static HTML) if the policy changes.
- No real personal data is included in this project. Local testing accounts and records stay in `server/db.sqlite3`, which is ignored by git and safe to delete.
