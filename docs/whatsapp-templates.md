# WhatsApp booking messages

Khangela can send a customer the answer to a booking request, and a reminder a day before, on
WhatsApp. It is off until the settings below are filled in.

- Only customers who tick the box in the booking form get these messages.
- They stop when the customer taps "Stop WhatsApp messages" on the booking page, or replies STOP.
- Each message is sent at most once. If Meta gives no clear answer, we do not send it again, and
  the owner sees that the customer may not know yet.
- Never add promotion to these texts. That would need separate consent, and Meta would charge the
  higher marketing price or refuse the template.

## Setting it up

1. In Meta Business Manager, verify the business and add a WhatsApp number that is used for nothing
   else. Nobody reads replies to this number, so do not use an owner's or office number.
2. Create the four templates below. Meta checks them, which can take a day or longer.
3. Make a system user token with the permission `whatsapp_business_messaging`.
4. Fill in `WHATSAPP_NUMBER_ID`, `WHATSAPP_TOKEN` and `WHATSAPP_APP_SECRET` in `.env`, and make up a
   long random `WHATSAPP_VERIFY_TOKEN`. Keep all of them out of Git. Restart the API and the worker.
5. In the Meta app, set the webhook to `https://<our domain>/api/v1/whatsapp/webhook` with the same
   verify token, and subscribe to `messages`. Without it, STOP replies do not reach us.
6. Check Meta's current price for utility messages in South Africa, then choose
   `WHATSAPP_MONTHLY_LIMIT`. At the limit we stop until the next month. The admin overview shows how
   much is used.
7. Try it with your own number before customers use it.

## Templates

Category **Utility**, language **English** (`en`). Each has the same button: type "Visit website",
text `See your booking`, dynamic URL `https://<our domain>/booking/{{1}}`.

`{{1}}` first name, `{{2}}` business, `{{3}}` service, `{{4}}` day and time. Examples for Meta:
`Sipho`, `Mbali Plumbing`, `Fix a leak`, `Monday 21 December 2026 at 08:00`.

**booking_confirmed**

> Hi {{1}}, {{2}} confirmed your booking for {{3}} on {{4}}. Tap the button to see it, cancel it or
> contact the business. Nobody reads replies to this number. Reply STOP to end these messages.

**booking_declined**

> Hi {{1}}, sorry, {{2}} cannot take your booking for {{3}} on {{4}}. Tap the button to read more or
> ask for another time. Nobody reads replies to this number. Reply STOP to end these messages.

**booking_cancelled**

> Hi {{1}}, sorry, {{2}} had to cancel your booking for {{3}} on {{4}}. Tap the button to read more
> or ask for another time. Nobody reads replies to this number. Reply STOP to end these messages.

**booking_reminder**

> Hi {{1}}, this is a reminder of your booking with {{2}} for {{3}} on {{4}}. Tap the button to see
> it, cancel it or contact the business. Nobody reads replies to this number. Reply STOP to end
> these messages.

isiXhosa was not in Meta's list of template languages when we looked in December 2026. Afrikaans was.
