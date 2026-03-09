# -*- coding: utf-8 -*-
from .common import BankingTestCommon

class TestCompanyConfig(BankingTestCommon):

    def test_company_accounts_configured_positive(self):
        self.company.caja_ahorro_check_accounts_configured()

    def test_company_accounts_configured_negative(self):
        old = self.company.loan_credit_account_id
        self.company.loan_credit_account_id = False

        def _do():
            self.company.caja_ahorro_check_accounts_configured()

        self.assertRaisesUserError(_do, "Falta configurar cuentas contables")
        self.company.loan_credit_account_id = old.id