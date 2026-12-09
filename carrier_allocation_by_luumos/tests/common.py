# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase


class CarrierAllocationCase(TransactionCase):
    """Shared fixtures: no other automatic method interferes."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Carrier = cls.env['delivery.carrier']
        cls.Zone = cls.env['luumos.carrier.zone']
        cls.Carrier.search([('luumos_carrier_auto', '=', True)]).write(
            {'luumos_carrier_auto': False})
        cls.ship_product = cls.env['product.product'].create(
            {'name': 'Shipping', 'type': 'service'})
        cls.goods = cls.env['product.product'].create(
            {'name': 'Shoe', 'is_storable': True, 'weight': 1.5})
        cls.de = cls.env.ref('base.de')
        cls.es = cls.env.ref('base.es')
        cls.ch = cls.env.ref('base.ch')
        cls.us = cls.env.ref('base.us')
        cls.picking_type_out = cls.env.ref('stock.picking_type_out')
        cls.stock = cls.env.ref('stock.stock_location_stock')
        cls.customers = cls.env.ref('stock.stock_location_customers')

    @classmethod
    def _carrier(cls, name, countries=(), sequence=10, auto=True, **vals):
        return cls.Carrier.create(dict({
            'name': name, 'delivery_type': 'fixed', 'product_id': cls.ship_product.id,
            'luumos_carrier_auto': auto, 'sequence': sequence,
            'country_ids': [(6, 0, [c.id for c in countries])],
        }, **vals))

    @classmethod
    def _zone(cls, carrier, country, pattern=None, match_type='prefix', kind='serve', **vals):
        return cls.Zone.create(dict({
            'carrier_id': carrier.id, 'country_id': country.id, 'match_type': match_type,
            'zip_pattern': pattern, 'kind': kind}, **vals))

    def _partner(self, country, zip_code='', state=None):
        return self.env['res.partner'].create({
            'name': 'Recipient', 'country_id': country.id, 'zip': zip_code,
            'state_id': state.id if state else False})

    def _picking(self, partner, qty=1.0, **vals):
        """A confirmed outgoing transfer for ``partner``: allocation runs."""
        picking = self.env['stock.picking'].create(dict({
            'partner_id': partner.id,
            'picking_type_id': self.picking_type_out.id,
            'location_id': self.stock.id,
            'location_dest_id': self.customers.id,
            'move_ids': [(0, 0, {
                'name': self.goods.name, 'product_id': self.goods.id,
                'product_uom_qty': qty, 'product_uom': self.goods.uom_id.id,
                'location_id': self.stock.id, 'location_dest_id': self.customers.id,
            })],
        }, **vals))
        picking.action_confirm()
        return picking
