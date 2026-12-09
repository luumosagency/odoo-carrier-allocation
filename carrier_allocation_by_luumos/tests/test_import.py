# -*- coding: utf-8 -*-
import base64

from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import CarrierAllocationCase


@tagged('post_install', '-at_install')
class TestZoneImport(CarrierAllocationCase):

    def setUp(self):
        super().setUp()
        self.carrier = self._carrier('Islands')

    def _wizard(self, **vals):
        return self.env['luumos.carrier.zone.import'].create(
            dict({'carrier_id': self.carrier.id}, **vals))

    def _file(self, text):
        return base64.b64encode(text.encode()).decode()

    def test_bundled_eu_islands(self):
        wizard = self._wizard(source_type='eu_islands')
        wizard._onchange_source_name()
        wizard.action_import()
        zones = self.carrier.luumos_carrier_zone_ids
        self.assertGreater(len(zones), 30)
        self.assertEqual(set(zones.mapped('source')), {'EU Islands'})
        self.assertEqual(self.Carrier._luumos_carrier_find(
            country=self.es, zip_code='07001'), self.carrier)
        # Importing again replaces instead of duplicating.
        wizard.action_import()
        self.assertEqual(len(self.carrier.luumos_carrier_zone_ids), len(zones))

    def test_csv_file(self):
        text = ('country_code,match_type,zip_pattern,zip_from,zip_to,kind,note\n'
                'ES,prefix,07,,,serve,Balearic\n'
                'de,range,,01000,01999,exclude,\n'
                'XX,exact,1,,,,\n'
                '\n')
        wizard = self._wizard(file=self._file(text), filename='areas.csv')
        wizard._onchange_source_name()
        self.assertEqual(wizard.source, 'areas')
        result = wizard.action_import()
        zones = self.carrier.luumos_carrier_zone_ids
        self.assertEqual(len(zones), 2)
        self.assertEqual(zones.filtered(lambda z: z.country_id == self.de).kind, 'exclude')
        self.assertIn('XX', result['params']['message'])

    def test_replace_only_same_source(self):
        self._zone(self.carrier, self.es, '35', source='manual')
        text = 'country_code,match_type,zip_pattern\nES,prefix,07\n'
        self._wizard(file=self._file(text), source='list').action_import()
        self._wizard(file=self._file(text), source='list').action_import()
        self.assertEqual(sorted(self.carrier.luumos_carrier_zone_ids.mapped('zip_pattern')),
                         ['07', '35'])

    def test_errors(self):
        with self.assertRaises(UserError):
            self._wizard(file=self._file('zip,carrier\n1,2\n')).action_import()
        with self.assertRaises(UserError):
            self._wizard(file=self._file(
                'country_code,match_type,zip_pattern\nES,fuzzy,07\n')).action_import()
        with self.assertRaises(UserError):
            self._wizard(file=self._file(
                'country_code,match_type,zip_from\nES,range,1\n')).action_import()
        with self.assertRaises(UserError):
            self._wizard(source_type='file').action_import()
        with self.assertRaises(UserError):
            self._wizard(file=self._file('country_code,match_type\n')).action_import()

    def test_windows_encoding(self):
        text = 'country_code,match_type,zip_pattern,note\nFR,prefix,20,Île\n'
        wizard = self._wizard(file=base64.b64encode(text.encode('cp1252')).decode(), source='fr')
        wizard.action_import()
        self.assertEqual(self.carrier.luumos_carrier_zone_ids.note, 'Île')
