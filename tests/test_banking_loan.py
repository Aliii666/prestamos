# -*- coding: utf-8 -*-
from odoo import fields
from .common import BankingTestCommon

class TestBankingLoan(BankingTestCommon):

    def test_create_loan_fr_positive(self):
        acc = self._activate_account(self._create_banking_account(self.partner_cedula))
        self._deposit(acc, 500.0)
        loan = self._create_loan(self.partner_cedula, acc, 'FR', 200.0, rate=10.0, months=6)
        self.assertEqual(loan.type_, 'FR')
        self.assertGreaterEqual(loan.account_current_balance, 500.0)

    def test_create_loan_de_positive(self):
        acc = self._activate_account(self._create_banking_account(self.partner_passport))
        self._deposit(acc, 800.0)
        loan = self._create_loan(self.partner_passport, acc, 'DE', 300.0, rate=12.0, months=8)
        self.assertEqual(loan.type_, 'DE')
        self.assertGreaterEqual(loan.account_current_balance, 800.0)

    def test_create_loan_negative_exceeds_balance(self):
        acc = self._activate_account(self._create_banking_account(self.partner_cedula))
        self._deposit(acc, 100.0)

        def _do():
            self._create_loan(self.partner_cedula, acc, 'FR', 150.0, rate=10.0, months=6)

        self.assertRaisesValidation(_do, "no puede superar el saldo actual")

    def test_create_loan_negative_underage(self):
        minor = self.env['res.partner'].create({
            'name': 'Menor',
            'company_id': self.company.id,
            'eps_customer': True,
            'tipo_id': 'pasaporte',
            'identifier': 'M1234567',
            'birth_date': fields.Date.to_date('2015-01-01'),
        })
        acc = self._activate_account(self._create_banking_account(minor))
        self._deposit(acc, 200.0)

        def _do():
            self._create_loan(minor, acc, 'FR', 50.0, rate=10.0, months=6)

        self.assertRaisesValidation(_do, "mayor de edad")

    def test_create_loan_negative_interest_exceeds_max(self):
        acc = self._activate_account(self._create_banking_account(self.partner_cedula))
        self._deposit(acc, 200.0)

        def _do():
            self._create_loan(
                self.partner_cedula, acc, 'FR',
                50.0,
                rate=(self.company.max_loan_interest_rate + 1),
                months=6
            )

        self.assertRaisesValidation(_do, "no puede superar la tasa máxima")