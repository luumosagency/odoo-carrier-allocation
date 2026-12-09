# -*- coding: utf-8 -*-
import base64
import csv
import io

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class LuumosCarrierRoutingTest(models.TransientModel):
    """Which delivery method would an address get, and why.

    Nothing is created or changed: the routing engine is evaluated for the
    address on the form, or for every row of a CSV file of expected results.
    """
    _name = 'luumos.carrier.routing.test'
    _description = 'Test Carrier Routing'

    mode = fields.Selection(
        [('address', 'One address'), ('file', 'A file of expected results')],
        default='address', required=True)
    country_id = fields.Many2one('res.country', string='Country')
    state_id = fields.Many2one(
        'res.country.state', string='State', domain="[('country_id', '=', country_id)]")
    zip = fields.Char(string='ZIP')
    weight = fields.Float(string='Weight')
    picking_type_id = fields.Many2one(
        'stock.picking.type', string='Operation Type', domain=[('code', '=', 'outgoing')])
    order_name = fields.Char(
        string='Order Name', help='Fill in to test the order name keywords too.')
    file = fields.Binary(string='CSV File')
    filename = fields.Char()
    carrier_id = fields.Many2one('delivery.carrier', string='Result', readonly=True)
    result_html = fields.Html(string='Details', readonly=True, sanitize=False)
    tested = fields.Boolean(readonly=True)

    @api.model
    def action_open(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Test Carrier Routing'),
            'res_model': self._name,
            'view_mode': 'form',
            'target': 'new',
        }

    def _reopen(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Test Carrier Routing'),
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def action_test(self):
        self.ensure_one()
        if self.mode == 'file':
            self._test_file()
        else:
            self._test_address()
        self.tested = True
        return self._reopen()

    def _test_address(self):
        Carrier = self.env['delivery.carrier']
        keyword_carrier = Carrier._luumos_carrier_find_by_keyword(
            self.order_name, self.picking_type_id)
        ranking = Carrier._luumos_carrier_rank(
            country=self.country_id, state=self.state_id, zip_code=self.zip,
            weight=self.weight, picking_type=self.picking_type_id)
        chosen = keyword_carrier or next(
            (r['carrier'] for r in ranking if r['eligible']), Carrier.browse())
        self.carrier_id = chosen
        if keyword_carrier:
            head = _('%(carrier)s, because the order name contains one of its keywords.',
                     carrier=keyword_carrier.display_name)
        elif chosen:
            head = _('%(carrier)s.', carrier=chosen.display_name)
        else:
            head = _('No delivery method matches: the transfer would be flagged and '
                     'its responsible user would get a To-Do.')
        rows = Markup('').join(
            Markup('<tr class="%s"><td>%s</td><td>%s</td></tr>') % (
                'fw-bold' if r['carrier'] == chosen else ('text-muted' if not r['eligible'] else ''),
                r['carrier'].display_name, r['reason'])
            for r in ranking)
        if not ranking:
            rows = Markup('<tr><td colspan="2">%s</td></tr>') % _(
                'No delivery method is set to Use for Automatic Allocation yet.')
        self.result_html = (
            Markup('<p><b>%s</b></p><table class="table table-sm"><thead><tr>'
                   '<th>%s</th><th>%s</th></tr></thead><tbody>%s</tbody></table>') % (
                head, _('Delivery Method'), _('Decision'), rows))

    def _test_file(self):
        if not self.file:
            raise UserError(_('Choose a CSV file with the columns country_code, zip '
                              'and expected_carrier.'))
        text = base64.b64decode(self.file).decode('utf-8-sig', errors='replace')
        reader = csv.DictReader(io.StringIO(text))
        header = [h.strip() for h in (reader.fieldnames or [])]
        if not {'country_code', 'zip', 'expected_carrier'} <= set(header):
            raise UserError(_('The file needs the columns country_code, zip and '
                              'expected_carrier (and optionally weight).'))
        Carrier = self.env['delivery.carrier']
        countries = {c.code.upper(): c for c in self.env['res.country'].search([])}
        total, mismatches = 0, []
        for raw in reader:
            row = {(k or '').strip(): (v or '').strip() for k, v in raw.items()}
            if not any(row.values()):
                continue
            total += 1
            country = countries.get(row.get('country_code', '').upper())
            try:
                weight = float(row.get('weight') or 0.0)
            except ValueError:
                weight = 0.0
            got = Carrier._luumos_carrier_find(
                country=country, zip_code=row.get('zip'), weight=weight,
                picking_type=self.picking_type_id) if country else Carrier.browse()
            got_name = got.name if got else _('none')
            if got_name != row.get('expected_carrier'):
                mismatches.append((row.get('country_code'), row.get('zip'),
                                   row.get('expected_carrier'), got_name))
        self.carrier_id = False
        if not mismatches:
            self.result_html = Markup('<p class="text-success"><b>%s</b></p>') % _(
                'All %(total)s rows get the expected delivery method.', total=total)
            return
        rows = Markup('').join(
            Markup('<tr><td>%s</td><td>%s</td><td>%s</td><td><b>%s</b></td></tr>') % m
            for m in mismatches)
        self.result_html = Markup(
            '<p><b>%s</b></p><table class="table table-sm"><thead><tr><th>%s</th>'
            '<th>%s</th><th>%s</th><th>%s</th></tr></thead><tbody>%s</tbody></table>') % (
            _('%(ok)s of %(total)s rows get the expected delivery method.',
              ok=total - len(mismatches), total=total),
            _('Country'), _('ZIP'), _('Expected'), _('Got'), rows)
