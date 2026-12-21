import type { Tag } from "./lib/languages";
import type messages from "./messages/en.json";

declare module "next-intl" {
  interface AppConfig {
    Locale: Tag;
    Messages: typeof messages;
  }
}
