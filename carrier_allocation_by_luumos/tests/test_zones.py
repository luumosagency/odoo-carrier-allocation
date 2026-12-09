# -*- coding: utf-8 -*-
from psycopg2 import IntegrityError

from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import CarrierAllocationCase


@tagged('post_install', '-at_install')
class TestZoneMatching(CarrierAllocationCase):

    def setUp(self):
        super().setUp()
        self.carrier = self._carrier('Any')

    def test_exact(self):
        zone = self._zone(self.carrier, self.es, '07840', match_type='exact')
        self.assertTrue(zone._matches('07840'))
        self.assertTrue(zone._matches(' 07840 '))
        self.assertFalse(zone._matches('078400'))
        self.assertFalse(zone._matches('07841'))

    def test_prefix(self):
        zone = self._zone(self.carrier, self.es, '07')
        self.assertTrue(zone._matches('07001'))
        self.assertFalse(zone._matches('08001'))
        self.assertFalse(zone._matches(''))
        self.assertFalse(zone._matches(None))

    def test_numeric_range(self):
        zone = self._zone(self.carrier, self.es, match_type='range',
                          zip_from='09010', zip_to='09014')
        self.assertTrue(zone._matches('09012'))
        self.assertTrue(zone._matches('9012'))
        self.assertFalse(zone._matches('09020'))

    def test_alphanumeric_range_and_case(self):
        zone = self._zone(self.carrier, self.es, match_type='range',
                          zip_from='AB10', zip_to='AB20')
        self.assertTrue(zone._matches('ab15'))
        self.assertFalse(zone._matches('AB30'))

    def test_range_needs_bounds(self):
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.cr.savepoint():
            self._zone(self.carrier, self.es, match_type='range', zip_from='1')

    def test_display_name(self):
        self.assertEqual(self._zone(self.carrier, self.es, '07').display_name, 'ES 07*')
        self.assertEqual(self._zone(self.carrier, self.es, match_type='range',
                                    zip_from='1', zip_to='2').display_name, 'ES 1-2')
