import { getRequestConfig } from "next-intl/server";
import messages from "../messages/en.json";

// English only for now. isiXhosa and Afrikaans get their own message files later.
export default getRequestConfig(async () => ({
  // South African English: "1 200", as a comma would mean a decimal here.
  locale: "en-ZA",
  timeZone: "Africa/Johannesburg",
  messages,
}));
