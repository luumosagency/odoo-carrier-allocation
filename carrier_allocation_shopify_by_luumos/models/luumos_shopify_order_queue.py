# -*- coding: utf-8 -*-
from odoo import api, models


class LuumosShopifyOrderQueueLine(models.Model):
    _inherit = 'luumos.shopify.order.queue.line'

    @api.model
    def _luumos_shopify_carrier_lock_vals(self):
        """A shipping method chosen at checkout and mapped to a delivery
        method locks the order, so its deliveries keep that method."""
        vals = super()._luumos_shopify_carrier_lock_vals()
        vals['luumos_carrier_locked'] = True
        return vals
