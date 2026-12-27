# Khangela

Find, book and promote small local service businesses in the Eastern Cape.
Product rules, data model and build phases are in [CLAUDE.md](CLAUDE.md).

## Start

Needs Docker, Node 22 and `make`. On Windows use Git Bash or WSL.

```
cp .env.example .env
make up migrate seed
```

- Site: http://localhost:3100
- API docs: http://localhost:8100/docs
- Demo logins: `admin@demo.example`, `owner1@demo.example`; the password is
  `SEED_DEMO_PASSWORD` in `.env`

Without `SMTP_HOST` no email is sent: booking emails are written to files, and `make emails`
shows the latest ones. The `worker` container sends them, and the reminders.

The public pages also have isiXhosa (`/xh`) and Afrikaans (`/af`) drafts. They show only with
`PREVIEW_LANGUAGES=true`; see [docs/translations.md](docs/translations.md).

For frontend work with instant reload, run `docker compose stop web`, then `npm ci` and
`npm run dev` in `frontend/`.

Browser tests create a few accounts, and sign-ups are limited to 10 per address in 15 minutes, so
`make e2e` can run once or so in that time. "Too many attempts" in a failed test means that limit.

To run backend tests faster, give each part its own database, for example
`TEST_DATABASE_NAME=khangela_test_a pytest tests/test_auth.py`.

## Show it to someone

`make demo` adds Ivan's business and gives it a temporary public address that works on any phone.
The steps, and what to show, are in [docs/demo.md](docs/demo.md).

## Production notes

- Set `ENVIRONMENT=production`, `ALLOWED_ORIGINS`, `SITE_URL` and a strong `POSTGRES_PASSWORD`.
- Build the API image with the `prod` target.
- Online payment needs a PayFast account with a passphrase. Set `PAYFAST_MERCHANT_ID`,
  `PAYFAST_MERCHANT_KEY`, `PAYFAST_PASSPHRASE` and `PAYFAST_SANDBOX=false`, and ask PayFast to
  allow tokenization (saved cards). PayFast must be able to reach
  `SITE_URL/api/v1/payments/payfast`. The API refuses to start in production with test payments on.
- Set `SELLER_NAME`, `SELLER_DETAILS` and `BANK_DETAILS`: they stand on every invoice.
- Set `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` and `EMAIL_FROM`. The worker refuses to start
  in production without a mail server.
- Back up two things: the Postgres database and the `media` volume, which holds owner photos.
- Keep the API private, behind the web server. Rate limits trust the forwarded client address.
- Create the first admin with `make admin`.
