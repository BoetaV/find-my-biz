# Showing Khangela to Ivan

One command puts his page on the internet for as long as you need it, so it opens on his phone.
Everything he sees is real: the page, the bookings, the WhatsApp chats and the numbers.

## Before the meeting

Needs Docker Desktop running, and Git Bash. Do this the day before, because the first time takes a
few minutes.

1. In `.env`, set `DEMO_WHATSAPP`. **For a rehearsal use your own number**, or your test messages go
   to Ivan. The number is only read the first time. After that, change it in the dashboard under
   Edit profile.
2. Run `make demo`, or `bash scripts/demo.sh start`. It prints the address, the login and the
   password.
3. Open the address on your phone with Wi-Fi off, to be sure it works outside your network.
4. Rehearse once. Then run `make demo-clear`, so he starts at zero, and put his own number in
   Edit profile.

The address changes every time you run `make demo`. Do not print the QR code or put the links on
his Facebook page yet: they stop working when you stop the demo.

Keep the computer on, awake and online. A phone hotspot is enough.

## What to show, in about 10 minutes

1. **His page.** Open it on his phone. His logo, his pictures, his prices.
2. **Facebook and WhatsApp.** In the dashboard open "Your links and QR code". Send him the WhatsApp
   link. He sees his logo above it. For Facebook, paste the Facebook link in a new post and look at
   the preview. You do not have to post it.
3. **A booking.** Let him open the Facebook or WhatsApp link and book an aircon service himself, with
   his own phone. Afterwards he can also tap WhatsApp to send the request to the business.
4. **The answer.** On the dashboard the request waits under Bookings. Confirm it. His booking page
   now says "Booking confirmed".
5. **A WhatsApp lead.** Tap WhatsApp on the page. The message is ready, with a "Ref:" in it. Under
   Leads, add that customer with the reference. The lead now shows the link it came from.
6. **The numbers.** Go back to the dashboard: page views, WhatsApp taps, booking forms opened, leads
   and confirmed bookings, for each link. These are the taps you made just now, nothing invented.

Log out of the dashboard on the phone you use as the customer. Visits by the owner do not count.

**Fix together, in Edit profile:** the towns and hours are samples. Ask for his registration for
work with refrigerant gas, and for photos of his own jobs.

## Be honest about

- We cannot promise jobs. He is in a slow phase, so say it plainly: this shows him what each link
  brings in, also when it is little.
- A WhatsApp tap is not a lead. We cannot see his chats, so he adds the people who write to him.
- Khangela sends no WhatsApp messages by itself yet. See below.

## Automatic WhatsApp messages

Taps, chats and the ready-made messages work now, without Meta. Khangela can also send the customer
the answer and a reminder by itself. That is built and tested, but it stays off until Meta knows us:

- Meta gives a free test number that can send to 5 numbers you add yourself.
- The message templates hold a fixed web address, and Meta checks each template. A demo address
  changes every time, so do this once Khangela has its own domain.

The steps are in [whatsapp-templates.md](whatsapp-templates.md).

## After the meeting

- `make demo-stop` takes the public address away. The site still runs on your own computer.
- `make demo-clear` removes the bookings, leads and clicks of the demo business. It cannot be undone.
- Delete his booking details if he used his real number, with `make demo-clear`.

## Before he can really use it

A domain and hosting, the company facts and the legal review (`docs/legal-review.md`), email
(`SMTP_HOST`), and his own account in place of `ivan@demo.example`.
