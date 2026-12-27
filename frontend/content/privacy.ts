import type { Section } from "@/content/types";
import { fact } from "@/lib/company";

// Describes what the code really does. When you change what we store, share or delete, change this
// too. The periods are compared with the backend in tests/legal.test.ts.
export const privacy: Section[] = [
  {
    id: "who",
    heading: "Who we are",
    body: [
      `Khangela is run by ${fact("legalName")} (${fact("legalStatus")}), ${fact("address")}. We are the responsible party for the personal information described here, under the Protection of Personal Information Act (POPIA).`,
      `Our Information Officer is ${fact("informationOfficer")}. Write to ${fact("email")} or call ${fact("phone")}.`,
    ],
  },
  {
    id: "short",
    heading: "The short version",
    body: [
      [
        "You can search without telling us who you are.",
        "When you book, we give your details to the business you chose, so that it can answer you and do the job.",
        "We do not sell your details, and we do not send you marketing unless you agreed to it.",
        "You can ask us at any time what we have about you, and ask us to correct or delete it.",
      ],
    ],
  },
  {
    id: "customers",
    heading: "When you book or ask a business something",
    body: [
      "We ask for your name, cellphone number, suburb or town, and the service and time you want. The business cannot answer you without these, so we cannot send a request if you leave them out.",
      "You may also describe the problem and give an email address. These are optional, except that we need a description when you choose “Something else” instead of a service from the list. Without an email address you get no emails from us, and you see the answer on your private booking page.",
      "We use this to:",
      [
        "send your request to the business and show you its answer",
        "email you about this booking and remind you of it, if you gave an address",
        "send you WhatsApp messages about this booking, only where we offer that and you ticked the box. Reply STOP to end them",
        "ask you once, by email, how the job went",
        "prevent double bookings and false requests",
        "show the business how many bookings its page and its ads brought in",
      ],
      "Your booking page has a private link. Anyone who has the link can see the booking and cancel it, so do not share it.",
      "If you contact a business on WhatsApp or by phone, we do not see your messages or calls. The business may write down your name, number and what you need on Khangela, to keep track of its enquiries. We then got that information from the business and not from you.",
    ],
  },
  {
    id: "reviews",
    heading: "When you write a review",
    body: [
      "Only customers with a completed booking can write a review, within 90 days. The public sees your first name, your rating, your words, and the answer of the business. Please leave out phone numbers, addresses and other people's names.",
    ],
  },
  {
    id: "businesses",
    heading: "When you list your business",
    body: [
      "We ask for your name, email address, cellphone number and a password. We need these to run your account. We store the password only in a scrambled form that we cannot read. If you forget it, we email you a link to choose a new one.",
      "Your page shows what you add to it: the business name, description, trades, services, prices, logo, price list, pictures, photos, opening hours and the areas you serve. The WhatsApp number is used for the button on your page. If you give a registration number, we check it against the official register and record who checked it, when, and when it expires.",
      "If you take a paid plan, we also keep your invoices, payments and advertising money. Card details go to PayFast and never to us. If you agree to pay automatically, PayFast gives us a code that lets us charge that card for your invoices. You can remove it on your billing page.",
      "We keep a record of important steps, such as approving a page, an ad or a payment, and who took them.",
    ],
  },
  {
    id: "prospects",
    heading: "When we want to invite your business",
    body: [
      "We keep a small list of businesses we would like to invite: the business name, trade, town, contact person, phone number, where and when we found it, and whether you agreed to hear from us. We find them through referrals, visits, suppliers, business organisations, signs in public, and the website, social media page or adverts of the business itself.",
      "If you show no interest, we delete this after 12 months. If you ask us not to contact you, we keep only the business name, trade, town, phone number, and where and when we found it. We keep that for one reason: to make sure that we never contact you again.",
    ],
  },
  {
    id: "technical",
    heading: "Cookies and technical information",
    body: [
      "We use two cookies, and no others:",
      [
        "one that keeps a business owner logged in, for up to 14 days",
        "one that remembers which of our ads you tapped, for 7 days. It holds only the code of the ad, and nothing about you",
      ],
      "We count page views and taps on Book and WhatsApp for each business, without recording who you are. We use no analytics or advertising trackers of other companies.",
      `To stop abuse we count attempts for each internet address and phone number for a short time, in a scrambled form. Our servers may also keep technical logs with internet addresses. We keep those for ${fact("logsKept")}.`,
    ],
  },
  {
    id: "sharing",
    heading: "Who else gets your information",
    body: [
      [
        "The business you book with or write to. It is responsible for what it does with your details, and our [terms](/terms) allow it to use them only for your job.",
        `Our hosting company, which stores the site and its data: ${fact("hosting")}.`,
        `The company that delivers our emails: ${fact("emailService")}.`,
        "Meta (WhatsApp), if you tick the box for WhatsApp messages, or when you tap a WhatsApp button. Meta's own privacy policy then applies.",
        "Meta (Facebook and Instagram), for the ads of businesses: the business name, text and photos that the owner approved. We do not give Meta lists of customers.",
        "PayFast and our bank, for payments by businesses.",
        "The police, a court or another authority, when the law obliges us.",
      ],
      "Some of these companies store information outside South Africa. We send it there only where the law of that country or our agreement with the company protects it in a similar way to POPIA, where you agreed to it, or where the law allows it for another reason.",
    ],
  },
  {
    id: "keeping",
    heading: "How long we keep it",
    body: [
      [
        `Bookings and enquiries: ${fact("bookingsKept")}. After that we delete them, or remove your name and contact details.`,
        "Reviews: for as long as the page of the business exists, unless you ask us to delete yours.",
        "Business accounts and pages: until you ask us to close them.",
        "Invoices and payments: five years, because tax law requires it.",
        "Our list of the emails and messages we had to send: 30 days after sending.",
      ],
    ],
  },
  {
    id: "safety",
    heading: "How we protect it",
    body: [
      "Each business sees only its own bookings and enquiries, and we keep private links and full phone numbers out of our own log messages. If somebody gets hold of your information without permission, we will tell you and the Information Regulator, as the law requires.",
    ],
  },
  {
    id: "rights",
    heading: "What you can ask us",
    body: [
      "You have the right to:",
      [
        "ask whether we have information about you, and get a copy",
        "have wrong or old information corrected",
        "have information deleted that we no longer need or may not keep",
        "object to how we use your information",
        "take back a permission you gave, such as for WhatsApp messages",
      ],
      `Write to ${fact("email")} or use the [contact page](/contact). Objecting, correcting and deleting cost nothing. We may ask a question to make sure that it is you, and we answer within 30 days. We cannot always delete everything: invoices, for example, have to be kept.`,
      "You can also complain to the Information Regulator: [POPIAComplaints@inforegulator.org.za](mailto:POPIAComplaints@inforegulator.org.za), phone 010 023 5200 or toll free 0800 017 160, Woodmead North Office Park, 54 Maxwell Drive, Woodmead, Johannesburg, 2191. More at [inforegulator.org.za](https://inforegulator.org.za/contact-us/).",
    ],
  },
  {
    id: "changes",
    heading: "Changes to this notice",
    body: [
      "The date at the top shows when we last changed this notice. If a change matters to people whose information we already have, we tell them before it starts.",
    ],
  },
];
