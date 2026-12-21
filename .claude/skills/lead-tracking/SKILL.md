---
name: lead-tracking
description: Track customer leads and business prospects, starting in the Eastern Cape, South Africa. Use for lead or prospect pipelines, attribution, follow-ups, sourcing businesses, area rollout, or lead dashboards and reports.
---

# Lead Tracking – Eastern Cape first

Two separate pipelines. Never store them in the same table.

## A. Customer leads (for the businesses)
`new → contacted → quoted → booked → completed`, or `lost` with a reason: price, no reply, too far, not available, spam.

- Sources: `search | booking_form | whatsapp | call | facebook | instagram | referral | qr`
- Create a lead from a booking form automatically. A WhatsApp tap logs a `ClickEvent`; it becomes a lead when the owner confirms it.
- Match on business + phone within 30 days, so repeat contact updates the same lead.
- Attribution: last campaign code within 7 days; otherwise source, otherwise `direct`. Keep the raw events so the rule can change.
- Remind the owner after 1 working hour, escalate on the dashboard at 24 hours.

## B. Business prospects (for us)
`identified → contacted → interested → demo → signed up → live → paying`, or `not_now | declined | do_not_contact`

Fields: business name, trade, town, contact, **source and date found**, consent status, owner of the follow-up, next action date, notes. Every open prospect has a next action date.

**Priority score (0–100)**
| Factor | Points |
|---|---|
| Trade is short in that town, or searches return nothing | 30 |
| In the current pilot area | 25 |
| Active (recent posts, reviews or jobs) | 20 |
| No website or online booking | 15 |
| Came by referral | 10 |

## Finding prospects lawfully
Good sources: referrals, walk-ins, hardware stores and suppliers, business chambers, local SMME support offices, trade bodies, signage and vehicle branding, owners who sign up themselves.

- POPIA protects businesses as well as people. Do not scrape Facebook, WhatsApp groups or directories, and do not buy lists.
- Google Places terms restrict storing its data. Check current terms before using it.
- Do not send promotional WhatsApp, SMS, email or automated calls without consent. A request for consent may be made once; if refused or ignored, do not ask again. Prefer visits, referrals and inbound sign-ups.
- Check current National Consumer Commission direct-marketing and opt-out registry rules before any outreach campaign.
- `do_not_contact` is permanent. Check it before every message and import.
- Delete prospects with no engagement after 12 months.

## Eastern Cape rollout
| Wave | Area |
|---|---|
| 1 (pilot) | Nelson Mandela Bay: Gqeberha, Kariega, Despatch |
| 2 | Buffalo City: East London, Mdantsane, Qonce, Bhisho |
| 3 | Sarah Baartman: Jeffreys Bay, Humansdorp, Makhanda, Graaff-Reinet |
| 4 | OR Tambo and Amathole: Mthatha, Port St Johns, Butterworth |
| 5 | Chris Hani, Joe Gqabi, Alfred Nzo: Komani, Aliwal North, Matatiele, Mbizana |

Seed `Place` from an official source, with old and new names as aliases.

**Open the next wave when** the current one has at least 5 active businesses in each of 6 core trades (plumber, electrician, builder, painter, general maintenance, cleaner), a median reply time under 4 hours, and bookings growing for 2 months. These are starting targets; adjust them with real data.

## Dashboard
- **Owner:** new leads, awaiting reply, bookings, results by source, reply time
- **Admin:** prospects by stage and town, follow-ups due today, coverage grid (trade × town), searches with no results, cost per booking by campaign

Show counts beside every percentage, and hide rates based on fewer than 20 records.
