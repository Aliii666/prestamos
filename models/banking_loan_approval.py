# -*- coding: utf-8 -*-
from odoo import models, fields, api

# TODO: versión inicial básica.  Debe ser refactorizada para soportar un flujo
# flexible de aprobación.  Ya que cada caja de ahorro y crédito puede tener un
# proceso diferente de aprobación.

class BankingLoanApproval(models.Model):
    _name = 'banking.loan.approval'
    _description = 'Aprobación de Préstamo'
    _order = 'sequence'

    company_id = fields.Many2one(
        'res.company',
        related='loan_id.company_id',
        store=True,
        index=True
    )
    loan_id = fields.Many2one(
        'banking.loan',
        string='Préstamo',
        required=True,
        ondelete='cascade',
        domain="[('company_id', '=', company_id)]"
    )
    sequence = fields.Integer(string='Secuencia')
    approver_id = fields.Many2one('res.users', string='Aprobador', required=True)
    approval_date = fields.Datetime(string='Fecha de Aprobación')
    state = fields.Selection([
        ('pending', 'Pendiente'),
        ('approved', 'Aprobado'),
        ('rejected', 'Rechazado')
    ], string='Estado', default='pending')
    notes = fields.Text(string='Notas')
    can_approve = fields.Boolean(string='Puede Aprobar', compute='_compute_can_approve')

    @api.depends('approver_id')
    def _compute_can_approve(self):
        for record in self:
            record.can_approve = record.approver_id == self.env.user

    def action_approve(self):
        """Approve this step"""
        self.ensure_one()
        self.write({
            'state': 'approved',
            'approval_date': fields.Datetime.now(),
        })
        self._notify_next_approver()

    def action_reject(self):
        """Reject loan at this step"""
        self.ensure_one()
        self.write({'state': 'rejected'})
        self.loan_id.action_reject()

    def _notify_next_approver(self):
        """Send notification to next approver"""
        # Implement notification logic
        pass
