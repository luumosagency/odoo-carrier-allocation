# Changelog

## 20.0.1.0.0 (unreleased)

First public version of Carrier Allocation by Luumos.

- Automatic delivery method for outgoing transfers, from the destination
  country, state, ZIP area, weight and operation type. The most specific match
  wins (ZIP area, state, country, no destination limit); the sequence breaks
  ties.
- ZIP areas per country (exact, prefix, range; serve or exclude), imported
  from a CSV file or from the bundled EU islands list.
- Order name keywords that force a delivery method.
- Delivery method lock on the sales order, carried to its deliveries and kept
  through splits.
- Splits and backorders routed again on their own weight.
- Failed allocations flagged on the transfer with a To-Do for its responsible
  user.
- Routing test for one address (with the reason for every method) or a file
  of expected results; "Route Delivery Method Again" action on transfers.
- Translations: German, French and Italian, plus Swiss German (`ss` instead
  of `ß`).
- Shopify bridge `carrier_allocation_shopify_by_luumos` (installs with
  Shopify Connector by Luumos): a shipping option chosen at checkout and
  mapped to a delivery method locks the order on it.
