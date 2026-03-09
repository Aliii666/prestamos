# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class LoanPrepaymentWizard(models.TransientModel):
    _name = 'banking.loan.prepayment.wizard'
    _description = 'Wizard de Abono Extraordinario de Capital'

    loan_id = fields.Many2one(
        'banking.loan',
        string='Préstamo',
        required=True,
        readonly=True,
    )
    currency_id = fields.Many2one(
        'res.currency',
        related='loan_id.currency_id',
        readonly=True,
    )

    # Saldo pendiente (informativo, calculado en tiempo real)
    current_balance = fields.Monetary(
        string='Saldo Pendiente',
        currency_field='currency_id',
        compute='_compute_current_balance',
        store=False,
    )

    amount = fields.Monetary(
        string='Monto del Abono',
        currency_field='currency_id',
        required=True,
    )

    scenario = fields.Selection([
        ('reduce_quota', 'Reducir cuota (mantener número de meses)'),
        ('reduce_time', 'Reducir tiempo (mantener cuota/capital original)'),
    ], string='Escenario de Recálculo', required=True, default='reduce_quota')

    date = fields.Date(
        string='Fecha del Abono',
        required=True,
        default=fields.Date.today,
    )

    @api.depends('loan_id')
    def _compute_current_balance(self):
        for rec in self:
            pending = rec.loan_id.payment_ids.filtered(
                lambda p: p.active and p.state in ['scheduled', 'overdue']
                and p.line_type == 'quota'
            )
            rec.current_balance = sum(pending.mapped('principal_amount'))

    def action_confirm(self):
        """Valida y ejecuta el abono de capital."""
        self.ensure_one()

        if not self.loan_id:
            raise UserError(_('Debe seleccionar un préstamo.'))

        if self.amount <= 0:
            raise UserError(_('El monto del abono debe ser mayor a cero.'))

        if self.amount >= self.current_balance:
            raise UserError(_(
                'El monto del abono (%.2f) debe ser menor al saldo pendiente (%.2f).\n'
                'Para cancelar el préstamo por completo use el proceso de liquidación.'
            ) % (self.amount, self.current_balance))

        self.loan_id.apply_prepayment(
            amount=self.amount,
            scenario=self.scenario,
            date=self.date,
        )

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Abono aplicado'),
                'message': _(
                    'Se registró el abono de %.2f y se recalculó la tabla de amortización.'
                ) % self.amount,
                'type': 'success',
                'sticky': False,
            },
        }
