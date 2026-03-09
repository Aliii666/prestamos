# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError, UserError
from datetime import date, timedelta


class TestBankingPartnerReportWizard(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))

        cls.company = cls.env['res.company'].create({
            'name': 'Compañía Test EPS',
        })

        # Configurar cuentas contables requeridas para crear cuentas bancarias
        cls.account_type = cls.env['account.account'].create({
            'name': 'Tipo Test',
            'code': 'TEST',
            'account_type': 'asset_current',
            'company_ids': [(4, cls.company.id)],
        })
        cls.debit_account = cls.env['account.account'].create({
            'name': 'Débito Test',
            'code': '100100',
            'account_type': 'asset_current',
            'company_ids': [(4, cls.company.id)],
        })
        cls.credit_account = cls.env['account.account'].create({
            'name': 'Crédito Test',
            'code': '200100',
            'account_type': 'liability_current',
            'company_ids': [(4, cls.company.id)],
        })
        cls.journal = cls.env['account.journal'].create({
            'name': 'Diario Test',
            'code': 'TSTB',
            'type': 'bank',
            'company_id': cls.company.id,
        })

        # Configurar socios
        cls.partner1 = cls.env['res.partner'].create({
            'name': 'Socio Test 1',
            'company_id': False,
            'eps_customer': True,
            'tipo_id': 'pasaporte',
            'identifier': '0999999999'
        })
        cls.partner2 = cls.env['res.partner'].create({
            'name': 'Socio Test 2',
            'company_id': False,
            'eps_customer': True,
            'tipo_id': 'pasaporte',
            'identifier': '0999999998'
        })

        # Configurar cuentas bancarias en diferentes fechas
        cls.today = date.today()
        
        # Cuenta 1: Hoy
        cls.account1 = cls.env['banking.account'].create({
            'partner_id': cls.partner1.id,
            'company_id': cls.company.id,
            'opening_date': cls.today,
            'debit_account_id': cls.debit_account.id,
            'credit_account_id': cls.credit_account.id,
            'account_journal_id': cls.journal.id,
        })
        
        # Cuenta 2: Hace 10 días
        cls.account2 = cls.env['banking.account'].create({
            'partner_id': cls.partner2.id,
            'company_id': cls.company.id,
            'opening_date': cls.today - timedelta(days=10),
            'debit_account_id': cls.debit_account.id,
            'credit_account_id': cls.credit_account.id,
            'account_journal_id': cls.journal.id,
        })

    def test_01_check_date_validation(self):
        """Validar que date_start no puede ser mayor que date_end"""
        with self.assertRaises(ValidationError):
            self.env['banking.partner.report.wizard'].create({
                'company_id': self.company.id,
                'date_start': self.today,
                'date_end': self.today - timedelta(days=1),
            })

    def test_02_get_accounts_filter(self):
        """Verificar que el filtro por fechas funciona correctamente"""
        # Filtrar rango donde solo entra la cuenta de hace 10 días
        wizard = self.env['banking.partner.report.wizard'].create({
            'company_id': self.company.id,
            'date_start': self.today - timedelta(days=15),
            'date_end': self.today - timedelta(days=5),
        })
        
        accounts = wizard.get_accounts()
        self.assertEqual(len(accounts), 1, "Debería encontrar 1 cuenta")
        self.assertEqual(accounts[0].id, self.account2.id, "Debería ser la cuenta 2")

        # Filtrar rango donde entran ambas
        wizard_all = self.env['banking.partner.report.wizard'].create({
            'company_id': self.company.id,
            'date_start': self.today - timedelta(days=15),
            'date_end': self.today,
        })
        accounts_all = wizard_all.get_accounts()
        self.assertEqual(len(accounts_all), 2, "Debería encontrar ambas cuentas")

    def test_03_action_preview_no_data(self):
        """Verificar que arroja error si no hay cuentas en el rango"""
        # Rango en el futuro
        wizard = self.env['banking.partner.report.wizard'].create({
            'company_id': self.company.id,
            'date_start': self.today + timedelta(days=5),
            'date_end': self.today + timedelta(days=10),
        })
        
        with self.assertRaises(UserError):
            wizard.action_preview()

    def test_04_action_preview_success(self):
        """Verificar el cambio de estado y acción al dar vista previa"""
        wizard = self.env['banking.partner.report.wizard'].create({
            'company_id': self.company.id,
            'date_start': self.today - timedelta(days=15),
            'date_end': self.today,
        })
        
        action = wizard.action_preview()
        
        # Debe estar en estado preview
        self.assertEqual(wizard.state, 'preview')
        # Debe haber guardado los accounts en el campo Many2many
        self.assertEqual(len(wizard.account_ids), 2)
        # La acción devuelta debe recargar el form
        self.assertEqual(action.get('type'), 'ir.actions.act_window')
        self.assertEqual(action.get('res_model'), 'banking.partner.report.wizard')