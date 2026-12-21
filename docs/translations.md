# isiXhosa and Afrikaans

Customers can read the public pages in isiXhosa (`/xh/...`) and Afrikaans (`/af/...`). English
addresses have no prefix, so links that are already shared keep working.

**The isiXhosa and Afrikaans texts are drafts written by an AI.** A fluent speaker has to check them
before the public sees them. Until then a language shows only where `PREVIEW_LANGUAGES=true`, with a
"draft" line on every page, and search engines are told to skip it. On the live site keep it `false`.

## Checking a language

1. `make translations` writes `frontend/translations-xh.csv` and `frontend/translations-af.csv`. They
   open in Excel or Google Sheets, with the English text, the draft and a column for corrections.
2. Ask someone who speaks the language at home, and who also looks at the pages in the preview:
   some words only make sense in their place.
3. Words in curly brackets, such as `{name}` and `{price}`, are filled in by the site. They must stay
   exactly as they are, but may move. In `{count, plural, one {…} other {…}}` translate only the
   words inside the inner brackets.
4. Take special care with the consent sentence for WhatsApp (`Book.whatsappConsent`), the sentences
   about personal details, and the prices page. The legal adviser should see these too.
5. Put the corrections in `frontend/messages/xh.json`, `af.json`, `trades.json` and
   `services.json`.
6. Set `checked: true` for the language in `frontend/lib/languages.ts` and rebuild the site. It then
   appears in the menu, the sitemap and search engines.

A change to an English text needs the same change in both languages. `npm test` finds texts that are
missing, but not ones that are out of date.

## Still in English

- The dashboard for businesses and the admin pages
- Emails and automatic WhatsApp messages. Meta's list had Afrikaans but not isiXhosa in December 2026
- What businesses write themselves: descriptions, jobs that are not in our lists, and answers
- Emails name a job in English too
- Place names, which are official names
