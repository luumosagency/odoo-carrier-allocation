# -*- coding: utf-8 -*-
import re

from odoo import _, api, fields, models

class DeliveryCarrier(models.Model):
    _inherit = 'delivery.carrier'

    luumos_carrier_auto = fields.Boolean(
        string='Use for Automatic Allocation',
        help='Outgoing transfers without a delivery method get the most '
             'specific automatic method that matches their destination, '
             'weight and operation type.')
    luumos_carrier_keywords = fields.Char(
        string='Order Name Keywords',
        help='Comma-separated words. A transfer whose sales order name '
             'contains one of them always gets this method, whatever the '
             'destination (for example the prefix of one sales channel).')
    luumos_carrier_picking_type_ids = fields.Many2many(
        'stock.picking.type',
        'luumos_carrier_picking_type_rel', 'carrier_id', 'picking_type_id',
        string='Operation Types',
        domain=[('code', '=', 'outgoing')],
        help='Only allocate this method on these operation types. Empty: '
             'every outgoing operation type.')
    luumos_carrier_min_weight = fields.Float(
        string='Min Weight',
        help='The method is not used below this weight. 0: no minimum.')
    luumos_carrier_zone_ids = fields.One2many(
        'luumos.carrier.zone', 'carrier_id', string='ZIP Areas',
        help='ZIP areas per country that this method serves or excludes. '
             'Once a method has ZIP areas, its ZIP prefixes on the '
             'Availability tab are ignored for allocation.')
    luumos_carrier_zone_count = fields.Integer(
        compute='_compute_luumos_carrier_zone_count', string='ZIP Area Count')

    @api.depends('luumos_carrier_zone_ids')
    def _compute_luumos_carrier_zone_count(self):
        counts = {
            carrier.id: count for carrier, count in self.env['luumos.carrier.zone']._read_group(
                [('carrier_id', 'in', self.ids)], ['carrier_id'], ['__count'])
        }
        for carrier in self:
            carrier.luumos_carrier_zone_count = counts.get(carrier.id, 0)

    def action_luumos_carrier_import_zones(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Import ZIP Areas'),
            'res_model': 'luumos.carrier.zone.import',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_carrier_id': self.id},
        }

    def action_luumos_carrier_test_routing(self):
        return self.env['luumos.carrier.routing.test'].action_open()

    # ------------------------------------------------------------------ #
    #  Matching helpers                                                  #
    # ------------------------------------------------------------------ #

    def _luumos_carrier_keyword_list(self):
        self.ensure_one()
        return [k.strip().lower()
                for k in re.split(r'[,\n]+', self.luumos_carrier_keywords or '')
                if k.strip()]

    def _luumos_carrier_matches_order_name(self, order_name):
        """True when ``order_name`` contains one of the method's keywords."""
        self.ensure_one()
        if not order_name:
            return False
        name = order_name.lower()
        return any(keyword in name for keyword in self._luumos_carrier_keyword_list())

    def _luumos_carrier_zip_prefix_matches(self, zip_code):
        """Odoo's own ZIP prefixes, read like the delivery module reads them.

        Each prefix is a regular expression anchored at the start of the ZIP,
        so ``100$`` matches only ``100``. A method without prefixes matches
        every ZIP.
        """
        self.ensure_one()
        prefixes = [p.strip() for p in self.zip_prefix_ids.mapped('name') if p and p.strip()]
        if not prefixes:
            return True
        code = (zip_code or '').strip().upper()
        if not code:
            return False
        return bool(re.match('|'.join('^(?:%s)' % p for p in prefixes), code))

    # ------------------------------------------------------------------ #
    #  Routing engine                                                    #
    # ------------------------------------------------------------------ #

    @api.model
    def _luumos_carrier_score_label(self, score):
        return {
            3: _('matches by ZIP area'),
            2: _('matches by state'),
            1: _('matches by country'),
            0: _('matches as the method with no destination limit'),
        }[score]

    @api.model
    def _luumos_carrier_candidates(self):
        """Every delivery method that takes part in automatic allocation."""
        return self.search(
            [('luumos_carrier_auto', '=', True)], order='sequence, id')

    @api.model
    def _luumos_carrier_rank(self, country=None, state=None, zip_code=None,
                             weight=0.0, picking_type=None):
        """Evaluate every automatic method for one destination.

        Returns one dict per method, in decision order: ``carrier``,
        ``eligible``, ``score`` (3 ZIP area, 2 state, 1 country, 0 no
        destination limit) and ``reason``. The first eligible entry is the
        method allocation picks; ties keep the methods' sequence.
        """
        country = country or self.env['res.country']
        state = state or self.env['res.country.state']
        zip_code = (zip_code or '').strip()
        zones_by_carrier = {}
        candidates = self._luumos_carrier_candidates()
        if country and candidates:
            for zone in self.env['luumos.carrier.zone'].search([
                    ('carrier_id', 'in', candidates.ids),
                    ('country_id', '=', country.id)]):
                zones_by_carrier.setdefault(zone.carrier_id.id, []).append(zone)
        carriers_with_zones = set()
        if candidates:
            carriers_with_zones = {
                carrier.id for [carrier] in self.env['luumos.carrier.zone']._read_group(
                    [('carrier_id', 'in', candidates.ids)], ['carrier_id'])
            }

        results = []
        for carrier in candidates:
            def skip(reason):
                results.append({'carrier': carrier, 'eligible': False,
                                'score': -1, 'reason': reason})
            if (picking_type and carrier.luumos_carrier_picking_type_ids
                    and picking_type not in carrier.luumos_carrier_picking_type_ids):
                skip(_('not used on operation type %s', picking_type.display_name))
                continue
            if carrier.luumos_carrier_min_weight and weight < carrier.luumos_carrier_min_weight:
                skip(_('below its minimum weight of %s', carrier.luumos_carrier_min_weight))
                continue
            if carrier.max_weight and weight > carrier.max_weight:
                skip(_('above its maximum weight of %s', carrier.max_weight))
                continue
            if carrier.state_ids and state not in carrier.state_ids:
                skip(_('limited to other states'))
                continue
            all_countries = not carrier.country_ids
            country_listed = bool(country) and country in carrier.country_ids
            if carrier.id in carriers_with_zones:
                here = zones_by_carrier.get(carrier.id, [])
                if any(z.kind == 'exclude' and z._matches(zip_code) for z in here):
                    skip(_('ZIP excluded by one of its ZIP areas'))
                    continue
                zone_serves = any(z.kind == 'serve' and z._matches(zip_code) for z in here)
                if not (all_countries or country_listed or zone_serves):
                    skip(_('does not serve this country or ZIP'))
                    continue
                zip_match = zone_serves
            else:
                if not (all_countries or country_listed):
                    skip(_('does not serve this country'))
                    continue
                if carrier.zip_prefix_ids and not carrier._luumos_carrier_zip_prefix_matches(zip_code):
                    skip(_('ZIP does not match its ZIP prefixes'))
                    continue
                zip_match = bool(carrier.zip_prefix_ids)
            if zip_match:
                score = 3
            elif carrier.state_ids:
                score = 2
            elif carrier.country_ids:
                score = 1
            else:
                score = 0
            results.append({
                'carrier': carrier, 'eligible': True, 'score': score,
                'reason': self._luumos_carrier_score_label(score),
            })
        # Stable sort: within one score the sequence order of the search stays.
        results.sort(key=lambda r: -r['score'])
        return results

    @api.model
    def _luumos_carrier_find(self, country=None, state=None, zip_code=None,
                             weight=0.0, picking_type=None):
        """The automatic method for a destination, or an empty recordset."""
        for result in self._luumos_carrier_rank(
                country=country, state=state, zip_code=zip_code,
                weight=weight, picking_type=picking_type):
            if result['eligible']:
                return result['carrier']
        return self.browse()

    @api.model
    def _luumos_carrier_find_by_keyword(self, order_name, picking_type=None):
        """The automatic method one of whose keywords is in ``order_name``."""
        if not order_name:
            return self.browse()
        for carrier in self._luumos_carrier_candidates().filtered('luumos_carrier_keywords'):
            if (picking_type and carrier.luumos_carrier_picking_type_ids
                    and picking_type not in carrier.luumos_carrier_picking_type_ids):
                continue
            if carrier._luumos_carrier_matches_order_name(order_name):
                return carrier
        return self.browse()
