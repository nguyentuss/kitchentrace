# Security

## Login and lockout

Each page except the login page and `/healthz` needs a login.
The logout URL needs no login. A POST to it ends the session of the user, and it sends a visitor to the login page.
`django-axes` counts the failed logins for each pair of user name and client address.
In production, the client address is the last entry of `X-Forwarded-For`, because the TLS proxy adds that entry.
A client can put other entries in the header, so the application reads no other entry.
When the last entry is not an IP address, the client address is the address of the connection.
An IPv6 address with a zone id, such as `fe80::1%eth0`, counts as no IP address.
In production, the address of the connection is the address of the proxy.
With no such header, and outside production, the client address is the address of the connection.
After 5 failed logins, the pair is locked for 15 minutes.
A locked login gets the answer 429 and the page `accounts/locked.html`.
A good login sets the count of the pair back to zero.

A session cookie lasts 8 hours at most, and it ends with the browser.
Logout is a POST request.

## Passwords

Django stores each password as an Argon2 hash.
The other hashers in `PASSWORD_HASHERS` let Django read a hash of their kind.
Django then stores a new Argon2 hash at the next good login.

A new password must pass four Django validators.

- It has 12 characters or more.
- It is not like the user name, the names of the user, or the email address.
- It is not on the list of common passwords.
- It is not only digits.

## Roles and permissions

`kitchentrace/accounts/policy.py` holds the one table that gives each role its permissions.
The command `export_diagrams` writes the table to the [permissions page](generated/permission-matrix.md).
Each role has the permissions of the role above it, and one more.

| Permission | What it opens |
| --- | --- |
| `RECORD` | The pages that add a delivery, a batch, a serving, or an incident report, and the lists of deliveries, batches, servings, and lots |
| `INVESTIGATE` | The trace pages, the incident pages, and the hold actions |
| `ADMINISTER` | The Django admin site for users, suppliers, and locations |

The base view `Guarded` reads the table for each request.
A visitor goes to the login page, and a user with the wrong role gets the answer 403.
A template shows only the links that the role of the user opens.

`User.save()` sets `is_staff` and `is_superuser` from the role.
Thus only an `ADMIN` opens the admin site, and the role is the one source of access.
The admin site shows no groups, and it shows `is_staff` and `is_superuser` as read-only fields.
It also shows the login records of `django-axes`.
The command `createsuperuser` makes a user with the role `ADMIN`.

## Headers and the content security policy

`SECURE_CSP` sends a content security policy with each response.
Each source is the site itself, objects are blocked, and no other site can put a page in a frame.
The templates hold no `<script` tag, and a test in `tests/unit/test_design_budget.py` holds this rule.

| Header | Value |
| --- | --- |
| `Content-Security-Policy` | `default-src`, `script-src`, `style-src`, `img-src`, `base-uri`, and `form-action` are `'self'`, and `object-src` and `frame-ancestors` are `'none'` |
| `X-Frame-Options` | `DENY` |
| `X-Content-Type-Options` | `nosniff` |
| `Referrer-Policy` | `same-origin` |

Each form uses the Django CSRF token.

## Production configuration

The module `kitchentrace.settings.prod` reads its values from the environment.
The production compose file reads the database user, the database password, the database name, and the image name.
`.env.example` at the repo root lists each variable with its rule and its default.
HSTS covers the subdomains and asks for no preload.
The session and CSRF cookies are secure, HTTP only, and `SameSite=Lax`.
The application trusts the headers `X-Forwarded-Proto` and `X-Forwarded-For` from one TLS proxy on the same host.
Make sure that the proxy sets `X-Forwarded-Proto` and adds the client address at the end of `X-Forwarded-For`.
WhiteNoise serves the static files with a hash in each name.
The [CI table](development.md#ci) gives the job that checks this module.

The HSTS preload list is a separate choice of the owner of the domain, so the module silences the check `security.W021`.

## Limits of the system

The system does not protect or keep these things.

- No second factor protects a login, and a session has no idle limit.
- No page and no admin action deletes an event row, or changes a delivery, a lot, a batch, or a serving.
  Thus a wrong event row stays, and only a change in the database corrects it.
- No hash chain protects the records against a person with access to the database.
- The system keeps no photo, no lab document, and no report file.
- The system sends no message to people.
- The system keeps no retained food sample.
- One installation serves one kitchen. It keeps no data apart for a second kitchen.
- The production compose file has no TLS proxy and no backup of the database. The owner of the installation adds both.
  The [compose files](development.md#deployment) give where the proxy runs.
