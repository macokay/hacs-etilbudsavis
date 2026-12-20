# Field report: eTilbudsavis in a real home

What it runs on, since when, and what we learned. Add to it whenever something worth telling happens. Only claims backed by data from the live install. No names, addresses, IP addresses or serial numbers.

## Getting the numbers in

The integration runs on one Home Assistant at home. On 20 December 2026 it followed the catalogs of three stores, one sensor per store, and no search terms. The newest Netto catalog had been published on 18 December, and that timestamp is what the sensor showed.

eTilbudsavis has no official API. The integration uses the public one that the website uses. It answers with at most 100 offers per request, so a broad term such as `kød` fills the whole page and the real number of matches is higher.

## What the numbers said

A check against the live API on 20 December, with eight search terms and the supported store list:

| Search term | Offers after the store filter | Lowest price is among the first five |
|---|---|---|
| kød | 100 (a full page) | no |
| ost | 96 | no |
| kylling | 59 | no |
| kaffe | 48 | no |
| smør | 28 | yes |
| æg | 14 | yes |
| pepsi max | 13 | no |
| toiletpapir | 11 | no |

For six of the eight terms the offer with the lowest price was further down the list. The first five offers are not sorted by price, so `best_offer` often missed it. It now looks at every match.

Comparing price per liter or per kg only works when most offers have one. Of 14 offers for `æg`, one had a price per kg, and it was a chocolate egg at 600 kr/kg. Comparing on that one would have hidden the eggs at 8 kr. The unit price is therefore used only when at least half of the offers have it.

The search term `smør` also returns margarine, because the API searches the offer text. The integration shows what the API returns.

## Still open

- A catalog sensor is `unknown` for a store that has no catalog in the API. This is expected, not a fault.
- The API is unofficial and can change without notice.
