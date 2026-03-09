# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class BankingAccount(models.Model):
    _name = 'banking.account'
    _description = 'Cuenta Bancaria'
    _inherit = ['mail.thread', 'mail.activity.mixin']  # necesario para logs de autitoria.
    _rec_names_search = ['name', 'partner_id']
    _order = 'name desc'

    company_id = fields.Many2one(
        'res.company',
        string='Compañía',
        required=True,
        default=lambda self: self.env.company,
        index=True
    )
    name = fields.Char(
        string='Número de Cuenta',
        required=True,
        readonly=True,
        default='New',
        tracking=True
    )
    partner_id = fields.Many2one('res.partner', string='Socio', required=True,
        tracking=True, domain="[('eps_customer', '=', True), ('is_company', '=', False)]"
    )
    # TODO: mover listado de tipos de cuentas a un método get, para cajas
    # solo hay tipo de cuenta de ahorros.  Pero a futuro puede ser interesante
    # soportar tipos adicionales de cuentas.
    account_type = fields.Selection([
        ('savings', 'Ahorros'),
        #  ('checking', 'Corriente'),
        #  ('business', 'Empresarial')
    ], string='Tipo de Cuenta', required=True, tracking=True, default='savings')
    currency_id = fields.Many2one(
        'res.currency',
        string='Moneda',
        required=True,
        default=lambda self: self.env.company.currency_id
    )
    balance = fields.Monetary(
        string='Saldo',
        compute='_compute_balance',
        store=True,
        currency_field='currency_id'
    )

    paid_contribution_amount_year = fields.Float(
        string='Aportado (Año Actual)',
        related='partner_id.paid_amount_year',
        store=False,
        readonly=True
    )

    pending_contribution_amount = fields.Float(
        string='Pendiente Aportes (Año Actual)',
        related='partner_id.pending_amount',
        store=False,
        readonly=True
    )

    interest_rate = fields.Float(string='Tasa de Interés (%)', digits=(5, 2))
    interest_frequency = fields.Selection([
        ('monthly', 'Mensual'),
        ('quarterly', 'Trimestral'),
        ('semi_annual', 'Semestral'),
        ('annual', 'Anual')
    ], string='Frecuencia de Interés', default='monthly')
    last_interest_date = fields.Date(string='Última Fecha de Interés')
    account_journal_id = fields.Many2one(
        'account.journal',
        string='Diario',
        required=True,
        domain="[('type', 'in', ['bank', 'cash'])]"
    )
    # Cuentas contables, para integración con el módulo de Contabilidad.
    # TODO: agregar un método que devuelva las cuentas Débito y Crédito de
    # acuerdo con la configuración de la empresa.  Para esto se debe agregar
    # primero en la empresa (res.company) los campos de cuenta débito y cuenta
    # crédito.
    debit_account_id = fields.Many2one(
        'account.account',
        string='Cuenta de Débito',
        required=True,
        default=lambda self: self.env.company.loan_debit_account_id.id if self.env.company.loan_debit_account_id else False,
    )
    credit_account_id = fields.Many2one(
        'account.account',
        string='Cuenta de Crédito',
        required=True,
        default=lambda self: self.env.company.loan_credit_account_id.id if self.env.company.loan_credit_account_id else False,
    )
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('active', 'Activa'),
        ('suspended', 'Suspendida'),
        ('closed', 'Cerrada')
    ], string='Estado', default='draft', tracking=True)
    opening_date = fields.Date(string='Fecha de Apertura', required=True, default=fields.Date.today)
    closing_date = fields.Date(string='Fecha de Cierre')
    transaction_ids = fields.One2many('banking.transaction', 'account_id', string='Transacciones')
    loan_ids = fields.One2many('banking.loan', 'account_id', string='Préstamos')
    active = fields.Boolean(default=True)

    @api.model_create_multi
    def create(self, vals_list):
        accounts = self.browse()
        for vals in vals_list:
            company_id = vals.get('company_id', self.default_get(['company_id'])['company_id'])
            self_comp = self.with_company(company_id)
            if vals.get('name', 'New') == 'New':
                vals['name'] = self_comp.env['ir.sequence'].next_by_code('banking.account') or '/'
            accounts |= super(BankingAccount, self_comp).create(vals)
        return accounts

    @api.depends('name', 'partner_id')
    def _compute_display_name(self):
        for record in self:
            name = f"{record.name} - {record.partner_id.name}"
            record.display_name = name

    @api.depends('transaction_ids.amount', 'transaction_ids.state')
    def _compute_balance(self):
        for record in self:
            posted_transactions = record.transaction_ids.filtered(lambda t: t.state == 'posted')
            deposits = sum(posted_transactions.filtered(
                lambda t: t.transaction_type in ['deposit', 'transfer_in', 'interest', 'loan_disbursement', 'contribution']
            ).mapped('amount'))
            withdrawals = sum(posted_transactions.filtered(
                lambda t: t.transaction_type in ['withdrawal', 'transfer', 'fee', 'loan_payment']
            ).mapped('amount'))
            record.balance = deposits - withdrawals

    @api.constrains('company_id', 'account_journal_id', 'debit_account_id', 'credit_account_id')
    def _check_company_consistency(self):
        for record in self:
            if record.account_journal_id.company_id != record.company_id:
                raise ValidationError(_('El diario debe pertenecer a la misma compañía que la cuenta.'))
            if record.company_id not in record.debit_account_id.company_ids:
                raise ValidationError(_('La cuenta de débito debe pertenecer a la misma compañía.'))
            if record.company_id not in record.credit_account_id.company_ids:
                raise ValidationError(_('La cuenta de crédito debe pertenecer a la misma compañía.'))

    def action_activate(self):
        """Activate account"""
        self.write({'state': 'active'})
        return True

    def action_suspend(self):
        """Suspend account"""
        self.write({'state': 'suspended'})
        return True

    def action_close(self):
        """Close account"""
        for record in self:
            if record.balance != 0:
                raise UserError(_('No se puede cerrar una cuenta con saldo diferente de cero.'))
            if record.loan_ids.filtered(lambda l: l.state in ['active', 'disbursed', 'approved']):
                raise UserError(_('No se puede cerrar una cuenta con préstamos activos.'))
        self.write({'state': 'closed', 'closing_date': fields.Date.today()})
        return True

    def calculate_interest(self):
        # TODO: se debe mover la lógica del cálculo de intereses a un API para
        # que se pueda consultar de manera aislada.  Debe existir un archivo
        # interest.py, el cual contenga los métodos de cálculo de interes,
        # dichos métodos pueden ser llamados desde aquí, o desde un endpoint
        # que sirva para integración con sistemas externos.
        """Calculate and post interest for eligible accounts"""
        for record in self:
            if record.state != 'active' or not record.interest_rate:
                continue

            if not record.last_interest_date:
                record.last_interest_date = record.opening_date

            days_since_last = (fields.Date.today() - record.last_interest_date).days
            if days_since_last < 30:
                continue

            # Simple interest calculation
            interest_amount = (record.balance * record.interest_rate / 100 / 365) * days_since_last

            if interest_amount > 0:
                # Create interest transaction
                self.env['banking.transaction'].create({
                    'account_id': record.id,
                    'transaction_type': 'interest',
                    'amount': interest_amount,
                    'description': f'Interés por {days_since_last} días',
                    'company_id': record.company_id.id,
                }).action_post()

                record.last_interest_date = fields.Date.today()

    def check_sufficient_funds(self, amount):
        """Check if account has sufficient available funds"""
        self.ensure_one()
        if self.balance < amount:
            raise UserError(
                _('Fondos insuficientes. Disponible: %s, Requerido: %s') %
                (self.balance, amount)
            )
        return True
