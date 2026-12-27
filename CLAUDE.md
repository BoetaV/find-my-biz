# CLAUDE.md – Khangela

Booking and promotion platform for small local service businesses. Launch market: **Eastern Cape, South Africa**.

## What we are building

1. **Find** – community members search by trade and area (no login needed).
2. **Book** – they request an appointment online, or tap through to WhatsApp.
3. **Promote** – we run weekly/monthly social ads for each business. Every ad links to its booking page or WhatsApp.
4. **Prove** – every click, enquiry and booking is tracked, so each business sees what its ads produced.

Success metric: **confirmed bookings per business per month**. When features compete, pick the one that moves this.

### Users
| Role | Can do |
|---|---|
| Visitor / customer | Search, view profiles, book, WhatsApp, review a completed job |
| Business owner | Edit own profile, services, hours and photos; manage bookings and leads; see ad results |
| Admin (us) | Approve and verify businesses, run campaigns, manage prospects, billing, moderation |

### Trade categories (seed data; admin can edit)
- **Building & repairs:** plumbers, electricians, builders, painters, carpenters, roofers, waterproofing, tilers, plasterers, pavers, ceilings & drywall, glaziers, welders, general maintenance
- **Power, water & security:** solar & inverters, boreholes & tanks, gas installers, gates & garage doors, CCTV & alarms, locksmiths
- **Home & garden:** cleaners, garden services, tree felling, pest control, pools, carpet & upholstery cleaning, rubble removal, movers
- **Appliances & tech:** appliance repair, aircon & refrigeration, cellphone & computer repair, DStv & satellite, internet installers
- **Vehicles:** mobile mechanics, auto electricians, panel beaters, car wash, tyres, towing
- **Personal & events:** hairdressers, barbers, nails & beauty, caterers, bakers, photographers, DJs, tents & décor, dressmakers, tutors, driving schools

## Tech stack

| Layer | Use |
|---|---|
| Backend | Python 3.12+, FastAPI, SQLAlchemy 2.x (async, typed `Mapped[]`), Alembic, Pydantic v2 |
| Database | PostgreSQL 16+ (`btree_gist`, `pg_trgm`) |
| Frontend | Next.js 16+ App Router, TypeScript strict, Tailwind CSS, shadcn/ui, React Hook Form + Zod |
| Jobs | Separate worker container, jobs table in Postgres. Add Redis only when needed |
| Infra | Docker Compose, GitHub Actions |
| Tests | pytest + httpx, Vitest, Playwright |

Use current stable versions, pin them in lockfiles and apply Next.js security releases promptly. Ask before adding any service or major dependency.

## Structure

```
backend/
  app/
    api/v1/        # thin routers: validate, call service, return schema
    services/      # business logic
    models/        # SQLAlchemy
    schemas/       # Pydantic
    integrations/  # whatsapp, meta, email, payments, storage (behind interfaces)
    jobs/          # reminders, reports, campaign expiry
    core/          # config, security, db
  alembic/
  tests/
frontend/
  app/[locale]/(public)/    # home, search, /[trade]/[town], /b/[slug]
  app/[locale]/(business)/  # owner dashboard
  app/[locale]/(admin)/     # approvals, campaigns, prospects
  messages/        # texts: en, xh, af, and trade names
  content/         # privacy notice and terms
  components/ui/   # shadcn
  components/      # our components
  lib/api/         # client generated from OpenAPI
docker-compose.yml
.env.example
```

## Commands

Keep this list accurate. On Windows run them in Git Bash or WSL, with `make` installed. Site: http://localhost:3100, API: http://localhost:8100/docs.

```
make up          # start everything
make migrate     # alembic upgrade head
make revision m="message"
make seed        # trades and their jobs, Eastern Cape places, demo businesses and their password
make admin       # create an admin account
make test        # backend + frontend unit and API tests
make e2e         # browser tests against the running stack
make lint        # ruff, mypy, eslint, tsc
make emails      # show the latest booking emails (development)
make api-client  # regenerate frontend client from OpenAPI
make demo        # Ivan's business on a temporary public address, to show it (docs/demo.md)
make demo-stop   # take that address away
make demo-clear  # remove the bookings, leads and clicks of the demo business
make translations # write the texts to spreadsheets for a fluent speaker to check
docker compose exec -T api python -m app.add_prospects  # put the businesses we want to invite on the private admin list
```

## Core data model

- `User` – role, phone (E.164), email
- `Business` – slug, status (`draft|pending|active|suspended`), WhatsApp number, plan
- `Trade`, `TradeService` (one job in the list of a trade), `Place` (province > district/metro > town > suburb), `BusinessTrade`, `ServiceArea`
- `Service` – what one business offers: a listed job or its own words, duration, price type (`fixed|from|quote`), whether the price is per hour, call-out fee, picture, and whether it stands large at the top
- `Photo` – kind `work|logo|flyer|service`. Only `work` shows as photos of their work
- `Verification` – type, registration number, document, expiry, checked by
- `AvailabilityRule`, `TimeOff`
- `Booking` – customer details, time range, status, source, campaign
- `Lead` – a **customer** enquiry for a business
- `Prospect` – a **business** we want to sign up. Never mix with `Lead`
- `Campaign` – one ad, post or link of the owner: business, channel, text, photo, dates, budget, status, short code
- `CampaignFigures` – spend, reach and link clicks of one ad in one month
- `Report` – one business and month: what worked, what changes next, when published
- `ClickEvent` – append-only: business, campaign, type (`view|whatsapp|call|book`), timestamp
- `Consent` – person, channel, purpose, wording shown, granted/withdrawn timestamps
- `WhatsappMessage` – one automatic message about a booking, and whether it arrived
- `Subscription` – plan, price and monthly ad money of one business, next invoice day, saved card
- `Invoice` – numbered bill for one month: plan and ad money apart, due after 7 days
- `Payment` – every amount that arrived, once, also when it does not fit an invoice
- `AdMoney` – append-only: money paid in for ads, and corrections by an admin
- `Review` – one per completed booking: rating, text, answer, report, why it is hidden
- `AuditLog`

## Rules that must not be broken

**Trades and services**
- A business has one main trade, locked after approval. A second trade counts only after an admin approves it. `business_trades` holds only trades that count: change it only through the business service.
- Every trade has a list of jobs in `backend/app/service_lists.json`. Owners tick what they do and set their own price. An owner may type a job that is not in the list; an admin can add it to the list from the overview.
- The seed adds missing jobs and never renames or removes one. A new or changed name also goes in `frontend/messages/services.json`.
- A price per hour always says so, and never counts as the "from" price of a business in search.
- A picture of a service shows what it is about. Never show it, a logo or a price list as a photo of their work, and never use one in an ad.
- One service can stand large at the top of the page. It needs a picture.
- General maintenance is for small jobs. Never put electrical or gas work in its list: that needs a registered person.
- Search by job is a filter (`?service=`) on the trade and town page, and is not indexed.
- An owner chooses the towns or suburbs they work in, or a whole metro, district or province. A search in a town shows those who chose that town first, then those who cover the area around it. Customers choose a province, then a town or suburb.
- `/services` ("Find a service") is browsing by town: the customer chooses a town on the right (first on a phone), sees in the middle only the trades with live businesses there and how many, and each opens `/[trade]/[town]`.
- Customers can ask for "Something else" with a description, unless the owner turned it off. It holds one hour and is always by quote.

**Bookings**
- Prevent double booking in the database: a Postgres exclusion constraint on business + lane + `tstzrange` for blocking statuses. An application check alone is not enough.
- An owner sets how many bookings can run at the same time (chairs, teams; default 1). Each booking gets a lane, and requests for one business are handled one at a time.
- Status flow: `requested → confirmed → completed`, or `declined | cancelled | no_show`. Change status only through the booking service, and log each change.
- A customer can book with name and phone only. No account required.
- A request holds its time until the owner answers. Customers book at least 2 hours and at most 60 days ahead, with at most 3 open requests per phone number per business.
- A booking keeps the service name and price the customer saw. Customers view and cancel through a private link: never log it or send it to anyone else.
- Emails go through the `jobs` table, in the same transaction as the change. The worker sends them.
- Store UTC, display `Africa/Johannesburg`.

**Data**
- Money is integer cents in ZAR, displayed as `R1 250.00`. Never floats.
- Phones are stored as E.164 (`+27…`). Accept `082…` input and normalise it.
- Places use official names plus an `aliases` list, so old and new names both work in search (Gqeberha/Port Elizabeth, Kariega/Uitenhage, Makhanda/Grahamstown). Check current gazetted names when seeding (last checked December 2026; sources and disputed names are noted in `backend/app/seed_data.py`).
- Every schema change has an Alembic migration.

**Tenancy and security**
- Every owner query is scoped by `business_id` from the session, never from the request body. Test that Business A cannot read Business B.
- httpOnly secure cookies, rate limits on login, booking and click endpoints, validated image uploads.
- No secrets in code. Never log full phone numbers or tokens.
- Password reset: the emailed link works once, for one hour, and only the newest one. Store only the hash of its token, give the same answer for every address, and log out all devices after a change. The live site needs SMTP for this.

**Trust**
- A business is public only while `active`. Admins approve, send back, suspend and restore through the business service, which logs each change. The name is locked after approval.
- A verified badge needs an expiry date, disappears when it passes, and is lost if the owner changes the number.
- Show a "Verified" badge only for something an admin checked, and say what was checked.
- Electricians, gas installers, plumbers and home builders have registration schemes. Capture the number, check it against the official register, and track expiry.
- Reviews come only from completed bookings. Never invent reviews, ratings, customer counts or results, including in ads. Demo data must be visibly marked as demo.
- A customer reviews through their private booking link, within 90 days. The public sees the first name only. Owners cannot review themselves.
- A review is public at once. Owners can answer and report it, never hide it. Only an admin hides one, for abuse, personal details or a job that was not real, never for a low rating.
- When a customer changes a review, the answer and report on the old text go away. We ask for a review once, by email.
- An average is always shown with the number of reviews.

**Privacy (POPIA)**
- A business we found online goes on the private prospect list (`python -m app.add_prospects`, from `backend/private/prospects.json`, never committed). It gets a public page only when its owner signs up. Public information is still personal information under POPIA, and a company is protected too.
- "Do not contact" on a prospect is permanent, and its number cannot be added again. The worker deletes prospects that showed no interest for 12 months.
- Collect the minimum, state the purpose at collection, support access, correction and deletion.
- Marketing by WhatsApp, SMS, email or call needs recorded opt-in consent. A pre-ticked box or "reply STOP" is not consent.
- Booking messages (confirmation, reminder) are separate from marketing. Never add promotion to them.
- Have a South African legal adviser review the privacy notice, consent wording and terms before launch: `docs/legal-review.md`. The texts are in `frontend/content/`. They describe what the code does: when you change what we store, share, delete or charge, change them too, and never promise what the code does not do.
- Facts about the company go in `frontend/lib/company.ts`. Set `LEGAL_REVIEWED` only after the adviser has approved the texts.
- Bookings and leads are not deleted yet. Decide the period, build it, then fill in `bookingsKept`.

## WhatsApp and ad links

- **Phase 1:** `https://wa.me/<number>?text=<message>` links to the owner's own WhatsApp Business app. No API cost.
- Our posts use a tracked link: `/w/{slug}?c={code}` logs the click, then redirects to WhatsApp. `/b/{slug}?c={code}` opens the booking page.
- **The owner's own links** (`services/links.py`): one each for Facebook, WhatsApp and a QR code, on `/dashboard/links`. They are campaigns of kind `link`, so clicks, leads and bookings count the same way. They have no approval, dates or money, and stay out of the lists of ads. Their codes never change, because they are printed and shared.
- Facebook's own "Book now" button does not take our link (December 2026). Owners use "Contact us" or "Learn more".
- A shared link shows a picture made from the logo and the first service (`share_image.py`).
- After a booking request, the customer can also send it to the owner on WhatsApp with one tap. That works without Meta's API.
- Build the redirect target from the database only, never from a URL parameter.
- Meta's native click-to-WhatsApp ads skip our link, so put the reference in the pre-filled text: `Hi, I'd like to book. Ref: {code}`.
- A click is **not** a booking. We cannot see chats in the owner's app, so the owner marks the lead's outcome. Label clicks, leads and bookings separately in reports.
- **Automatic booking messages** (answer and reminder) go through Meta's WhatsApp Cloud API. They are off until `WHATSAPP_NUMBER_ID` is set. Setup and message texts: `docs/whatsapp-templates.md`.
- They go only to customers who ticked the box for that booking, and stop when the customer taps stop or replies STOP. Demo businesses send none.
- Each message is sent at most once. Try again only when Meta was certainly busy or not reached, never after an unclear answer. The owner is told when a message may not have arrived.
- Meta charges per message and changes its rates. `WHATSAPP_MONTHLY_LIMIT` stops sending until the next month: check the price before raising it.
- An ad gets credit for a booking or lead for 7 days after its last click (a cookie that holds only the ad's code). A code counts only for its own business.
- Link previews, robots, admins and the owner's own visits are not counted. Over the click limit we stop counting, but the link keeps working.
- A repeat contact within 30 days updates the same lead, unless that job is done. While a lead has an open booking, the booking decides its status.
- "Confirmed bookings" in reports come only from bookings on Khangela. A lead the owner marks as booked counts as a lead.
- Owners pay for their ads, so they see what each ad cost and the cost per booking.
- An ad or post runs only after the owner approves its text, photo, dates and budget in their dashboard. The approval is logged word for word, and any edit cancels it. Once it runs it cannot be edited: make a new one with its own code.
- Enter spend, reach and link clicks per month (`CampaignFigures`). Never add up the reach of several ads: the same people see them.
- A monthly report is published once its month is over. Its numbers always come from the records, and "cost per booking" counts only bookings from paid ads.
- Run ads manually in Meta Ads Manager at first. Build Marketing API integration only when volume justifies it.

## Money

- Plans: Free R0, Promote R349 a month (1 ad a month), Grow R999 a month (1 ad and 2 posts a week). Month to month. Prices live in `PLANS` in `backend/app/models/billing.py`; a subscription keeps the price it started with.
- Ad money is billed apart from the plan and paid in advance: at least R300 a month on Promote and R800 on Grow. An ad can only be sent out when its whole budget is already paid in and free. Unspent money stays the business's, and comes free once the figures of the ad's last month are in.
- Invoices are due after 7 days. While one is overdue, no new ads go out, but the page, bookings and leads keep working. 30 days after the due date the plan ends and the invoice is cancelled.
- A payment that comes in late starts a new month on that day.
- Cancelling stops an unpaid month at once, and a paid month at its end.
- Every billing change first locks the business. Only the billing services change invoices, payments and ad money, and each change is logged.
- PayFast: trust a payment message only after its signature, merchant, amount and PayFast's own server confirm it. The browser coming back to our page proves nothing. The same payment can be announced many times and counts once.
- A saved card needs the owner's own tick, is charged two days after the invoice, and at most once per invoice. If no answer comes back, an admin looks it up: never charge again by code. Never log the card token or send it to the browser.
- Money that does not fit (wrong amount, second payment, cancelled invoice) is kept and shown to an admin. Refunds are made by hand in PayFast or at the bank, then noted here.
- No VAT until registered. Do not call the document a tax invoice before that.

## Frontend standards

- The look comes from `brand/Khangela logo and landing page.html`: blue hero, navy and orange bands, Bricolage Grotesque headings, Instrument Sans text. Its colours are the tokens in `frontend/app/globals.css`. Where its words differ from this file (prices, extras, photo limits), this file wins.
- Orange with navy text (`highlight`) is the customer's next step: Search, Book, Send request. Blue is for everything else, green outline only for WhatsApp.
- Mobile first at 360px on slow, costly data. Public pages: LCP under 2.5s on 4G, compressed images, minimal JavaScript.
- Server Components by default; `"use client"` only for interaction.
- Business profile: **Book** and **WhatsApp** buttons always visible on mobile. Order: logo or name, trade, areas and buttons beside the large service, then services with pictures, other services, work photos, price list, hours, areas, checks and reviews. It must also look right without a logo or pictures.
- A page marked `.page-wide` sets its own margins inside the public layout.
- Booking takes 4 steps or fewer: service, time, details, confirm.
- SEO: server-rendered `/[trade]/[town]` pages, `LocalBusiness` structured data, sitemap, and Open Graph images for Facebook and WhatsApp previews. Do not index pages with no businesses.
- WCAG 2.2 AA. Plain English, with strings in translation files.

**Languages**
- Public pages are in English (no prefix), isiXhosa (`/xh`) and Afrikaans (`/af`). The dashboard, admin pages, emails and WhatsApp messages are in English only.
- A language is live only when `checked` is true in `frontend/lib/languages.ts`. Set it only after a fluent speaker has read every text: `docs/translations.md`. Never publish a machine translation unchecked. `PREVIEW_LANGUAGES=true` shows drafts, marked and not indexed: never set it on the live site.
- Changing an English public text means changing it in both other languages, and having them checked again.
- Public pages link with `Link` from `@/lib/navigation`, and write dates with `lib/dates`, because many phones do not know isiXhosa month names. Dashboard and admin pages use `next/link`.
- A sentence of the API that customers can see needs an entry in `lib/api-message.ts`.

## Demo

- `make demo` uses a Cloudflare quick tunnel. It is only for showing the site, never for going live: the address is random and changes every time.
- `backend/app/demo.py` adds Ivan's business through the normal sign-up and approval. It refuses to run in production. His pictures are in `backend/private/demo/ivan/`, never committed. The towns and hours are samples until he gives his own.
- While the tunnel runs, the demo accounts can be reached from the internet, so they get a random password in `.env`. Temporary addresses are never indexed.
- Never fill the demo with invented clicks, leads, bookings or reviews. Make real ones on a phone.

## Clients

Potential clients, decisions, messages and materials are in `backend/private/client-hub.md`, never committed. Read it before any discussion about a client, ad or pitch, and update it afterwards.

## Skills

Project skills live in `.claude/skills/`. Read the matching one before starting:

| Skill | Use for |
|---|---|
| `frontend-ui` | Any page, component or styling work |
| `social-marketing` | Ads, captions, campaign planning, ad reports |
| `business-growth` | Pricing, onboarding, sales, retention, roadmap choices |
| `lead-tracking` | Lead/prospect pipelines, attribution, Eastern Cape rollout |

## Build phases

Finish and demo one phase before starting the next.

1. **Foundation** – Docker, database, auth and roles, seed data, CI
2. **Directory** – business signup, admin approval, profiles, search, SEO pages
3. **Booking** – services, availability, booking flow, owner dashboard, email notifications
4. **Leads and tracking** – tracked links, lead inbox, campaign codes, prospect pipeline
5. **Promotion** – campaign manager, ad calendar, monthly report per business
6. **Money** – subscriptions through a South African payment gateway, invoices
7. **Growth** – reviews, WhatsApp API reminders, isiXhosa and Afrikaans, more provinces

**Not now:** native mobile apps, in-app chat, holding customer payments for jobs, AI features, microservices.

## How to work

- Restate the task in a line or two, then build. Ask only when a wrong guess is costly.
- Work in small vertical slices: migration, API, UI, test.
- Write tests for booking conflicts, tenancy, permissions, tracking and money.
- Before saying "done", run `make lint` and `make test` and report the real result.
- Do not edit applied migrations, delete data, or deploy without approval.
- Commits: `feat:`, `fix:`, `chore:`. One concern per commit.
- Update this file when a command, rule or decision changes.

## Open decisions (owner to fill in)

- [x] App name: Khangela (taken from `brand/`)
- [ ] Domain
- [ ] Pilot area (default in use: Nelson Mandela Bay – Gqeberha, Kariega, Despatch)
- [x] Plans and prices: see Money. Ad spend is billed separately and in advance
- [x] Payment gateway: PayFast, with bank transfer beside it
- [ ] Ask an accountant: VAT, and whether ad money counts as our turnover
- [ ] Hosting
- [ ] Company facts, and how long we keep bookings: `docs/legal-review.md`
- [ ] Whether to connect to Biz-Assist for quotes and invoices, or stay standalone
