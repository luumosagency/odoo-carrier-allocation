# Carrier Allocation for Odoo, by Luumos

An open-source Odoo module that picks the **delivery method of every outgoing
transfer** from its destination country, region, ZIP area, weight and
operation type. You keep the delivery methods you already have; the module
decides which one each parcel gets.

Need it adapted to your carriers or your fulfiller's rules? See
[Work with Luumos](#work-with-luumos).

> **Status: pre-release.** The code is being prepared for its first tagged
> release. Until that tag exists, expect breaking changes and do not install it
> on a production database.

## What it does

- **Rules on your delivery methods:** tick **Use for Automatic Allocation** on
  a delivery method. The countries, states, ZIP prefixes and maximum weight of
  its Availability tab become its routing rules, plus a minimum weight and the
  operation types it is used on.
- **Most specific match wins:** a ZIP area beats a state, a state beats a
  country, and a country beats a method with no destination limit, which
  catches everything else. Between equal matches, the method's sequence
  decides.
- **ZIP areas per country:** exact codes, prefixes or ranges, each one to
  serve or to exclude. A method can serve an area in a country it does not
  list (an island, a border region) or leave one out of a country it does.
  Import them from a CSV file, or load the bundled list of EU islands.
- **Order name keywords:** a word in the sales order name (the prefix of a
  marketplace, for example) forces a delivery method, whatever the
  destination.
- **Locked choices:** a delivery method chosen on purpose, such as the
  shipping option a customer picked at checkout, can be locked on the order.
  Its deliveries keep it, also after a split.
- **Splits and backorders** are routed again on their own weight.
- **Nothing matches?** The transfer is flagged, the reason is shown on it, and
  its responsible user gets a To-Do.
- **Test before you go live:** enter an address, a weight and an operation
  type and see which method it gets, and why every other method was skipped.
  Or check a whole file of expected results at once.
- **Route again** any selection of open transfers after you change the rules.
- **In your language:** English, German (also Swiss German), French and
  Italian.

## Requirements

Each Odoo version has its own branch: [`18.0`](https://github.com/luumosagency/odoo-carrier-allocation/tree/18.0), [`19.0`](https://github.com/luumosagency/odoo-carrier-allocation/tree/19.0) and [`20.0`](https://github.com/luumosagency/odoo-carrier-allocation/tree/20.0). Use the branch that matches your Odoo.

- Odoo 19.0 (Community or Enterprise) with Inventory and Sales
  (`stock_delivery`)

## Installation

1. Copy `carrier_allocation_by_luumos` into your addons path.
2. Update the Apps list and install **Carrier Allocation by Luumos**.
3. Open **Inventory → Configuration → Delivery Methods**, tick **Use for
   Automatic Allocation** on each method that should be chosen automatically
   and set its destinations on the Availability tab.
4. Leave the countries empty on one method to make it the catch-all.
5. Check your setup with **Inventory → Configuration → Delivery → Test
   Carrier Routing**, or the **Test Routing** button on a delivery method.

New outgoing transfers get their method when they are created, confirmed or
reserved, and whenever their address, weight or operation type changes. A
transfer that already has a method keeps it, unless an order name keyword
applies or you route it again.

### ZIP area files

One area per row, comma-separated, with a header:

| Column | Meaning |
|--------|---------|
| `country_code` | Two letters, for example `ES` |
| `match_type` | `exact`, `prefix` or `range` |
| `zip_pattern` | The code or prefix (exact, prefix) |
| `zip_from`, `zip_to` | The bounds (range); compared as numbers when all digits |
| `kind` | `serve` or `exclude` (optional, default `serve`) |
| `note` | Free text (optional) |

Each import is tagged with a source name; importing again with the same name
replaces those entries. Once a method has ZIP areas, its ZIP prefixes on the
Availability tab are no longer used for allocation.

The bundled **EU islands** list covers the Balearic and Canary Islands, Ceuta
and Melilla, Madeira and the Azores, Sardinia, Sicily, Corsica, the Île de Ré,
Bornholm, the Åland Islands, Crete and the main Greek islands. It is a starting
point, not a complete list: compare it with what your carrier treats as an
island.

## With Shopify

If [Shopify Connector by Luumos](https://github.com/luumosagency/odoo-shopify-connector)
is installed, the bridge `carrier_allocation_shopify_by_luumos` installs with
it. When a customer picks a shipping option at checkout that you mapped to a
delivery method (**Delivery Method → Shopify → Map chosen shipping to
carrier (Shopify)**), the order is locked on that method and automatic allocation leaves
its deliveries alone. Unmapped options are routed as usual.

## Extending

The routing engine is one method you can call or override:
`delivery.carrier._luumos_carrier_rank(country, state, zip_code, weight,
picking_type)` returns every automatic method with its decision, and
`_luumos_carrier_find(...)` the one that wins. Another module can lock a
choice by setting `luumos_carrier_locked` on the sales order.

## Work with Luumos

The module is free and stays free. When you want the people who built it at
your side, talk to us directly.

### Customization

Your carriers' remote-area lists, your fulfiller's shipping profiles, rules by
product or customer, label and rate integrations, or a process only your
business has. Support retainers are available.

### Looking for a partner

Need an implementation partner for Odoo logistics, or are you an Odoo partner
or fulfiller who wants to offer this module to your clients? We work with you
on projects, as a second line behind your support team, or hand in hand on the
whole rollout.

**Contact:** Franco Steiner, [franco@luumos.ch](mailto:franco@luumos.ch),
[luumos.ch](https://luumos.ch)

## Contributing

Issues and pull requests are welcome. Please run the module's test suite before
opening a pull request.

## License

[LGPL-3.0](LICENSE). Copyright Luumos Agency by Franco Steiner.
