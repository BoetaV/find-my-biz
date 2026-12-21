# Legal review

For the South African legal adviser who checks Khangela's privacy notice and terms before launch.

Khangela lists small service businesses in the Eastern Cape. Customers request bookings for free and
without an account. Businesses list for free, and can pay us each month to run Facebook and Instagram
ads. We never handle payments for the jobs themselves.

The drafts were written by an AI from what the software does. No lawyer has read them. They are at
`/privacy`, `/terms` and `/contact` on the site, and in `frontend/content/` as text.

## Questions for the adviser

**Privacy**
1. Does the notice cover everything in POPIA section 18(1)?
2. How long may we keep bookings and enquiries? **The software does not delete them yet.** We propose
   removing names and contact details after 24 months.
3. After a customer sends a booking, is the business a responsible party of its own, as we say?
4. Are the grounds for sending information abroad (section 72) enough for our hosting, email and Meta?
5. We keep the number of a business that asked us not to contact it, so that we never do. Is that in
   order, and is our list of businesses to invite?
6. Do we need a PAIA manual, and must the Information Officer be registered before launch?
7. Are the consent sentence for WhatsApp messages and the line about our terms at sign-up good enough?
   The date an account was created is stored, but not which version of the terms it saw.

**Terms**
1. Is the limit on our responsibility allowed under the Consumer Protection Act, and is it shown
   clearly enough?
2. Which paying businesses are consumers under the Consumer Protection Act and the Electronic
   Communications and Transactions Act? Is the sentence about cancelling within seven days right?
3. Does the site show everything that section 43 of that Act asks for?
4. Money for ads is paid to us in advance and spent at Meta. Are there rules for holding it?
5. Is five years right for invoices and payments?
6. We promise 30 days' notice of changes. Is that enough?

## Facts to fill in

In `frontend/lib/company.ts`. Each empty one shows as a marked gap on the pages.

| Fact | Note |
|---|---|
| Legal name and status | For a company also its registration number and directors |
| Street address | Also the address where legal documents can be delivered |
| Phone, WhatsApp, email | WhatsApp as `+27…` |
| Information Officer | By default the head of the business |
| Hosting and email companies | With the country where the data is stored |
| How long we keep bookings, and technical logs | First decide, then build it, then write it down |

## After approval

1. Put the corrections in `frontend/content/privacy.ts` and `terms.ts`.
2. Set `LEGAL_DATE` to the date of approval and `LEGAL_REVIEWED` to `true` in `frontend/lib/company.ts`.
   A test refuses this while a fact is missing.
3. Rebuild the site. The draft notices go away and search engines may show the pages.
4. Have the approved texts translated by a person. Until then they say that they are in English only.

## Sources used

Read on 21 December 2026. The first two sites are copies by private publishers, not the Gazette.

- POPIA sections [14](https://popia.co.za/section-14-retention-and-restriction-of-records/),
  [18](https://popia.co.za/section-18-notification-to-data-subject-when-collecting-personal-information/)
  and [72](https://popia.co.za/section-72-transfers-of-personal-information-outside-republic/)
- Electronic Communications and Transactions Act sections
  [42](https://www.acts.co.za/electronic-communications-and-transactions-act-2002/42__scope_of_application),
  [43](https://www.acts.co.za/electronic-communications-and-transactions-act-2002/43__information_to_be_provided)
  and [44](https://www.acts.co.za/electronic-communications-and-transactions-act-2002/44__cooling_off_period)
- [Changes to the POPIA regulations, April 2025](https://insightplus.bakermckenzie.com/bm/data-technology/south-africa-amendments-to-the-popia-regulations-key-changes-you-need-to-know):
  free objections and deletions, and an answer within 30 days
- [Information Regulator, contact details](https://inforegulator.org.za/contact-us/)

Not looked up: the Consumer Protection Act and the tax rule of five years.
