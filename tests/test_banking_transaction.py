# -*- coding: utf-8 -*-
from .common import BankingTestCommon

class TestBankingTransaction(BankingTestCommon):

    def test_deposit_posted_increases_balance(self):
        acc = self._activate_account(self._create_banking_account(self.partner_cedula))
        self._deposit(acc, 200.0)
        acc.invalidate_recordset(['balance'])
        self.assertEqual(acc.balance, 200.0)

    def test_withdrawal_negative_insufficient_funds(self):
        acc = self._activate_account(self._create_banking_account(self.partner_cedula))
        self._deposit(acc, 50.0)

        def _do():
            tx = self.env['banking.transaction'].create({
                'account_id': acc.id,
                'transaction_type': 'withdrawal',
                'amount': 60.0,
            })
            tx.action_post()

        self.assertRaisesUserError(_do, "Fondos insuficientes")

    def test_transfer_negative_requires_destination(self):
        acc = self._activate_account(self._create_banking_account(self.partner_cedula))
        self._deposit(acc, 100.0)

        def _do():
            tx = self.env['banking.transaction'].create({
                'account_id': acc.id,
                'transaction_type': 'transfer',
                'amount': 10.0,
            })
            tx.action_post()

        self.assertRaisesUserError(_do, "Se requiere cuenta de destino")