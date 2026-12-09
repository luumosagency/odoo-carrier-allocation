# -*- coding: utf-8 -*-
from odoo.tests import tagged

from .common import CarrierAllocationCase


@tagged('post_install', '-at_install')
class TestRoutingEngine(CarrierAllocationCase):
    """The ranking: ZIP area 3, state 2, country 1, no limit 0; sequence breaks ties."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.domestic = cls._carrier('Domestic', [cls.de], sequence=10)
        cls.europe = cls._carrier('Europe', [cls.es], sequence=20)
        cls.world = cls._carrier('World', [], sequence=30)
        cls.islands = cls._carrier('Islands', [], sequence=40)
        cls._zone(cls.islands, cls.es, '07')

    def find(self, country, zip_code='', **kw):
        return self.Carrier._luumos_carrier_find(country=country, zip_code=zip_code, **kw)

    def test_country_beats_catch_all(self):
        self.assertEqual(self.find(self.de, '10115'), self.domestic)
        self.assertEqual(self.find(self.es, '28001'), self.europe)

    def test_catch_all_for_unlisted_country(self):
        self.assertEqual(self.find(self.us, '94107'), self.world)

    def test_zip_area_beats_country(self):
        self.assertEqual(self.find(self.es, '07001'), self.islands)

    def test_zip_area_only_in_its_country(self):
        # A zone carrier with no countries is a catch-all elsewhere, ranked by
        # sequence behind World.
        self.assertEqual(self.find(self.us, '07001'), self.world)

    def test_exclude_zone_drops_method(self):
        self._zone(self.europe, self.es, '35', kind='exclude')
        self.assertEqual(self.find(self.es, '35001'), self.world)
        self.assertEqual(self.find(self.es, '28001'), self.europe)

    def test_zone_serves_country_not_listed(self):
        ch_border = self._carrier('Border', [self.de], sequence=50)
        self._zone(ch_border, self.ch, '82')
        self.assertEqual(self.find(self.ch, '8200'), ch_border)
        self.assertEqual(self.find(self.ch, '3000'), self.world)

    def test_state_beats_country(self):
        state = self.env['res.country.state'].search([('country_id', '=', self.us.id)], limit=1)
        west = self._carrier('West', [self.us], sequence=60, state_ids=[(6, 0, state.ids)])
        usa = self._carrier('USA', [self.us], sequence=55)
        self.assertEqual(self.find(self.us, '94107', state=state), west)
        other = self.env['res.country.state'].search(
            [('country_id', '=', self.us.id), ('id', '!=', state.id)], limit=1)
        self.assertEqual(self.find(self.us, '10001', state=other), usa)

    def test_odoo_zip_prefixes_without_zones(self):
        prefix = self.env['delivery.zip.prefix'].search([('name', '=', '230$')], limit=1) \
            or self.env['delivery.zip.prefix'].create({'name': '230$'})
        iceland = self.env.ref('base.is')
        exact = self._carrier('Exact', [iceland], sequence=70,
                              zip_prefix_ids=[(6, 0, prefix.ids)])
        self.assertEqual(self.find(iceland, '230'), exact)
        self.assertEqual(self.find(iceland, '2300'), self.world)

    def test_zip_prefixes_ignored_once_zones_exist(self):
        prefix = self.env['delivery.zip.prefix'].search([('name', '=', '99')], limit=1) \
            or self.env['delivery.zip.prefix'].create({'name': '99'})
        self.islands.zip_prefix_ids = [(6, 0, prefix.ids)]
        self.assertEqual(self.find(self.es, '07001'), self.islands)

    def test_weight_limits(self):
        heavy = self._carrier('Heavy', [self.de], sequence=5, luumos_carrier_min_weight=20.0)
        self.assertEqual(self.find(self.de, weight=5.0), self.domestic)
        self.assertEqual(self.find(self.de, weight=25.0), heavy)
        self.domestic.max_weight = 10.0
        heavy.luumos_carrier_min_weight = 30.0
        self.assertEqual(self.find(self.de, weight=25.0), self.world)

    def test_operation_type_filter(self):
        other_type = self.picking_type_out.copy({'name': 'Marketplace Out', 'sequence_code': 'MKT'})
        self.domestic.luumos_carrier_picking_type_ids = [(6, 0, other_type.ids)]
        self.assertEqual(self.find(self.de, picking_type=self.picking_type_out), self.world)
        self.assertEqual(self.find(self.de, picking_type=other_type), self.domestic)

    def test_sequence_breaks_ties(self):
        cheaper = self._carrier('Cheaper', [self.de], sequence=1)
        self.assertEqual(self.find(self.de), cheaper)

    def test_rank_explains_every_method(self):
        ranking = self.Carrier._luumos_carrier_rank(country=self.es, zip_code='07001')
        by_carrier = {r['carrier']: r for r in ranking}
        self.assertEqual(ranking[0]['carrier'], self.islands)
        self.assertEqual(by_carrier[self.islands]['score'], 3)
        self.assertFalse(by_carrier[self.domestic]['eligible'])
        self.assertTrue(by_carrier[self.domestic]['reason'])

    def test_nothing_matches(self):
        self.world.luumos_carrier_auto = False
        self.islands.luumos_carrier_auto = False
        self.assertFalse(self.find(self.us, '94107'))

    def test_keyword(self):
        self.europe.luumos_carrier_keywords = 'AMZ, mkt-'
        self.assertEqual(self.Carrier._luumos_carrier_find_by_keyword('AMZ-1001'), self.europe)
        self.assertEqual(self.Carrier._luumos_carrier_find_by_keyword('MKT-77'), self.europe)
        self.assertFalse(self.Carrier._luumos_carrier_find_by_keyword('S00012'))
        self.assertFalse(self.Carrier._luumos_carrier_find_by_keyword(''))
