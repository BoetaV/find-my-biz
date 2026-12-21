---
name: frontend-ui
description: Design and build pages and components for the local services platform with Next.js, Tailwind and shadcn/ui. Use for any UI, layout, styling, form, landing page or accessibility work.
---

# Frontend UI

## Design direction
The user has a burst pipe, a cheap Android phone and little data. The page must feel **local, trustworthy and quick**, not like a software startup.

- Lead with search: "What do you need?" + "Where are you?"
- Use real photos of the business's own work. No stock photos presented as their work.
- Define colour, type, radius and spacing once as CSS variables in the Tailwind theme. No hard-coded hex values in components.
- Follow `brand/Khangela logo and landing page.html`. Orange (`highlight`) for the customer's next step such as **Book**, blue for the rest. Reserve green for WhatsApp.
- Avoid the default look: purple gradients, glass cards, three identical icon boxes, emoji as icons.

## Key screens
**Business card:** photo, name, trade, town, what is verified, rating with review count (hide if none), "from" price or "Quote", Book, WhatsApp.

**Business profile, in order:** name + trade + area → Book / WhatsApp → services and prices → work photos → verification details → hours and areas served → reviews.

**Booking:** service → time → name, phone, suburb, problem (optional photo) → confirm. Say clearly whether the time is *requested* or *confirmed*.

**Owner dashboard:** today's bookings, new leads needing a reply, this month's views / WhatsApp taps / bookings. Must be usable one-handed on a phone.

## Build rules
- Start with shadcn/ui; extend with variants rather than copying components.
- Server Components first. Use `next/image` with correct `sizes`.
- Forms: React Hook Form + Zod, label above field, `inputMode="tel"` for phones, error beside the field, keep entered data after an error.
- Every data view needs loading, empty, error and success states. Empty states offer a next step, e.g. "No plumbers in Despatch yet. See Kariega."
- Touch targets at least 44px, visible focus, contrast AA, full keyboard use.
- Button text says what happens: "Request booking", not "Submit".

## Before finishing
- [ ] Checked at 360px, 768px and 1280px
- [ ] No horizontal scroll, no layout shift
- [ ] Long business names and missing photos handled
- [ ] Keyboard and screen reader labels work
- [ ] Link preview looks right when shared on WhatsApp and Facebook
