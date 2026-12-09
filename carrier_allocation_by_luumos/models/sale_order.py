# -*- coding: utf-8 -*-
from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    luumos_carrier_locked = fields.Boolean(
        string='Lock Delivery Method', copy=False,
        help='The delivery method of this order was chosen on purpose (for '
             'example by the customer at checkout). Its deliveries keep it: '
             'automatic carrier allocation leaves them alone.')
