# Phase 2 — Authentication & Workspace

## Implemented flow

1. `/register` creates a user account and starts a server-side tracked session.
2. `/login` verifies the password and starts a session.
3. FastAPI issues a JWT in an HttpOnly cookie (`hesabyar_session`). The browser never stores the token in localStorage.
4. `/companies` lists active memberships and lets the user create a company.
5. Selecting a company records `active_company_id` on the current session and sets an HttpOnly routing cookie (`hesabyar_active_company`). The server still checks membership on every company-scoped API; the routing cookie is not an authorization credential.
6. Next.js middleware redirects unauthenticated users to `/login` and authenticated users without a selected workspace to `/companies`. API authorization remains authoritative in FastAPI.

## Roles

| Role | Scope |
|---|---|
| owner | Full company control |
| admin | Company/member administration and accounting management; cannot create another admin |
| accountant | Accounting read/write and reports |
| viewer | Read-only accounting and reports |

Permission definitions live in `app/core/permissions.py`. Existing company membership checks remain in place. The company API now exposes the current user's permissions and supports member role/status updates with owner/admin restrictions.

## Session endpoints

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/logout`
- `GET /api/v1/auth/me`
- `GET /api/v1/auth/sessions`
- `POST /api/v1/auth/sessions/revoke-others`
- `GET /api/v1/auth/companies`
- `POST /api/v1/auth/companies`
- `POST /api/v1/auth/companies/{company_id}/select`

Company member endpoints:
- `GET /api/v1/companies/{company_id}/members`
- `POST /api/v1/companies/{company_id}/members`
- `PATCH /api/v1/companies/{company_id}/members/{member_id}`
- `GET /api/v1/companies/{company_id}/permissions`

## Database change

Migration `0005_auth_sessions` adds revocable server-side sessions, token JTI uniqueness, session expiry and the selected company reference. Run `alembic upgrade head` before starting the updated backend.

## Configuration

`FASTAPI_INTERNAL_URL` is the server-side target used by Next.js rewrites. Keep it pointed at the FastAPI origin. In production, set `ENVIRONMENT=production`, deploy behind HTTPS, and set `AUTH_COOKIE_SECURE=true`. The session cookie is HttpOnly and SameSite=Lax.

## Security boundaries and remaining hardening

- The middleware cookie check is a navigation guard only; FastAPI validates JWT, session state, user status and company membership.
- The active-company cookie is only a navigation hint. Do not trust it for data authorization.
- Passwords are hashed with Argon2id through `argon2-cffi`.
- Sessions can be revoked server-side; logout revokes the current session.
- Email verification, password reset, MFA, login throttling/lockout, device/IP metadata, audit logging, session renewal/rotation, and comprehensive CSRF protection are not implemented in this phase and are required before production rollout.
- Role permissions are centralized but not yet applied to every legacy server-rendered finance route. Existing API endpoints retain their explicit membership/role checks; the legacy web preview/demo routes need a separate authorization audit before production use.
