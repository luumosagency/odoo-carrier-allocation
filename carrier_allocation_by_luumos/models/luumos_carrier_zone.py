# -*- coding: utf-8 -*-
import csv
import io
import logging
import os

from odoo import _, api, fields, models, tools
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

ZONE_CSV_COLUMNS = ('country_code', 'match_type', 'zip_pattern', 'zip_from',
                    'zip_to', 'kind')
BUNDLED_LISTS = {
    'eu_islands': ('eu_islands.csv', 'EU Islands'),
}


class LuumosCarrierZone(models.Model):
    """A ZIP area of one country that a delivery method serves or excludes.

    A ``serve`` zone that matches the destination makes the delivery method
    eligible there (even in a country it does not list) and ranks it above
    state- and country-level matches. An ``exclude`` zone drops it.
    """
    _name = 'luumos.carrier.zone'
    _description = 'Delivery Method ZIP Area'
    _order = 'carrier_id, country_id, id'

    carrier_id = fields.Many2one(
        'delivery.carrier', string='Delivery Method', required=True,
        ondelete='cascade', index=True)
    country_id = fields.Many2one(
        'res.country', string='Country', required=True, index=True)
    match_type = fields.Selection(
        [('exact', 'Exact'), ('prefix', 'Prefix'), ('range', 'Range')],
        string='Match', required=True, default='prefix',
        help='Exact: the ZIP equals the code. Prefix: the ZIP starts with it. '
             'Range: the ZIP lies between From and To (compared as numbers '
             'when all three are digits, otherwise alphabetically).')
    zip_pattern = fields.Char(
        string='ZIP / Prefix', help='Used by Exact and Prefix.')
    zip_from = fields.Char(string='ZIP From', help='Used by Range.')
    zip_to = fields.Char(string='ZIP To', help='Used by Range.')
    kind = fields.Selection(
        [('serve', 'Serve'), ('exclude', 'Exclude')],
        string='Kind', required=True, default='serve',
        help='Serve: addresses in this area get this delivery method first. '
             'Exclude: this delivery method is never used for them.')
    source = fields.Char(
        string='Source',
        help='Where the entry comes from, for example the name of the file '
             'it was imported from. A new import replaces the entries of the '
             'same source.')
    note = fields.Char(string='Note')
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ('match_fields_set',
         "CHECK ((match_type = 'range' AND zip_from IS NOT NULL AND zip_to IS NOT NULL)"
         " OR (match_type != 'range' AND zip_pattern IS NOT NULL))",
         'Set the ZIP / Prefix for Exact and Prefix areas, or both ZIP From '
         'and ZIP To for a Range.'),
    ]

    def init(self):
        tools.create_index(
            self.env.cr, 'luumos_carrier_zone_carrier_country_idx',
            self._table, ['carrier_id', 'country_id'])

    @api.depends('country_id', 'match_type', 'zip_pattern', 'zip_from', 'zip_to')
    def _compute_display_name(self):
        for zone in self:
            if zone.match_type == 'range':
                area = '%s-%s' % (zone.zip_from or '', zone.zip_to or '')
            elif zone.match_type == 'prefix':
                area = '%s*' % (zone.zip_pattern or '')
            else:
                area = zone.zip_pattern or ''
            zone.display_name = '%s %s' % (zone.country_id.code or '', area)

    @staticmethod
    def _luumos_normalize_zip(zip_code):
        return (zip_code or '').strip().upper()

    def _matches(self, zip_code):
        """Return True when ``zip_code`` lies in this area."""
        self.ensure_one()
        code = self._luumos_normalize_zip(zip_code)
        if not code:
            return False
        if self.match_type == 'exact':
            pattern = self._luumos_normalize_zip(self.zip_pattern)
            return bool(pattern) and code == pattern
        if self.match_type == 'prefix':
            pattern = self._luumos_normalize_zip(self.zip_pattern)
            return bool(pattern) and code.startswith(pattern)
        if self.match_type == 'range':
            low = self._luumos_normalize_zip(self.zip_from)
            high = self._luumos_normalize_zip(self.zip_to)
            if not low or not high:
                return False
            if low.isdigit() and high.isdigit() and code.isdigit():
                return int(low) <= int(code) <= int(high)
            return low <= code <= high
        return False

    # ------------------------------------------------------------------ #
    #  Import                                                            #
    # ------------------------------------------------------------------ #

    @api.model
    def _luumos_bundled_csv(self, key):
        """Return (text, source tag) of a list shipped with the module."""
        filename, source = BUNDLED_LISTS[key]
        path = os.path.join(os.path.dirname(__file__), '..', 'data', filename)
        with open(path, encoding='utf-8') as handle:
            return handle.read(), source

    @api.model
    def _luumos_parse_zone_csv(self, text):
        """Parse zone rows from CSV text.

        Columns: ``country_code`` (ISO 3166 alpha-2), ``match_type``
        (exact, prefix or range), ``zip_pattern``, ``zip_from``, ``zip_to``
        and optional ``kind`` (serve or exclude, default serve) and ``note``.
        Returns ``(rows, unknown_countries)``; raises a UserError naming the
        line of the first invalid row.
        """
        reader = csv.DictReader(io.StringIO(text.lstrip('﻿')))
        header = [h.strip() for h in (reader.fieldnames or [])]
        missing = [c for c in ('country_code', 'match_type') if c not in header]
        if missing:
            raise UserError(_(
                'The file has no %(columns)s column. Expected columns: %(expected)s.',
                columns=', '.join(missing), expected=', '.join(ZONE_CSV_COLUMNS)))
        countries = {c.code.upper(): c.id for c in self.env['res.country'].search([])}
        rows, unknown = [], set()
        for line, raw in enumerate(reader, start=2):
            row = {(k or '').strip(): (v or '').strip() for k, v in raw.items()}
            if not any(row.values()):
                continue
            code = row.get('country_code', '').upper()
            if code not in countries:
                unknown.add(code or '?')
                continue
            match_type = row.get('match_type', '').lower()
            kind = (row.get('kind') or 'serve').lower()
            if match_type not in ('exact', 'prefix', 'range'):
                raise UserError(_(
                    'Line %(line)s: match type "%(value)s" is not exact, prefix or range.',
                    line=line, value=row.get('match_type', '')))
            if kind not in ('serve', 'exclude'):
                raise UserError(_(
                    'Line %(line)s: kind "%(value)s" is not serve or exclude.',
                    line=line, value=row.get('kind', '')))
            if match_type == 'range':
                if not (row.get('zip_from') and row.get('zip_to')):
                    raise UserError(_(
                        'Line %(line)s: a range needs zip_from and zip_to.', line=line))
            elif not row.get('zip_pattern'):
                raise UserError(_(
                    'Line %(line)s: %(type)s needs zip_pattern.', line=line, type=match_type))
            rows.append({
                'country_id': countries[code],
                'match_type': match_type,
                'zip_pattern': row.get('zip_pattern') or False,
                'zip_from': row.get('zip_from') or False,
                'zip_to': row.get('zip_to') or False,
                'kind': kind,
                'note': row.get('note') or False,
            })
        return rows, unknown

    @api.model
    def _luumos_import_rows(self, carrier, rows, source, replace=True, batch_size=1000):
        """Create ``rows`` as zones of ``carrier`` tagged with ``source``.

        With ``replace`` the carrier's existing zones of the same source are
        removed first, so importing the same list again does not duplicate it.
        Returns the number of zones created.
        """
        if replace and source:
            self.with_context(active_test=False).search([
                ('carrier_id', '=', carrier.id), ('source', '=', source),
            ]).unlink()
        created = 0
        for start in range(0, len(rows), batch_size):
            batch = [dict(row, carrier_id=carrier.id, source=source or False)
                     for row in rows[start:start + batch_size]]
            created += len(self.create(batch))
        _logger.info("Imported %s ZIP areas (%s) onto %s",
                     created, source, carrier.display_name)
        return created
