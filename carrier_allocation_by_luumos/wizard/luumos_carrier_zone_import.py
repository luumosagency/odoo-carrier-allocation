# -*- coding: utf-8 -*-
import base64

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class LuumosCarrierZoneImport(models.TransientModel):
    _name = 'luumos.carrier.zone.import'
    _description = 'Import ZIP Areas'

    carrier_id = fields.Many2one(
        'delivery.carrier', string='Delivery Method', required=True, ondelete='cascade')
    source_type = fields.Selection(
        [('file', 'A CSV file'), ('eu_islands', 'The EU islands list (bundled)')],
        string='Import', required=True, default='file')
    file = fields.Binary(string='CSV File')
    filename = fields.Char()
    source = fields.Char(
        string='Source Name',
        help='Every imported entry carries this name. Importing again with the '
             'same name replaces those entries. Defaults to the file name.')
    replace_existing = fields.Boolean(
        string='Replace entries of this source', default=True)

    @api.onchange('source_type', 'filename')
    def _onchange_source_name(self):
        if self.source_type == 'eu_islands':
            self.source = 'EU Islands'
        elif self.filename:
            self.source = self.filename.rsplit('.', 1)[0]

    def _read_text(self):
        self.ensure_one()
        Zone = self.env['luumos.carrier.zone']
        if self.source_type == 'eu_islands':
            text, default_source = Zone._luumos_bundled_csv('eu_islands')
            return text, self.source or default_source
        if not self.file:
            raise UserError(_('Choose a CSV file to import.'))
        raw = base64.b64decode(self.file)
        for encoding in ('utf-8-sig', 'cp1252'):
            try:
                text = raw.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise UserError(_('The file is neither UTF-8 nor Windows-1252 text.'))
        source = self.source or (self.filename or '').rsplit('.', 1)[0] or _('Import')
        return text, source

    def action_import(self):
        self.ensure_one()
        Zone = self.env['luumos.carrier.zone']
        text, source = self._read_text()
        rows, unknown = Zone._luumos_parse_zone_csv(text)
        if not rows:
            raise UserError(_('The file has no ZIP areas to import.'))
        count = Zone._luumos_import_rows(
            self.carrier_id, rows, source, replace=self.replace_existing)
        message = _('%(count)s ZIP areas imported onto %(carrier)s.',
                    count=count, carrier=self.carrier_id.display_name)
        if unknown:
            message += ' ' + _('Skipped unknown country codes: %s.', ', '.join(sorted(unknown)))
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('ZIP areas'),
                'message': message,
                'type': 'warning' if unknown else 'success',
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
