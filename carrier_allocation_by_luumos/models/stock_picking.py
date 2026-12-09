# -*- coding: utf-8 -*-
from odoo import _, api, fields, models

TRIGGER_FIELDS = {'state', 'picking_type_id', 'partner_id', 'shipping_weight',
                  'weight', 'carrier_id'}


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    luumos_carrier_failed = fields.Boolean(
        string='Carrier Allocation Failed', readonly=True, copy=False)
    luumos_carrier_failure_reason = fields.Char(
        string='Carrier Allocation Failure', readonly=True, copy=False)
    luumos_carrier_locked = fields.Boolean(
        string='Delivery Method Locked', copy=False,
        help='The delivery method was chosen on purpose (for example by the '
             'customer at checkout). Automatic allocation never changes it, '
             'also not on a split or backorder.')

    @api.model_create_multi
    def create(self, vals_list):
        pickings = super().create(vals_list)
        if not self.env.context.get('luumos_carrier_skip'):
            pickings._luumos_carrier_allocate()
        backorders = pickings.filtered('backorder_id')
        if backorders:
            backorders._luumos_carrier_log_backorder()
        return pickings

    def write(self, vals):
        old_carriers = {p.id: p.carrier_id for p in self} if 'carrier_id' in vals else {}
        old_backorders = {p.id: p.backorder_id for p in self} if vals.get('backorder_id') else {}
        res = super().write(vals)
        if self.env.context.get('luumos_carrier_skip'):
            return res
        if vals.get('carrier_id'):
            # Set by hand (or by another module): keep it and say so.
            for picking in self:
                old = old_carriers.get(picking.id)
                if old != picking.carrier_id:
                    picking._luumos_carrier_log_manual(old, picking.carrier_id)
            self.filtered('luumos_carrier_failed').with_context(luumos_carrier_skip=True).write({
                'luumos_carrier_failed': False,
                'luumos_carrier_failure_reason': False,
            })
        elif TRIGGER_FIELDS.intersection(vals):
            self._luumos_carrier_allocate()
        if old_backorders:
            self.filtered(
                lambda p: p.backorder_id and old_backorders.get(p.id) != p.backorder_id
            )._luumos_carrier_log_backorder()
        return res

    def _create_backorder(self, backorder_moves=None):
        backorders = super()._create_backorder(backorder_moves=backorder_moves)
        if backorders:
            (backorders | backorders.backorder_id)._luumos_carrier_reallocate(
                reason='split')
        return backorders

    def action_confirm(self):
        res = super().action_confirm()
        self._luumos_carrier_allocate()
        return res

    def action_assign(self):
        res = super().action_assign()
        self._luumos_carrier_allocate()
        return res

    def action_luumos_carrier_reallocate(self):
        """Button / list action: route the selected transfers again now."""
        pickings = self.filtered(lambda p: p._luumos_carrier_applicable())
        pickings._luumos_carrier_reallocate(reason='manual')
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Carrier allocation'),
                'message': _(
                    '%(done)s of %(total)s transfer(s) routed again. Locked, '
                    'done and cancelled transfers and receipts were left alone.',
                    done=len(pickings.filtered(lambda p: not p.luumos_carrier_locked)),
                    total=len(self)),
                'type': 'success',
                'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'},
            },
        }

    # ------------------------------------------------------------------ #
    #  Allocation                                                        #
    # ------------------------------------------------------------------ #

    def _luumos_carrier_applicable(self):
        """Outgoing and not yet done or cancelled."""
        self.ensure_one()
        code = self.picking_type_code or self.picking_type_id.code
        return code == 'outgoing' and self.state in ('confirmed', 'waiting', 'assigned')

    def _luumos_carrier_allocate(self):
        """Give each open outgoing transfer without a method its method."""
        force = self.env.context.get('luumos_carrier_force')
        for picking in self:
            if picking.luumos_carrier_locked or not picking._luumos_carrier_applicable():
                continue
            keyword_carrier = self.env['delivery.carrier']._luumos_carrier_find_by_keyword(
                picking._luumos_carrier_order_name(), picking.picking_type_id)
            if keyword_carrier:
                picking._luumos_carrier_apply(keyword_carrier)
                continue
            if picking.carrier_id and not force:
                continue
            carrier = picking._luumos_carrier_find()
            if carrier:
                picking._luumos_carrier_apply(carrier)
            else:
                picking._luumos_carrier_mark_failed()

    def _luumos_carrier_reallocate(self, reason='split'):
        """Route again, replacing the current method; locked transfers stay."""
        pickings = self.filtered(
            lambda p: not p.luumos_carrier_locked and p._luumos_carrier_applicable())
        if not pickings:
            return
        pickings.with_context(
            luumos_carrier_force=True,
            luumos_carrier_clear=True,
            luumos_carrier_move_weight=True,
            luumos_carrier_quiet=True,
        )._luumos_carrier_allocate()
        pickings._luumos_carrier_log_reallocation(reason)

    def _luumos_carrier_order_name(self):
        """The name the order name keywords are matched against."""
        self.ensure_one()
        return self.sale_id.name or self.origin or ''

    def _luumos_carrier_weight(self):
        self.ensure_one()
        if self.env.context.get('luumos_carrier_move_weight'):
            return self._luumos_carrier_move_weight()
        return self.weight or self.shipping_weight or 0.0

    def _luumos_carrier_move_weight(self):
        """Weight from the move quantities, for a transfer that was just split."""
        self.ensure_one()
        total = 0.0
        for move in self.move_ids.filtered('product_id'):
            qty = move.product_uom._compute_quantity(move.product_uom_qty, move.product_id.uom_id)
            total += (move.product_id.weight or 0.0) * qty
        return total or self.weight or self.shipping_weight or 0.0

    def _luumos_carrier_find(self):
        self.ensure_one()
        partner = self.partner_id
        return self.env['delivery.carrier']._luumos_carrier_find(
            country=partner.country_id, state=partner.state_id, zip_code=partner.zip,
            weight=self._luumos_carrier_weight(), picking_type=self.picking_type_id)

    def _luumos_carrier_apply(self, carrier):
        self.ensure_one()
        old = self.carrier_id
        self.with_context(luumos_carrier_skip=True).write({
            'carrier_id': carrier.id,
            'luumos_carrier_failed': False,
            'luumos_carrier_failure_reason': False,
        })
        if old != carrier and not self.env.context.get('luumos_carrier_quiet'):
            if old:
                body = _('Delivery method allocated: %(new)s (was %(old)s).',
                         new=carrier.display_name, old=old.display_name)
            else:
                body = _('Delivery method allocated: %(new)s.', new=carrier.display_name)
            self._luumos_carrier_post(body)

    def _luumos_carrier_failure_text(self):
        self.ensure_one()
        partner = self.partner_id
        return _(
            'No delivery method matched (country: %(country)s, ZIP: %(zip)s, '
            'weight: %(weight).2f).',
            country=partner.country_id.display_name or _('none'),
            zip=partner.zip or _('none'),
            weight=self._luumos_carrier_weight())

    def _luumos_carrier_mark_failed(self):
        self.ensure_one()
        reason = self._luumos_carrier_failure_text()
        if self.luumos_carrier_failed and self.luumos_carrier_failure_reason == reason:
            return
        vals = {'luumos_carrier_failed': True, 'luumos_carrier_failure_reason': reason}
        if self.env.context.get('luumos_carrier_clear'):
            vals['carrier_id'] = False
        self.with_context(luumos_carrier_skip=True).write(vals)
        self._luumos_carrier_post(_('Carrier allocation failed: %s', reason))
        self._luumos_carrier_schedule_todo(reason)

    def _luumos_carrier_schedule_todo(self, reason):
        """A To-Do for the transfer's responsible user, once per reason."""
        self.ensure_one()
        if not self.user_id:
            return
        todo = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
        if not todo:
            return
        note = _('Carrier allocation failed: %s', reason)
        existing = self.activity_ids.filtered(
            lambda a: a.activity_type_id == todo and a.user_id == self.user_id
            and a.summary == _('Choose a delivery method'))
        if existing:
            return
        self.activity_schedule(
            activity_type_id=todo.id, user_id=self.user_id.id,
            summary=_('Choose a delivery method'), note=note)

    def _luumos_carrier_post(self, body):
        root = self.env.ref('base.partner_root', raise_if_not_found=False)
        for picking in self:
            picking.message_post(body=body, author_id=root.id if root else None)

    def _luumos_carrier_log_manual(self, old, new):
        self.ensure_one()
        if not new:
            return
        if old:
            body = _('Delivery method changed by hand from %(old)s to %(new)s.',
                     old=old.display_name, new=new.display_name)
        else:
            body = _('Delivery method set by hand to %(new)s.', new=new.display_name)
        self.message_post(body=body)

    def _luumos_carrier_log_reallocation(self, reason):
        for picking in self:
            if picking.carrier_id:
                if reason == 'split':
                    body = _('Delivery method routed again after a split: %(carrier)s.',
                             carrier=picking.carrier_id.display_name)
                else:
                    body = _('Delivery method routed again: %(carrier)s.',
                             carrier=picking.carrier_id.display_name)
                picking._luumos_carrier_post(body)

    def _luumos_carrier_log_backorder(self):
        for backorder in self.filtered('backorder_id'):
            backorder._luumos_carrier_post(_(
                'Backorder of %(origin)s.', origin=backorder.backorder_id.display_name))
