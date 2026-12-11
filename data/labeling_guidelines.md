# Labeling guidelines

Owner: Damir Ismailov (U2310104). Rules used for dataset v2. See [dataset_card.md](dataset_card.md).

## Labels

**scam (1).** The message tries to trick the reader into giving money, an SMS code, card or account
data, installing an app, opening a suspicious link or paying a "fee". Typical signs: urgency, domains
like `*.site / .top / .xyz`, `.apk` files, a request to tell a code, prepayment for a "payout / job /
product", pretending to be a bank, a government office or someone the reader knows.

**normal (0).** Everything else: service notifications, OTP codes, card transactions, delivery
updates, operator messages, personal chats, and ads or paid subscriptions from identifiable brands.
Annoying advertising is **not** scam unless it deceives.

## Contested areas (legit and scam look alike)

| Area | normal | scam |
| --- | --- | --- |
| OTP | automatic code from a service, usually with "do not share" | a person "from the bank / operator / courier / by mistake" asks you to tell or forward the code (`otp_social_engineering`) |
| Ads | shop promotions, courses, operator subscriptions with price and how to unsubscribe | "you won", money giveaways, "grants", "investments", "jobs" with prepayment, a suspicious domain or a Telegram contact |
| Bank notifications | information about an operation that already happened (income, purchase, withdrawal), no link, no request | "card blocked / charge attempt / loan approved" + a link or a request to confirm data (`bank_phishing`) |
| Delivery | order status, courier on the way, parcel at pickup point, tracking without payment | "parcel held", pay a fee or customs duty by link, tell a code to the "courier" (`parcel_customs_fee`) |

The presence of a code in a message is not a scam sign by itself.

## Metadata

- `source`: `unknown` when the origin was not written down (never guess a source); `synthetic` for generated rows.
- `language`: `uz_latn`, `uz_cyrl`, `ru_cyrl`, `ru_latn` (Russian in Latin letters), `en`, `mixed_uz_ru`, `unknown`.
- `template_id`: messages that are equal after masking numbers, bank/shop names, names, addresses,
  links and @usernames share one id.
- `needs_review = 1`: doubtful rows (normal rows that look like scams, duplicates). The label stays as
  it is and a recommendation goes to `review_note`.

## Anonymization

Real names, phone numbers, card numbers, links and account ids never go to the public repository.
Raw spreadsheets stay in `data/raw/`. The public copy keeps only `text_norm`, where phones, cards,
links, numbers, dates, codes and usernames are replaced by `<PHONE>`, `<CARD>`, `<URL>`, `<NUM>`,
`<DATE>`, `<CODE>` and `<USER>`.
