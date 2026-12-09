# -*- coding: utf-8 -*-
from odoo import models


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _get_new_picking_values(self):
        """Carry the order's delivery method lock onto its new delivery.

        Only when a delivery method is carried over as well, so a lock never
        pins an empty method.
        """
        vals = super()._get_new_picking_values()
        order = self.reference_ids.sale_ids[:1]
        if vals.get('carrier_id') and order.luumos_carrier_locked:
            vals['luumos_carrier_locked'] = True
        return vals
