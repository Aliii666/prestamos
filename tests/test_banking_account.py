# -*- coding: utf-8 -*-
from .common import BankingTestCommon

class TestBankingAccount(BankingTestCommon):

    def test_create_account_positive(self):
        acc = self._create_banking_account(self.partner_cedula)
        self.assertTrue(acc.name)
        self.assertEqual(acc.state, 'draft')
        self.assertEqual(acc.partner_id.id, self.partner_cedula.id)

    def test_activate_account_positive(self):
        acc = self._create_banking_account(self.partner_cedula)
        self._activate_account(acc)
        self.assertEqual(acc.state, 'active')