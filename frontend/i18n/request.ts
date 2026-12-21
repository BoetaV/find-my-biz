import { getRequestConfig } from "next-intl/server";
import messages from "../messages/en.json";

// English only for now. isiXhosa and Afrikaans get their own message files later.
export default getRequestConfig(async () => ({
  locale: "en",
  timeZone: "Africa/Johannesburg",
  messages,
}));
