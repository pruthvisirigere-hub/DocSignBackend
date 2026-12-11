# Docspace backend

Django + DRF backend: user accounts (transplanted verbatim from the Furniture
project's `accounts` app), and a `documents` app for creating/editing
rich-text documents, importing a file into one, and sharing documents
between users. Client-facing REST APIs only — no admin API surface was
built for the `documents` feature (`accounts`' own existing admin endpoints
are included since it was copied as-is, but are not required).

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in DB credentials
python manage.py makemigrations accounts documents   # already generated, re-run only after model changes
python manage.py migrate
python manage.py runserver
```

Requires a local PostgreSQL database matching `.env`'s `DB_*` values.

## Supported file upload types

Only **.txt**, **.md**, and **.docx** can be imported into a new document
(`POST /documents/api/client/v1/documents/upload`). Any other extension is
rejected with `400 Unsupported file type. Allowed: .txt, .md, .docx`.
`.docx` conversion preserves headings (Heading 1-3), bold/italic/underline,
and bullet/numbered lists — not full Word formatting fidelity (fonts,
colors, tables, images are dropped).

## Accounts (transplanted, unchanged)

Email+password and email-OTP login, `/me`, forgot/reset password — see
`accounts/urls.py` / `accounts/api_v1_client/urls.py`, mounted under
`/api/v1/`. The app also carries e-commerce-specific models (fit details,
addresses, referral codes, non-customer staff roles) inherited from the
source project; they're unused by this product but were kept as-is per
"copy the whole app, no rework."

## Documents API (`/documents/api/client/v1/`)

All endpoints require `IsAuthenticated` (JWT access-token cookie set by
`accounts`' login endpoints, or an `Authorization: Bearer` header).

| Method | Path | Purpose |
|---|---|---|
| POST | `documents/create` | Create a blank document (owner = caller) |
| GET | `documents?scope=owned\|shared_with_me\|shared_by_me\|public&search=` | List documents by scope, searchable by name |
| GET | `documents/<slug>` | Retrieve a document's content |
| PATCH | `documents/<slug>` | Rename / edit content / change status (or access_type, owner-only) |
| DELETE | `documents/<slug>` | Delete (owner-only) |
| POST | `documents/upload` (multipart `file`) | Import a `.txt`/`.md`/`.docx` as a new document |
| GET | `documents/<slug>/share` | List a document's shares (owner-only) |
| POST | `documents/<slug>/share` | Share with a user by `email` + `type` (`VIEW`/`EDIT`) |
| PATCH | `documents/<slug>/share/<share_slug>` | Change a share's access level (owner-only) |
| DELETE | `documents/<slug>/share/<share_slug>` | Revoke a share (owner-only) |

**Access model**: a document is `PRIVATE` (default, visible only to its
owner and anyone explicitly shared with it) or `PUBLIC` (visible, read-only,
to any logged-in platform user). A share's `type` is `VIEW` (read-only) or
`EDIT` (can rename/edit content, not delete or manage sharing). Document
content is sanitized HTML — only `p, br, strong, em, u, h1, h2, h3, ul, ol,
li, blockquote` survive (bold/italic/underline/headings/lists, matching the
required rich-text feature set).

## Deviations from the usual house backend standard

Scoped down for this project's size:
- No Celery/Redis/Channels — file parsing is synchronous (fast, single small file).
- No S3/django-storages — local `media/` only.
- No Docker/k8s/CI — not needed to run/grade this locally.
# DocSignBackend
