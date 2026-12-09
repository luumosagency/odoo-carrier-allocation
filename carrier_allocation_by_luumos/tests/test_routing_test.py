# -*- coding: utf-8 -*-
import base64

from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import CarrierAllocationCase


@tagged('post_install', '-at_install')
class TestRoutingTestWizard(CarrierAllocationCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.domestic = cls._carrier('Domestic', [cls.de], sequence=10)
        cls.world = cls._carrier('World', [], sequence=30)

    def _wizard(self, **vals):
        return self.env['luumos.carrier.routing.test'].create(vals)

    def test_address(self):
        wizard = self._wizard(country_id=self.de.id, zip='10115')
        wizard.action_test()
        self.assertEqual(wizard.carrier_id, self.domestic)
        self.assertIn('Domestic', wizard.result_html)
        self.assertIn('World', wizard.result_html)

    def test_address_keyword(self):
        self.world.luumos_carrier_keywords = 'AMZ'
        wizard = self._wizard(country_id=self.de.id, order_name='AMZ-9')
        wizard.action_test()
        self.assertEqual(wizard.carrier_id, self.world)
        self.assertIn('keywords', wizard.result_html)

    def test_address_without_match(self):
        self.world.luumos_carrier_auto = False
        wizard = self._wizard(country_id=self.us.id)
        wizard.action_test()
        self.assertFalse(wizard.carrier_id)
        self.assertIn('No delivery method matches', wizard.result_html)

    def test_file(self):
        text = ('country_code,zip,expected_carrier,weight\n'
                'DE,10115,Domestic,1\n'
                'US,94107,World,\n'
                'US,10001,Domestic,x\n')
        wizard = self._wizard(mode='file', file=base64.b64encode(text.encode()).decode())
        wizard.action_test()
        self.assertIn('2 of 3', wizard.result_html)
        self.assertIn('10001', wizard.result_html)
        self.assertNotIn('94107', wizard.result_html)

    def test_file_all_ok_and_errors(self):
        wizard = self._wizard(mode='file', file=base64.b64encode(
            b'country_code,zip,expected_carrier\nDE,1,Domestic\n').decode())
        wizard.action_test()
        self.assertIn('All 1 rows', wizard.result_html)
        with self.assertRaises(UserError):
            self._wizard(mode='file').action_test()
        with self.assertRaises(UserError):
            self._wizard(mode='file', file=base64.b64encode(b'a,b\n1,2\n').decode()).action_test()

    def test_buttons_open_wizards(self):
        self.assertEqual(self.domestic.action_luumos_carrier_test_routing()['res_model'],
                         'luumos.carrier.routing.test')
        self.assertEqual(self.domestic.action_luumos_carrier_import_zones()['res_model'],
                         'luumos.carrier.zone.import')
