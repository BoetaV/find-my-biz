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

For frontend work with instant reload, run `docker compose stop web`, then `npm ci` and
`npm run dev` in `frontend/`.

## Production notes

- Set `ENVIRONMENT=production`, `ALLOWED_ORIGINS`, `SITE_URL` and a strong `POSTGRES_PASSWORD`.
- Build the API image with the `prod` target.
- Keep the API private, behind the web server. Rate limits trust the forwarded client address.
- Create the first admin with `make admin`.
