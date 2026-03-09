# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime


class BankingTransaction(models.Model):
    _name = 'banking.transaction'
    _description = 'Transacción Bancaria'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    company_id = fields.Many2one(
        'res.company',
        string='Compañía',
        related='account_id.company_id',
        store=True,
        index=True
    )
    name = fields.Char(
        string='Referencia',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('Nuevo')
    )
    date = fields.Datetime(
        string='Fecha',
        required=True,
        default=fields.Datetime.now,
        tracking=True
    )

    account_id = fields.Many2one(
        'banking.account',
        string='Cuenta',
        required=True,
        domain="[('state', '=', 'active')]",
        tracking=True
    )

    transaction_type = fields.Selection([
        ('deposit', 'Depósito'),
        ('withdrawal', 'Retiro'),
        ('transfer', 'Transferencia Salida'),
        ('transfer_in', 'Transferencia Entrada'),
        ('interest', 'Interés'),
        ('fee', 'Comisión'),
        ('loan_disbursement', 'Desembolso de Préstamo'),
        ('loan_payment', 'Pago de Préstamo'),
        ('capital_prepayment', 'Abono de Capital'),
        ('contribution', 'Aportes'),
    ], string='Tipo', required=True, tracking=True)

    amount = fields.Monetary(
        string='Monto',
        required=True,
        currency_field='currency_id',
        tracking=True
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Moneda',
        related='account_id.currency_id',
        store=True
    )

    destination_account_id = fields.Many2one(
        'banking.account',
        string='Cuenta Destino',
        domain="[('company_id', '=', company_id), ('state', '=', 'active')]"
    )

    description = fields.Text(string='Descripción')
    reference = fields.Char(string='Referencia Externa')

    move_id = fields.Many2one(
        'account.move',
        string='Asiento Contable',
        readonly=True,
        copy=False
    )

    # Relación para evitar duplicar aportes al publicar
    contribution_ids = fields.Many2many(
        comodel_name='banking.contribution',
        relation='banking_transaction_contribution_rel',
        column1='transaction_id',
        column2='contribution_id',
        string='Aportes',
        copy=False,
        help="Aportes relacionados a esta transacción (un pago puede cubrir varios aportes)."
    )

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('posted', 'Publicado'),
        ('cancelled', 'Cancelado')
    ], string='Estado', default='draft', tracking=True)

    partner_id = fields.Many2one(
        'res.partner',
        related='account_id.partner_id',
        string='Cliente',
        store=True
    )

   
    # Esto NO es res.company. Es res.partner (empresa/Institución).
    institution_id = fields.Many2one(
        'res.partner',
        string='Compañia',
        related='partner_id.parent_id',
        store=True,
        readonly=True
    )

    
    # Para la vista cuando quieras mostrar solo el nombre del contacto.
    customer_name = fields.Char(
        string='Cliente',
        related='partner_id.name',
        store=True,
        readonly=True
    )

    user_id = fields.Many2one(
        'res.users',
        string='Usuario',
        default=lambda self: self.env.user
    )
    loan_id = fields.Many2one(
        'banking.loan',
        string='Préstamo Relacionado',
        domain="[('company_id', '=', company_id)]"
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('Nuevo')) == _('Nuevo'):
                vals['name'] = self.env['ir.sequence'].next_by_code('banking.transaction') or _('Nuevo')
        return super().create(vals_list)

    @api.constrains('account_id', 'destination_account_id', 'company_id')
    def _check_transfer_same_company(self):
        for record in self:
            if record.transaction_type == 'transfer' and record.destination_account_id:
                if record.account_id.company_id != record.destination_account_id.company_id:
                    raise ValidationError(_('La transferencia debe ser entre cuentas de la misma compañía.'))

    def action_post(self):
        """Post transaction and create account move"""
        for record in self:
            if record.state == 'posted':
                raise UserError(_('La transacción ya está publicada.'))

            # Validación de configuración contable de la compañía antes de publicar
            # (solo aplica a tipos que dependen de Caja/Préstamos/Intereses)
            # TODO: desdocumentar estas líneas al iniciar pruebas contables
            #  if record.transaction_type in ['interest', 'fee', 'loan_disbursement', 'loan_payment']:
            #      record.company_id.caja_ahorro_check_accounts_configured()
            record._validate_transaction()
            move = record._create_account_move()
            record.write({
                'state': 'posted',
                'move_id': move.id,
            })

            # Si la transacción es Aportes:
            # - Si ya seleccionaron aportes, no crea nada.
            # - Si no seleccionaron, genera 1 aporte y lo vincula.
            if record.transaction_type == 'contribution':
                if not record.contribution_ids:
                    contribution_date = record.date.date() if isinstance(record.date, datetime) else record.date
                    contrib = self.env['banking.contribution'].create({
                        'company_id': record.company_id.id,
                        'partner_id': record.partner_id.id,
                        'date': contribution_date,
                        'amount': record.amount,
                        'type_': 'normal',
                    })
                    record.contribution_ids = [(6, 0, [contrib.id])]


            if record.transaction_type == 'transfer' and record.destination_account_id:
                self.create({
                    'account_id': record.destination_account_id.id,
                    'transaction_type': 'transfer_in',
                    'amount': record.amount,
                    'description': f'Transferencia desde {record.account_id.name}',
                    'reference': record.name,
                    'state': 'posted',
                })

    def action_cancel(self):
        """Cancel transaction and reverse account move"""
        for record in self:
            if record.state == 'cancelled':
                raise UserError(_('La transacción ya está cancelada.'))

            if record.move_id:
                record.move_id.button_cancel()
                record.move_id.unlink()

            record.write({'state': 'cancelled'})

    def _validate_transaction(self):
        """Validate transaction before posting"""
        self.ensure_one()

        if self.transaction_type in ['withdrawal', 'transfer', 'fee', 'loan_payment', 'capital_prepayment']:
            self.account_id.check_sufficient_funds(self.amount)

        if self.transaction_type == 'transfer' and not self.destination_account_id:
            raise UserError(_('Se requiere cuenta de destino para transferencias.'))

        # Validación: si se seleccionan aportes, deben ser del mismo socio y compañía
        if self.transaction_type == 'contribution' and self.contribution_ids:
            bad = self.contribution_ids.filtered(
                lambda c: c.company_id != self.company_id or c.partner_id != self.partner_id
            )
            if bad:
                raise UserError(_(
                    "Los aportes seleccionados deben pertenecer a la misma compañía y al mismo socio."
                ))

    def _prepare_account_move_vals(self):
        """Prepare values for account move"""
        self.ensure_one()

        company = self.company_id

        # Comportamiento original
        if self.transaction_type in ['deposit', 'transfer_in', 'interest', 'loan_disbursement', 'contribution']:
            debit_account = self.account_id.debit_account_id
            credit_account = self.account_id.credit_account_id
        else:
            debit_account = self.account_id.credit_account_id
            credit_account = self.account_id.debit_account_id

        if self.transaction_type == 'loan_disbursement':
            debit_account = company.disbursement_account_id or debit_account

        elif self.transaction_type == 'loan_payment':

            credit_account = company.loan_debit_account_id or credit_account

        elif self.transaction_type == 'interest':

            credit_account = company.interest_income_account_id or credit_account

        elif self.transaction_type == 'fee':

            debit_account = company.interest_expense_account_id or debit_account

        return {
        'journal_id': self.account_id.account_journal_id.id,
        'date': self.date.date() if isinstance(self.date, datetime) else self.date,
        'ref': self.name,
        'company_id': self.company_id.id,
        'line_ids': [
            (0, 0, {
                'account_id': debit_account.id,
                'debit': self.amount,
                'credit': 0.0,
                'partner_id': self.partner_id.id,
                'name': self.description or self.name,
            }),
            (0, 0, {
                'account_id': credit_account.id,
                'debit': 0.0,
                'credit': self.amount,
                'partner_id': self.partner_id.id,
                'name': self.description or self.name,
            }),
        ],
    }


    def _create_account_move(self):
        """Create and post accounting entry"""
        self.ensure_one()
        move_vals = self._prepare_account_move_vals()
        move = self.env['account.move'].create(move_vals)
        move.action_post()
        return move
