import type { Section } from "@/content/types";
import { fact } from "@/lib/company";

// Describes the rules that the code enforces: see "Money" and "Rules that must not be broken" in
// CLAUDE.md. A change there needs a change here, and a new look by the legal adviser.
export const terms: Section[] = [
  {
    id: "about",
    heading: "About these terms",
    body: [
      `Khangela is run by ${fact("legalName")} (${fact("legalStatus")}), ${fact("address")}. When we say “we”, we mean this business. These terms apply when you use Khangela as a customer or as a business.`,
      "Nothing in these terms takes away a right that the law gives you, for example under the Consumer Protection Act.",
    ],
  },
  {
    id: "what",
    heading: "What Khangela does",
    body: [
      "Khangela helps people find local service businesses, ask for a booking, and contact them. Searching and booking are free for customers.",
      "The businesses are independent. **The agreement about the job, its price and its quality is between you and the business.** We do not do the work, set the prices or take payment for jobs.",
    ],
  },
  {
    id: "customers",
    heading: "For customers",
    body: [
      [
        "A booking is a request until the business confirms it. The business may say no.",
        "“From” prices and quotes can change once the business has seen the job. Agree on the full price before the work starts.",
        "Give your real name and number, and cancel through your booking link as early as you can if your plans change.",
        "Do not make false or repeated bookings. We limit how many open requests one phone number can have.",
        "In an emergency, phone the emergency services. Do not wait for an answer on Khangela.",
      ],
    ],
  },
  {
    id: "checked",
    heading: "What “verified” means",
    body: [
      "Next to a verified badge we say what we checked, for example a registration number, and the date. We checked that one thing on that day. It is not a promise about the quality of the work. For jobs where the law requires a registered person, such as gas and electrical work, ask to see the registration and the certificate.",
    ],
  },
  {
    id: "reviews",
    heading: "Reviews",
    body: [
      "Only customers with a completed booking can write a review. Write what really happened, without insults or personal details.",
      "A business can answer a review and report it to us, but cannot remove it. We hide a review only for abuse, personal details, or a job that was not real, and never because the rating is low. Businesses may not review themselves, or offer money or gifts for good reviews.",
    ],
  },
  {
    id: "businesses",
    heading: "For businesses: your account and page",
    body: [
      [
        "You must be 18 or older and allowed to act for the business.",
        "What you put on your page must be true and up to date: services, prices, hours, areas and registrations.",
        "Use only photos that you may use. Get permission before you show a customer, their home or a number plate.",
        "You need every registration and certificate that the law requires for your work.",
        "Answer booking requests as soon as you can, and keep to the times you confirm.",
        "Use the details of customers only for their job. Do not send them marketing without their consent, and do not pass their details on.",
        "Keep your password to yourself.",
      ],
      "We check each page before it goes live. We can send a page back, or take it down, if it breaks these terms or the law, or puts people at risk. We tell you why, and you can answer.",
      "You keep the rights to your texts and photos. You allow us to show them on Khangela, and in the ads and posts that you approve.",
    ],
  },
  {
    id: "plans",
    heading: "For businesses: paid plans",
    body: [
      "A page on Khangela is free. The paid plans and their prices are on the [pricing page](/pricing). We are not registered for VAT, so no VAT is added.",
      [
        "A plan runs from month to month. We invoice each month in advance, and an invoice is due after 7 days. You keep the price you started with, unless we tell you about a change in time.",
        "While an invoice is overdue we start no new ads. Your page, bookings and enquiries keep working. If it is still unpaid 30 days after the due date, the plan ends and the invoice is cancelled.",
        "You can pay through PayFast or by bank transfer. We charge a card automatically only if you ticked the box for that, two days after the invoice.",
        "You can cancel on your billing page at any time. A month that you have paid for runs to its end, and a month that you have not paid for stops at once. Your free page stays.",
      ],
      "If the Electronic Communications and Transactions Act applies to you as a consumer, you may also cancel within seven days of starting a plan and get your money back, unless we already began the work with your consent.",
    ],
  },
  {
    id: "ads",
    heading: "For businesses: ads",
    body: [
      [
        "We run an ad or post only after you approve its text, photo, dates and budget.",
        "Money for ads is separate from our fee and is paid in advance. What is not spent stays yours for later ads. If you leave Khangela, ask us and we pay it back.",
        "Facebook and Instagram decide which ads they accept and who sees them. They can refuse or stop an ad.",
        "We cannot promise a number of taps, enquiries or jobs. Each month we report what was spent and what came in.",
      ],
    ],
  },
  {
    id: "responsibility",
    heading: "What we are responsible for",
    body: [
      "We do our work with care, and we fix faults as soon as we can. We cannot promise that the site always works without a break.",
      "As far as the law allows, we are not responsible for the work, conduct or prices of a business, for what a customer does, or for income that is lost because the site or another company's service did not work. We stay responsible for harm that we cause on purpose or through gross negligence, and wherever the law says that we may not limit it.",
    ],
  },
  {
    id: "changes",
    heading: "Changes to these terms",
    body: [
      "The date at the top shows when these terms last changed. We tell businesses with an account by email at least 30 days before a change that affects them, such as a new price. If you do not agree, you can cancel before it starts.",
    ],
  },
  {
    id: "complaints",
    heading: "Complaints, and the law",
    body: [
      `Is something wrong with a job? Speak to the business first. For a complaint about Khangela, or about a page that is not honest, write to ${fact("email")} or use the [contact page](/contact).`,
      "The law of South Africa applies. You can also take a complaint to the National Consumer Commission or a court. How we handle personal information is in our [privacy notice](/privacy).",
    ],
  },
];
