# -*- coding: utf-8 -*-
{
    'name': 'Gestión Bancaria',
    'version': '19.0.1.0.0',
    'category': 'Accounting/Banking',
    'summary': 'Módulo Bancario Completo con Cuentas, Préstamos y Gestión de Intereses',
    'description': """
        Módulo de Gestión Bancaria
        ===========================

        Funcionalidades principales:

        * **Gestión de Cuentas Bancarias**
            - Creación y administración de cuentas de clientes
            - Soporte para diferentes tipos: Ahorros, Corriente, Empresarial
            - Cálculo automático de saldos y saldos disponibles
            - Sistema de retenciones de fondos

        * **Transacciones Bancarias**
            - Depósitos, retiros y transferencias
            - Integración automática con contabilidad
            - Generación de asientos contables por cada transacción
            - Historial completo de movimientos

        * **Gestión de Préstamos**
            - Solicitud y aprobación de préstamos
            - Cálculo automático de amortización
            - Generación de calendario de pagos
            - Flujo de aprobación multinivel
            - Control de préstamos vencidos y moras

        * **Cálculo de Intereses**
            - Configuración flexible de tasas de interés
            - Métodos: Simple y Compuesto
            - Cálculo automático programado
            - Aplicación por tipo de cuenta

        * **Soporte Multi-Compañía**
            - Aislamiento completo de datos entre compañías
            - Reglas de acceso por compañía
            - Secuencias independientes por compañía

        * **Reportes y Análisis**
            - Análisis de transacciones (Pivot, Graph)
            - Estado de cuenta
            - Calendario de pagos
            - Reportes de morosidad

        Características técnicas:

        * Integración completa con módulo de contabilidad
        * Seguridad por grupos (Usuario, Gerente, Director)
        * Tareas programadas (cron) para automatización
        * Seguimiento de actividades (chatter)
        * Notificaciones y alertas

    """,
    'author': 'Tu Compañía',
    'website': 'https://www.tucompania.com',
    'depends': [
        'base',
        'account',
        'mail',
    ],
    'data': [
        # Seguridad
        'security/banking_security.xml',
        'security/ir.model.access.csv',
        'wizard/transaction_wizard_view.xml',
        'wizard/loan_prepayment_wizard_view.xml',

        'report/transaction_report.xml',

        # Datos
        'data/sequence_data.xml',
        'data/partner_defaults_data.xml',
        #  'data/cron_data.xml',

        # Vistas
        'views/partner.xml',
        'views/banking_account_views.xml',
        'views/banking_transaction_views.xml',
        'views/banking_loan_views.xml',
        'views/banking_loan_payment_views.xml',
        'views/banking_interest_config_views.xml',
        'views/banking_contribution_views.xml',
        'views/banking_warranty_config_views.xml',
        'views/banking_config.xml',
        'views/banking_partner_report_wizard_views.xml',
        'views/menus.xml',
        'views/res_company_views.xml',

        # Reportes
        'reports/banking_reports.xml',
    ],
    'demo': [
        # 'demo/banking_demo.xml',
    ],
    'assets': {
        # Puedes agregar assets CSS/JS personalizados aquí si es necesario
        # 'web.assets_backend': [
        #     'eps_banking/static/src/css/banking.css',
        # ],
        'web.assets_backend': [
            'eps_banking/static/src/css/custom.css',
        ],
    },
    'images': [
        'static/description/banner.png',
        'static/description/icon.png',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}
