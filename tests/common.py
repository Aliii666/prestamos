# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from odoo import fields
from odoo.exceptions import ValidationError, UserError


def generate_valid_ec_cedula(base9="010203040"):
    assert base9.isdigit() and len(base9) == 9
    coef = [2, 1, 2, 1, 2, 1, 2, 1, 2]
    total = 0
    for i in range(9):
        val = int(base9[i]) * coef[i]
        total += val - 9 if val >= 10 else val
    check = (10 - (total % 10)) % 10
    return base9 + str(check)


class BankingTestCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        cls._ensure_sequence('banking.account', 'Sec Cuenta Bancaria', 'BA')
        cls._ensure_sequence('banking.loan', 'Sec Préstamo', 'BL')
        cls._ensure_sequence('banking.transaction', 'Sec Transacción', 'BT')

        cls.company = cls.env['res.company'].create({'name': 'Company Test Caja Ahorro'})
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=[cls.company.id], force_company=cls.company.id))

        cls._create_company_accounts_and_configure()

        cls.journal = cls.env['account.journal'].create({
            'name': 'Bank Journal Test',
            'code': 'BJT1',
            'type': 'bank',
            'company_id': cls.company.id,
        })

        cls.partner_cedula = cls.env['res.partner'].create({
            'name': 'Socio Cédula',
            'company_id': cls.company.id,
            'eps_customer': True,
            'tipo_id': 'cedula',
            'identifier': generate_valid_ec_cedula("010203040"),
            'birth_date': fields.Date.to_date('1995-01-01'),
        })
        cls.partner_passport = cls.env['res.partner'].create({
            'name': 'Socio Pasaporte',
            'company_id': cls.company.id,
            'eps_customer': True,
            'tipo_id': 'pasaporte',
            'identifier': 'P1234567',
            'birth_date': fields.Date.to_date('1990-01-01'),
        })

    @classmethod
    def _ensure_sequence(cls, code, name, prefix):
        seq = cls.env['ir.sequence'].search([('code', '=', code)], limit=1)
        if not seq:
            cls.env['ir.sequence'].create({
                'name': name,
                'code': code,
                'prefix': prefix + '%(y)s',
                'padding': 6,
            })

    @classmethod
    def _create_company_accounts_and_configure(cls):
        Account = cls.env['account.account'].with_company(cls.company)
        disb = Account.create({'name': 'Desembolsos Test', 'code': '110101', 'account_type': 'asset_cash'})
        debit = Account.create({'name': 'Préstamos por cobrar Test', 'code': '130101', 'account_type': 'asset_receivable'})
        credit = Account.create({'name': 'Efectivo/Banco Test', 'code': '110102', 'account_type': 'asset_cash'})
        inc = Account.create({'name': 'Ingresos Interés Test', 'code': '410101', 'account_type': 'income'})
        exp = Account.create({'name': 'Gastos Interés Test', 'code': '510101', 'account_type': 'expense'})

        cls.company.write({
            'disbursement_account_id': disb.id,
            'loan_debit_account_id': debit.id,
            'loan_credit_account_id': credit.id,
            'interest_income_account_id': inc.id,
            'interest_expense_account_id': exp.id,
        })

    # --------- Helpers por entidad ----------
    def _create_banking_account(self, partner):
        return self.env['banking.account'].create({
            'company_id': self.company.id,
            'partner_id': partner.id,
            'account_type': 'savings',
            'account_journal_id': self.journal.id,
            'debit_account_id': self.company.loan_debit_account_id.id,
            'credit_account_id': self.company.loan_credit_account_id.id,
            'opening_date': fields.Date.today(),
        })

    def _activate_account(self, account):
        account.action_activate()
        self.assertEqual(account.state, 'active')
        return account

    def _deposit(self, account, amount, description='Depósito Test'):
        tx = self.env['banking.transaction'].create({
            'account_id': account.id,
            'transaction_type': 'deposit',
            'amount': amount,
            'description': description,
        })
        tx.action_post()
        self.assertEqual(tx.state, 'posted')

        self.env.flush_all()
        account.invalidate_recordset(['balance'])
        return tx

    def _create_loan(self, partner, account, interest_type, amount, rate=10.0, months=6):
        return self.env['banking.loan'].create({
            'company_id': self.company.id,
            'partner_id': partner.id,
            'account_id': account.id,
            'loan_type': 'personal',
            'type_': interest_type,
            'principal_amount': amount,
            'interest_rate': rate,
            'term_months': months,
            'payment_frequency': 'monthly',
            'start_date': fields.Date.today(),
            'debit_account_id': self.company.loan_debit_account_id.id,
            'credit_account_id': self.company.loan_credit_account_id.id,
            'interest_income_account_id': self.company.interest_income_account_id.id,
        })

    # --------- Helpers asserts ----------
    def assertRaisesUserError(self, fn, contains=None):
        with self.assertRaises(UserError) as err:
            fn()
        if contains:
            self.assertIn(contains, str(err.exception))

    def assertRaisesValidation(self, fn, contains=None):
        with self.assertRaises(ValidationError) as err:
            fn()
        if contains:
            self.assertIn(contains, str(err.exception))