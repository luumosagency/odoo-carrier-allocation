# -*- coding: utf-8 -*-
{
    'name': 'Carrier Allocation by Luumos',
    'version': '18.0.1.0.0',
    'category': 'Inventory/Delivery',
    'summary': 'Pick the delivery method of every outgoing transfer from its '
               'destination country, region, ZIP area, weight and operation type',
    'description': """
Picks the delivery method of each outgoing transfer automatically.

- Rules live on the delivery methods you already have: countries, states,
  ZIP areas, weight range and operation types.
- The most specific match wins: ZIP area, then state, then country, then a
  method with no destination limit (the catch-all).
- ZIP areas per country: exact codes, prefixes or ranges, to serve or to
  exclude. Import them from a CSV file, or load the bundled EU islands list.
- Order name keywords force a method (for example for one sales channel).
- A carrier chosen explicitly can be locked so routing never replaces it.
- Splits and backorders are routed again on their own weight.
- When nothing matches, the transfer is flagged and the responsible user
  gets a To-Do.
- Test any address before going live: which method it gets and why.
""",
    'author': 'Luumos',
    'maintainer': 'Luumos',
    'website': 'https://luumos.ch',
    'license': 'LGPL-3',
    'depends': ['stock_delivery'],
    'data': [
        'security/ir.model.access.csv',
        'wizard/luumos_carrier_zone_import_views.xml',
        'wizard/luumos_carrier_routing_test_views.xml',
        'views/delivery_carrier_views.xml',
        'views/stock_picking_views.xml',
    ],
    'installable': True,
    'application': False,
}
