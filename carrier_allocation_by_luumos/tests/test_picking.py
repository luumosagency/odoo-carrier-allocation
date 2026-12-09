# -*- coding: utf-8 -*-
from odoo.tests import tagged

from .common import CarrierAllocationCase


@tagged('post_install', '-at_install')
class TestPickingAllocation(CarrierAllocationCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.domestic = cls._carrier('Domestic', [cls.de], sequence=10)
        cls.world = cls._carrier('World', [], sequence=30)
        cls.express = cls._carrier('Express', [], auto=False)

    def test_confirm_allocates_and_logs(self):
        picking = self._picking(self._partner(self.de, '10115'))
        self.assertEqual(picking.carrier_id, self.domestic)
        self.assertFalse(picking.luumos_carrier_failed)
        self.assertIn('Domestic', picking.message_ids[0].body)

    def test_existing_method_is_kept(self):
        picking = self._picking(self._partner(self.de, '10115'), carrier_id=self.express.id)
        self.assertEqual(picking.carrier_id, self.express)

    def test_receipts_are_ignored(self):
        receipt = self.env['stock.picking'].create({
            'partner_id': self._partner(self.de).id,
            'picking_type_id': self.env.ref('stock.picking_type_in').id,
            'location_id': self.env.ref('stock.stock_location_suppliers').id,
            'location_dest_id': self.stock.id,
        })
        receipt.action_confirm()
        self.assertFalse(receipt.carrier_id)

    def test_failure_flags_and_todo(self):
        self.world.luumos_carrier_auto = False
        user = self.env.ref('base.user_admin')
        picking = self._picking(self._partner(self.us, '94107'), user_id=user.id)
        self.assertFalse(picking.carrier_id)
        self.assertTrue(picking.luumos_carrier_failed)
        self.assertIn('94107', picking.luumos_carrier_failure_reason)
        todo = picking.activity_ids.filtered(lambda a: a.user_id == user)
        self.assertEqual(len(todo), 1)
        # Assigning again does not pile up To-Dos.
        picking.action_assign()
        self.assertEqual(len(picking.activity_ids.filtered(lambda a: a.user_id == user)), 1)

    def test_setting_method_by_hand_clears_failure(self):
        self.world.luumos_carrier_auto = False
        picking = self._picking(self._partner(self.us, '94107'))
        picking.carrier_id = self.express
        self.assertFalse(picking.luumos_carrier_failed)
        self.assertIn('by hand', picking.message_ids[0].body)

    def test_address_change_allocates_failed_picking(self):
        self.world.luumos_carrier_auto = False
        picking = self._picking(self._partner(self.us, '94107'))
        self.assertTrue(picking.luumos_carrier_failed)
        picking.partner_id = self._partner(self.de, '10115')
        self.assertEqual(picking.carrier_id, self.domestic)
        self.assertFalse(picking.luumos_carrier_failed)

    def test_keyword_overrides_existing_method(self):
        self.world.luumos_carrier_keywords = 'AMZ'
        picking = self._picking(self._partner(self.de, '10115'), origin='AMZ-123',
                                carrier_id=self.express.id)
        self.assertEqual(picking.carrier_id, self.world)

    def test_locked_picking_is_never_changed(self):
        self.world.luumos_carrier_keywords = 'AMZ'
        picking = self._picking(self._partner(self.de, '10115'), origin='AMZ-123',
                                carrier_id=self.express.id, luumos_carrier_locked=True)
        self.assertEqual(picking.carrier_id, self.express)
        picking.action_luumos_carrier_reallocate()
        self.assertEqual(picking.carrier_id, self.express)

    def test_reallocate_action_routes_again(self):
        picking = self._picking(self._partner(self.de, '10115'))
        self.assertEqual(picking.carrier_id, self.domestic)
        cheaper = self._carrier('Cheaper', [self.de], sequence=1)
        action = picking.action_luumos_carrier_reallocate()
        self.assertEqual(picking.carrier_id, cheaper)
        self.assertEqual(action['tag'], 'display_notification')

    def test_backorder_is_routed_on_its_own_weight(self):
        heavy = self._carrier('Heavy', [self.de], sequence=1, luumos_carrier_min_weight=10.0)
        self.env['stock.quant']._update_available_quantity(self.goods, self.stock, 4.0)
        picking = self._picking(self._partner(self.de, '10115'), qty=10.0)  # 15 kg
        self.assertEqual(picking.carrier_id, heavy)
        picking.action_assign()
        picking.move_ids.quantity = 4.0
        picking.move_ids.picked = True
        res = picking.button_validate()
        self.env[res['res_model']].with_context(res['context']).create({}).process()
        backorder = picking.backorder_ids
        self.assertEqual(backorder.move_ids.product_uom_qty, 6.0)  # 9 kg
        self.assertEqual(backorder.carrier_id, self.domestic)

    def test_order_lock_reaches_delivery(self):
        order = self.env['sale.order'].create({
            'partner_id': self._partner(self.de, '10115').id,
            'carrier_id': self.express.id,
            'luumos_carrier_locked': True,
            'order_line': [(0, 0, {'product_id': self.goods.id, 'product_uom_qty': 1})],
        })
        order.action_confirm()
        picking = order.picking_ids
        self.assertTrue(picking.luumos_carrier_locked)
        self.assertEqual(picking.carrier_id, self.express)

    def test_unlocked_order_method_kept_until_rerouted(self):
        order = self.env['sale.order'].create({
            'partner_id': self._partner(self.de, '10115').id,
            'order_line': [(0, 0, {'product_id': self.goods.id, 'product_uom_qty': 1})],
        })
        order.action_confirm()
        self.assertEqual(order.picking_ids.carrier_id, self.domestic)
        self.assertFalse(order.picking_ids.luumos_carrier_locked)
