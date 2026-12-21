const GAPS = {
  legalName: "full legal name",
  legalStatus: "sole proprietor, or company with registration number and directors",
  address: "street address",
  phone: "phone number",
  whatsapp: "WhatsApp number, as +27…",
  email: "email address",
  informationOfficer: "name of the Information Officer",
  hosting: "hosting company and country",
  emailService: "email company and country",
  bookingsKept: "how long we keep bookings and enquiries, for example 24 months",
  logsKept: "how long we keep technical logs, for example 30 days",
} as const;

export type Fact = keyof typeof GAPS;
export const FACTS = Object.keys(GAPS) as Fact[];

/**
 * Who runs Khangela. These facts stand on the contact page, in the privacy notice and in the terms.
 * An empty one shows there as a marked gap. See docs/legal-review.md.
 */
export const COMPANY: Record<Fact, string> = {
  legalName: "",
  legalStatus: "",
  address: "",
  phone: "",
  whatsapp: "",
  email: "",
  informationOfficer: "",
  hosting: "",
  emailService: "",
  bookingsKept: "",
  logsKept: "",
};

/** Set to true only after a South African legal adviser has approved both texts. */
export const LEGAL_REVIEWED: boolean = false;
/** The date of these texts. Change it with every change to them. */
export const LEGAL_DATE = "2026-12-21";

/** The fact itself, or a gap that <LegalText> marks. */
export const fact = (key: Fact) => COMPANY[key] || `[[${GAPS[key]}]]`;
