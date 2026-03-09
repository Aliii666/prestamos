# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class BankingInterestConfig(models.Model):
    _name = 'banking.interest.config'
    _description = 'Configuración de Intereses'

    company_id = fields.Many2one(
        'res.company',
        string='Compañía',
        required=True,
        default=lambda self: self.env.company,
        index=True
    )
    name = fields.Char(string='Nombre de Configuración', required=True)
    account_type = fields.Selection([
        ('savings', 'Ahorros'),
        ('checking', 'Corriente'),
        ('business', 'Empresarial')
    ], string='Tipo de Cuenta', required=True)
    interest_rate = fields.Float(string='Tasa de Interés (%)', required=True, digits=(5, 2))
    calculation_method = fields.Selection([
        ('simple', 'Simple'),
        ('compound', 'Compuesto')
    ], string='Método de Cálculo', default='simple')
    compounding_frequency = fields.Selection([
        ('daily', 'Diario'),
        ('monthly', 'Mensual'),
        ('quarterly', 'Trimestral'),
        ('annual', 'Anual')
    ], string='Frecuencia de Capitalización')
    minimum_balance = fields.Monetary(string='Saldo Mínimo', currency_field='currency_id')
    currency_id = fields.Many2one(
        'res.currency',
        string='Moneda',
        default=lambda self: self.env.company.currency_id
    )
    interest_account_id = fields.Many2one(
        'account.account',
        string='Cuenta de Gastos por Intereses',
        required=True,
    )
    active = fields.Boolean(string='Activo', default=True)

    @api.constrains('company_id', 'interest_account_id')
    def _check_company_consistency(self):
        for record in self:
            if record.company_id not in record.interest_account_id.company_ids:
                raise ValidationError(_('La cuenta de intereses debe pertenecer a la misma compañía.'))

    def calculate_interest_amount(self, balance, days):
        """Calculate interest amount based on method"""
        self.ensure_one()
        if self.calculation_method == 'simple':
            return (balance * self.interest_rate / 100 / 365) * days
        else:
            # Compound interest
            freq_map = {'daily': 365, 'monthly': 12, 'quarterly': 4, 'annual': 1}
            n = freq_map.get(self.compounding_frequency, 12)
            periods = (days / 365) * n
            return balance * ((1 + (self.interest_rate / 100) / n) ** periods - 1)

    def apply_to_accounts(self):
        """Apply configuration to matching accounts"""
        self.ensure_one()
        accounts = self.env['banking.account'].search([
            ('account_type', '=', self.account_type),
            ('company_id', '=', self.company_id.id),
            ('state', '=', 'active')
        ])
        accounts.write({'interest_rate': self.interest_rate})
        return True
