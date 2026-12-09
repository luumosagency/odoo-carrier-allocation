# -*- coding: utf-8 -*-
from odoo.tests import TransactionCase, tagged


class _InstanceStub:
    def __init__(self, company):
        self.company_id = company


@tagged('post_install', '-at_install')
class TestCarrierChoiceLock(TransactionCase):
    """A checkout choice mapped to a delivery method survives allocation."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Carrier = cls.env['delivery.carrier']
        Carrier.search([('luumos_carrier_auto', '=', True)]).write({'luumos_carrier_auto': False})
        cls.Line = cls.env['luumos.shopify.order.queue.line']
        ship = cls.env['product.product'].create({'name': 'Shipping', 'type': 'service'})
        cls.goods = cls.env['product.product'].create({'name': 'Shoe', 'is_storable': True})
        cls.overnight = Carrier.create({'name': 'Overnight Express', 'product_id': ship.id})
        cls.overnight.luumos_shopify_map_to_carrier_id = cls.overnight
        cls.standard = Carrier.create({'name': 'Standard', 'product_id': ship.id})
        cls.routed = Carrier.create({
            'name': 'Routed', 'product_id': ship.id, 'luumos_carrier_auto': True})
        cls.partner = cls.env['res.partner'].create({
            'name': 'Buyer', 'country_id': cls.env.ref('base.de').id, 'zip': '10115'})

    def _order(self, title):
        vals = {
            'partner_id': self.partner.id,
            'order_line': [(0, 0, {'product_id': self.goods.id, 'product_uom_qty': 1})],
        }
        body = {'shippingLines': {'nodes': [{'title': title}]}}
        self.Line._luumos_shopify_apply_carrier_choice(_InstanceStub(self.env.company), body, vals)
        order = self.env['sale.order'].create(vals)
        order.action_confirm()
        return order

    def test_lock_vals(self):
        self.assertEqual(self.Line._luumos_shopify_carrier_lock_vals(),
                         {'luumos_carrier_locked': True})

    def test_mapped_choice_is_locked_on_the_delivery(self):
        order = self._order('Overnight Express')
        self.assertTrue(order.luumos_carrier_locked)
        picking = order.picking_ids
        self.assertTrue(picking.luumos_carrier_locked)
        self.assertEqual(picking.carrier_id, self.overnight)
        picking.action_luumos_carrier_reallocate()
        self.assertEqual(picking.carrier_id, self.overnight)

    def test_unmapped_choice_is_routed(self):
        order = self._order('Standard')
        self.assertFalse(order.luumos_carrier_locked)
        self.assertEqual(order.picking_ids.carrier_id, self.routed)
