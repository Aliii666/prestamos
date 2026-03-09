from odoo import models, fields, _, api
from odoo.exceptions import UserError, ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    disbursement_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Cuentas por defecto para desembolsos",
        domain="[('active', '=', True)]",
        help="Cuenta contable por defecto para registrar desembolsos."
    )

    loan_debit_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Cuenta por defecto para cobrar préstamos (Débito)",
        domain="[('active', '=', True)]",
        help="Cuenta contable por defecto para el débito al cobrar préstamos."
    )

    loan_credit_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Cuenta efectivo para préstamos (Crédito)",
        domain="[('active', '=', True)]",
        help="Cuenta contable de ecetivo/banco para créditos relacionados a préstamos."
    )

    interest_income_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Cuenta para ingresos por intereses",
        domain="[('active', '=', True)]",
        help="Cuenta contable para registrar ingresos por intereses."
    )

    interest_expense_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Cuenta para gastos por intereses",
        domain="[('active', '=', True)]",
        help="Cuenta contable para registrar gastos por intereses."
    )
    contribution_ids = fields.One2many(
        comodel_name='banking.contribution',
        inverse_name='company_id',
        string='Aportes',
        help="Lista de aportes configurados para esta compañía"
    )
    # Configuración de validación de garantías
    warranty_validation = fields.Boolean(
        string='Validar Garantías',
        default=False,
        help='Si está activo, se validarán las garantías según la configuración establecida'
    )
    
    warranty_config_ids = fields.One2many(
        comodel_name='banking.warranty.configuration.line',
        inverse_name='company_id',
        string='Configuración de Garantías',
        help='Define la cantidad de garantes requeridos según el monto del préstamo'
    )

    # ✅ Límite legal (por defecto 28%)
    max_loan_interest_rate = fields.Float(
        string="Tasa máxima de interés préstamos (%)",
        default=28.0,
        digits=(5, 2),
        help="Tasa máxima permitida para préstamos en esta compañía. Máximo legal: 28%."
    )

    # ✅ Validación: no permitir valores negativos ni mayores al 28%
    # Nota: usamos UserError para que el usuario vea el mensaje y no el popup genérico “¡Vaya!”
    @api.constrains('max_loan_interest_rate')
    def _check_max_loan_interest_rate(self):
        for company in self:
            rate = company.max_loan_interest_rate
            if rate is None:
                continue

            if rate < 0:
                raise UserError(_(
                    "No se puede guardar la configuración.\n\n"
                    "La tasa máxima de interés no puede ser negativa."
                ))

            if rate > 28:
                raise UserError(_(
                    "No se puede guardar la configuración.\n\n"
                    "La tasa máxima de interés para préstamos es 28% según normativa vigente."
                ))

    # --- INICIO CONFIG APORTES (REUNIÓN) ---
    contribution_active = fields.Boolean(
        string='Aportes activos',
        default=True,
        help='Activa/Desactiva la regla de aportes mensuales para el cálculo de pendientes.'
    )

    monthly_contribution_amount = fields.Float(
        string='Monto mensual de aporte',
        default=0.0,
        help='Monto mensual que debe aportar cada socio (según regla interna de la caja).'
    )

    contribution_day = fields.Integer(
        string='Día sugerido de pago',
        default=1,
        help='Día sugerido del mes para realizar el aporte (solo referencia).'
    )
    # --- FIN CONFIG APORTES (REUNIÓN) ---

    def caja_ahorro_check_accounts_configured(self):
        """
        Valida que la compañía tenga configuradas las cuentas contables
        necesarias para Caja de Ahorro.
        """
        for company in self:
            missing = []

            required = [
                (_("Cuenta por defecto para desembolsos"), "disbursement_account_id"),
                (_("Cuenta por defecto para cobrar préstamos (Débito)"), "loan_debit_account_id"),
                (_("Cuenta efectivo/banco para préstamos (Crédito)"), "loan_credit_account_id"),
                (_("Cuenta para ingresos por intereses"), "interest_income_account_id"),
                (_("Cuenta para gastos por intereses"), "interest_expense_account_id"),
            ]

            for label, field_name in required:
                if not company[field_name]:
                    missing.append(f"- {label}")

            if missing:
                raise UserError(
                    _(
                        "Falta configurar cuentas contables en la compañía '%s'.\n\n"
                        "Configura lo siguiente en:\n"
                        "Ajustes → Usuarios y Compañías → Compañías → Configuración Caja Ahorro\n\n"
                        "Campos faltantes:\n%s"
                    )
                    % (company.name, "\n".join(missing))
                )

    # --- INICIO VALIDACIONES CONFIG APORTES ---
    @api.constrains('monthly_contribution_amount')
    def _check_monthly_contribution_amount(self):
        for company in self:
            if company.monthly_contribution_amount < 0:
                raise ValidationError(_('El monto mensual de aporte no puede ser negativo.'))

    @api.constrains('contribution_day')
    def _check_contribution_day(self):
        for company in self:
            day = company.contribution_day
            if day is not None and day is not False:
                if day < 1 or day > 31:
                    raise ValidationError(_('El día sugerido de pago debe estar entre 1 y 31.'))
  
