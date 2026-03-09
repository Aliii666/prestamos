import base64
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from dateutil.relativedelta import relativedelta
from datetime import datetime



class BankingLoan(models.Model):
    _name = 'banking.loan'
    _description = 'Préstamo Bancario'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name desc'

    company_id = fields.Many2one(
        'res.company',
        string='Caja de Ahorro',
        required=True,
        default=lambda self: self.env.company,
        index=True
    )
    type_ = fields.Selection([
        ('FR', 'Francesa'),
        ('DE', 'Alemana'),
        ('IS', 'Interés Simple'),
    ], 'Tipo de interés', default='FR')
    name = fields.Char(
        string='Referencia del Préstamo',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('Nuevo')
    )
    partner_id = fields.Many2one(
        'res.partner',
        string='Cliente',
        required=True,
        tracking=True,
        domain="[('eps_customer', '=', True), ('is_company', '=', False)]"
    )

    # Nombre del cliente (solo persona)
    customer_name = fields.Char(
        string='Cliente',
        related='partner_id.name',
        store=True,
        readonly=True
    )

    # TODO: se debe traer por defecto una cuenta desde la configuración de la
    # empresa. La cuenta luego puede ser cambiada.
    account_id = fields.Many2one(
        'banking.account',
        string='Cuenta de Desembolso',
        required=True,
        domain="[('company_id', '=', company_id), ('partner_id', '=', partner_id), ('state', '=', 'active')]",
        tracking=True
    )

    # Se requiere guardar el saldo actual del socio en el formulario de creación
    # para validar que el monto del préstamo no supere el saldo disponible al momento de solicitar.

    account_current_balance = fields.Monetary(
        string='Saldo actual (al solicitar)',
        currency_field='currency_id',
        readonly=True,
        store=True,
        tracking=True,
        help='Saldo capturado desde la cuenta seleccionada al momento de solicitar/crear el préstamo.'
    )

    # TODO: revisar los tipos de créditos.
    loan_type = fields.Selection([
        ('personal', 'Personal'),
        ('business', 'Empresarial'),
        ('mortgage', 'Hipotecario'),
        ('health', 'Salud'),
        ('education', 'Educación'),
        ('other', 'Otro')
    ], string='Tipo de Préstamo', required=True, tracking=True)
    
    loan_type_other = fields.Char(
        string='Especificar Tipo de Préstamo',
        tracking=True,
        help='Especifique el tipo de préstamo cuando seleccione "Otro"'
    )

    principal_amount = fields.Monetary(
        string='Monto',
        required=True,
        currency_field='currency_id',
        tracking=True
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Moneda',
        required=True,
        default=lambda self: self.env.company.currency_id
    )
    # TODO: se podría definir validaciones sobre los montos y tiempos máximos
    # que pueden ser aplicados en los préstamos.
    interest_rate = fields.Float(
        string='Tasa de Interés (%)', 
        required=True, 
        digits=(5, 2), 
        tracking=True,
        help='Tasa de interés anual del préstamo. Se establece automáticamente desde la configuración de la caja de ahorro.'
    )
    term_months = fields.Integer(string='Plazo (Meses)', required=True, tracking=True)

    start_date = fields.Date(string='Fecha de Inicio', tracking=True, default=fields.Date.today)
    end_date = fields.Date(string='Fecha de Fin', compute='_compute_end_date', store=True)
    # TODO: verificar frecuencia, inicialmente sería únicamente mensual.
    payment_frequency = fields.Selection([
        ('monthly', 'Mensual'),
        ('quarterly', 'Trimestral'),
        ('semi_annual', 'Semestral')
    ], string='Frecuencia de Pago', required=True, default='monthly', tracking=True)

    monthly_payment = fields.Monetary(
        string='Monto de Pago',
        compute='_compute_monthly_payment',
        store=True,
        currency_field='currency_id'
    )
    total_interest = fields.Monetary(
        string='Interés Total',
        compute='_compute_total_interest',
        currency_field='currency_id'
    )
    total_amount = fields.Monetary(
        string='Monto Total',
        compute='_compute_total_amount',
        currency_field='currency_id'
    )
    outstanding_balance = fields.Monetary(
        string='Saldo Pendiente',
        compute='_compute_outstanding_balance',
        store=True,
        currency_field='currency_id'
    )

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('pending_approval', 'Pendiente de Aprobación'),
        ('approved', 'Aprobado'),
        ('rejected', 'Rechazado'),
        ('disbursed', 'Desembolsado'),
        ('active', 'Activo'),
        ('paid', 'Pagado'),
        ('cancelled', 'Cancelado')
    ], string='Estado', default='draft', tracking=True)

    application_date = fields.Date(string='Fecha de Solicitud', default=fields.Date.today)
    approval_date = fields.Date(string='Fecha de Aprobación')
    disbursement_date = fields.Date(string='Fecha de Desembolso')

    loan_purpose = fields.Text(string='Propósito del Préstamo')
    collateral_description = fields.Text(string='Garantía')

    # Filtro de la vista: si True muestra todos los pagos (pendientes + realizados)
    show_all_payments = fields.Boolean(
        string='Mostrar pagos realizados',
        default=False,
    )



    #Soporte de garantes en créditos
    warranty_required = fields.Boolean(
        string='Requiere Garantía',
        default=False,
        tracking=True
    )

    # Garantes (socios) del crédito
    # Deben pertenecer a la misma compañía del crédito
    warranty_ids = fields.Many2many(
        'res.partner',
        'banking_loan_warranty_rel',
        'loan_id',
        'partner_id',
        string='Garantes',
        tracking=True,
        domain="[('eps_customer','=',True), ('company_id','=',company_id)]"
    )

    disbursement_transaction_id = fields.Many2one(
        'banking.transaction',
        string='Transacción de Desembolso',
        readonly=True,
        copy=False
    )
    payment_ids = fields.One2many('banking.loan.payment', 'loan_id', string='Pagos')

    # Campo separado para mostrar SOLO cuotas pendientes (toggle OFF en la vista)
    pending_payment_ids = fields.One2many(
        'banking.loan.payment',
        'loan_id',
        string='Cuotas Pendientes',
        domain=[('state', 'in', ['scheduled', 'overdue'])],
    )

    # Campo computado para mostrar TODOS los pagos incluyendo active=False
    # (el contexto active_test=False no funciona en One2many de la vista en Odoo 19)
    all_payment_ids = fields.Many2many(
        'banking.loan.payment',
        string='Todos los Pagos (Historial)',
        compute='_compute_all_payment_ids',
        store=False,
    )

    def _compute_all_payment_ids(self):
        """Carga todos los pagos del préstamo incluyendo los inactivos (active=False)."""
        Payment = self.env['banking.loan.payment'].with_context(active_test=False)
        for loan in self:
            all_payments = Payment.search(
                [('loan_id', '=', loan.id)],
                order='due_date asc, id asc',
            )
            loan.all_payment_ids = all_payments

    approval_line_ids = fields.One2many('banking.loan.approval', 'loan_id', string='Aprobaciones')

    # validación de aprobación de crédito
    document_approve = fields.Binary(
        string='Documento Aprobación',
        help='Documento de aprobación firmado por la junta de socios',
        attachment=True
    )
    document_approve_filename = fields.Char(string='Nombre del Archivo')
    physical_approve = fields.Boolean(
        string='Aprobación Física',
        help='Marque esta opción si existe aprobación física pero no se cargará el documento'
    )

    debit_account_id = fields.Many2one(
        'account.account',
        string='Cuenta de Préstamo por Cobrar',
        required=True,
        default=lambda self: self.env.company.loan_debit_account_id.id if self.env.company.loan_debit_account_id else False,
    )
    credit_account_id = fields.Many2one(
        'account.account',
        string='Cuenta de Efectivo',
        required=True,
        default=lambda self: self.env.company.loan_credit_account_id.id if self.env.company.loan_credit_account_id else False,
    )
    interest_income_account_id = fields.Many2one(
        'account.account',
        string='Cuenta de Ingresos por Intereses',
        required=True,
        default=lambda self: self.env.company.interest_income_account_id.id if self.env.company.interest_income_account_id else False,
    )

    # Al seleccionar el cliente, establecer automáticamente su caja y cuenta de desembolso
    @api.onchange('partner_id')
    def _onchange_partner_id_set_account(self):
        for record in self:
            if record.partner_id:
                # Establecer la caja de ahorro del cliente
                if record.partner_id.company_id:
                    record.company_id = record.partner_id.company_id
                
                # Establecer la tasa de interés desde la configuración de la caja
                if record.company_id and record.company_id.max_loan_interest_rate:
                    record.interest_rate = record.company_id.max_loan_interest_rate
                
                # Buscar la primera cuenta activa del cliente
                account = self.env['banking.account'].search([
                    ('partner_id', '=', record.partner_id.id),
                    ('company_id', '=', record.company_id.id),
                    ('state', '=', 'active')
                ], limit=1)
                record.account_id = account.id if account else False
            else:
                record.company_id = self.env.company
                # Establecer tasa de interés por defecto
                if record.company_id and record.company_id.max_loan_interest_rate:
                    record.interest_rate = record.company_id.max_loan_interest_rate
                record.account_id = False
    
    # Al cambiar la caja de ahorro, actualizar la tasa de interés
    @api.onchange('company_id')
    def _onchange_company_id_set_interest_rate(self):
        for record in self:
            if record.company_id and record.company_id.max_loan_interest_rate:
                record.interest_rate = record.company_id.max_loan_interest_rate

    # Al seleccionar la cuenta, capturar el saldo actual en el formulario
    @api.onchange('account_id')
    def _onchange_account_id_set_balance(self):
        for record in self:
            record.account_current_balance = record.account_id.balance if record.account_id else 0.0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('Nuevo')) == _('Nuevo'):
                vals['name'] = self.env['ir.sequence'].next_by_code('banking.loan') or _('Nuevo')

            # Si viene partner_id, establecer su company_id si no se especificó
            if vals.get('partner_id'):
                partner = self.env['res.partner'].browse(vals['partner_id'])
                if partner.company_id and not vals.get('company_id'):
                    vals['company_id'] = partner.company_id.id
                
                # Si no viene account_id, buscar la cuenta automáticamente
                if not vals.get('account_id'):
                    company_id = vals.get('company_id', self.env.company.id)
                    account = self.env['banking.account'].search([
                        ('partner_id', '=', vals['partner_id']),
                        ('company_id', '=', company_id),
                        ('state', '=', 'active')
                    ], limit=1)
                    if account:
                        vals['account_id'] = account.id

            # Si se crea por import/API y no pasó el onchange, guardar snapshot del saldo
            if vals.get('account_id') and ('account_current_balance' not in vals or vals.get('account_current_balance') in (False, None)):
                acc = self.env['banking.account'].browse(vals['account_id'])
                vals['account_current_balance'] = acc.balance or 0.0
            
            # Si no se especificó tasa de interés, usar la de la compañía
            if 'interest_rate' not in vals or not vals.get('interest_rate'):
                company_id = vals.get('company_id', self.env.company.id)
                company = self.env['res.company'].browse(company_id)
                if company.max_loan_interest_rate:
                    vals['interest_rate'] = company.max_loan_interest_rate

        return super().create(vals_list)

    @api.depends('start_date', 'term_months')
    def _compute_end_date(self):
        for record in self:
            if record.start_date and record.term_months:
                record.end_date = record.start_date + relativedelta(months=record.term_months)
            else:
                record.end_date = False

    @api.depends('principal_amount', 'interest_rate', 'term_months', 'payment_frequency', 'start_date', 'type_')
    def _compute_monthly_payment(self):
        for record in self:
            record.monthly_payment = 0
            # Validar que existan todos los campos necesarios
            if not all([record.type_, record.principal_amount, record.start_date, 
                       record.term_months, record.interest_rate is not False]):
                continue
            
            quotes = self.generate_quotes(
                record.type_, record.principal_amount,
                record.start_date, record.term_months, record.interest_rate
            )
            if quotes:
                record.monthly_payment = quotes[0]['amount']

    @api.depends('monthly_payment', 'term_months', 'principal_amount', 'payment_frequency', 'start_date', 'type_', 'interest_rate')
    def _compute_total_interest(self):
        for record in self:
            record.total_interest = 0
            # Validar que existan todos los campos necesarios
            if not all([record.type_, record.principal_amount, record.start_date, 
                       record.term_months, record.interest_rate is not False]):
                continue
            
            quotes = self.generate_quotes(
                record.type_, record.principal_amount,
                record.start_date, record.term_months, record.interest_rate
            )
            if quotes:
                total_interest = sum(q['amount'] for q in quotes) - record.principal_amount
                record.total_interest = total_interest

    @api.depends('principal_amount', 'total_interest')
    def _compute_total_amount(self):
        for record in self:
            record.total_amount = record.principal_amount + record.total_interest

    @api.depends('principal_amount', 'payment_ids.principal_amount', 'payment_ids.state')
    def _compute_outstanding_balance(self):
        for record in self:
            paid_principal = sum(record.payment_ids.filtered(
                lambda p: p.state == 'paid').mapped('principal_amount'))
            record.outstanding_balance = record.principal_amount - paid_principal

    @api.constrains('company_id', 'account_id', 'debit_account_id', 'credit_account_id', 'interest_income_account_id')
    def _check_company_consistency(self):
        for record in self:
            if record.account_id and record.company_id != record.account_id.company_id:
                raise ValidationError(_('La cuenta debe pertenecer a la misma compañía.'))
            if record.debit_account_id and record.company_id not in record.debit_account_id.company_ids:
                raise ValidationError(_('La cuenta de préstamo por cobrar debe pertenecer a la misma compañía.'))
            if record.credit_account_id and record.company_id not in record.credit_account_id.company_ids:
                raise ValidationError(_('La cuenta de efectivo debe pertenecer a la misma compañía.'))
            if record.interest_income_account_id and record.company_id not in record.interest_income_account_id.company_ids:
                raise ValidationError(_('La cuenta de ingresos por intereses debe pertenecer a la misma compañía.'))

    # Si requiere garantía debe existir al menos un garante
    @api.constrains('warranty_required', 'warranty_ids')
    def _check_warranty_required(self):
        for record in self:
            if record.warranty_required and not record.warranty_ids:
                raise ValidationError(_("Debe seleccionar al menos un garante."))

    # El socio debe ser mayor de edad para adquirir un prestamo (18+)
    @api.constrains('partner_id')
    def _check_partner_is_adult(self):
        for record in self:
            partner = record.partner_id
            if not partner:
                continue

            if not partner.birth_date:
                raise ValidationError(_(
                "El socio debe tener fecha de nacimiento registrada para solicitar un préstamo."
            ))

            if (partner.age or 0) < 18:
                raise ValidationError(_(
                    "El socio debe ser mayor de edad (18+) para acceder a un préstamo."
                ))

    # Tasa de interés <= tasa máxima configurada por compañía (por defecto 28%)
    @api.constrains('interest_rate', 'company_id')
    def _check_interest_rate_max_company(self):
        for record in self:
            if not record.company_id or record.interest_rate is None:
                continue

            # Fallback a 28.0 en caso de que la config en la BD esté vacía (0.0)
            max_rate = record.company_id.max_loan_interest_rate or 28.0
            if record.interest_rate > max_rate:
                raise ValidationError(_(
                    "La tasa de interés (%.2f%%) no puede superar la tasa máxima configurada en la compañía '%s' (%.2f%%)."
                ) % (record.interest_rate, record.company_id.name, max_rate))

    @api.onchange('interest_rate')
    def _onchange_interest_rate(self):
        if self.interest_rate and self.company_id:
            max_rate = self.company_id.max_loan_interest_rate or 28.0
            if self.interest_rate > max_rate:
                return {
                    'warning': {
                        'title': _("Tasa de interés excedida"),
                        'message': _("La tasa ingresada (%.2f%%) supera la tasa máxima permitida por la compañía (%.2f%%). No se podrá guardar el préstamo.") % (self.interest_rate, max_rate)
                    }
                }

    def action_submit_for_approval(self):
        """Submit loan for approval"""
        self.ensure_one()
        if self.state != 'draft':
            raise UserError(_('Solo los préstamos en borrador pueden enviarse para aprobación.'))
        self.write({'state': 'pending_approval'})
        return True

    def action_approve(self):
        """Approve loan"""
        self.ensure_one()
        if not self.env.user.has_group('eps_banking.group_banking_manager'):
            raise UserError(_('No tiene permiso para aprobar préstamos.'))

        self.write({
            'state': 'approved',
            'approval_date': fields.Date.today(),
        })
        return True

    def action_reject(self):
        """Reject loan"""
        self.ensure_one()
        self.write({'state': 'rejected'})
        return True

    def _validate_warranty_requirements(self):
        """
        Valida que el préstamo cumpla con los requisitos de garantías
        configurados en la compañía según el monto del préstamo.
        """
        self.ensure_one()
        
        # Si la compañía no tiene activa la validación de garantías, no validar
        if not self.company_id.warranty_validation:
            return True
        
        # Buscar la configuración que aplica al monto del préstamo
        warranty_config = self.env['banking.warranty.configuration.line'].search([
            ('company_id', '=', self.company_id.id),
            ('min_amount', '<=', self.principal_amount),
            ('max_amount', '>=', self.principal_amount),
        ], limit=1)
        
        # Si no hay configuración para este rango de montos, no validar
        if not warranty_config:
            return True
        
        # Contar los garantes seleccionados
        warranty_count = len(self.warranty_ids)
        required_warranties = warranty_config.warranty_number
        
        # Validar que se cumplan con los garantes requeridos
        if warranty_count < required_warranties:
            raise UserError(_(
                'No se puede aprobar el préstamo.\n\n'
                'Según la configuración de la compañía, para un préstamo de %.2f se requieren %d garante(s).\n'
                'Actualmente tiene seleccionados %d garante(s).\n\n'
                'Por favor, seleccione %d garante(s) adicional(es) antes de aprobar el préstamo.'
            ) % (
                self.principal_amount,
                required_warranties,
                warranty_count,
                required_warranties - warranty_count
            ))
        
        return True

    def action_disburse(self):
        """Disburse loan funds"""
        self.ensure_one()
        if self.state != 'approved':
            raise UserError(_('Solo los préstamos aprobados pueden desembolsarse.'))

        # Validación: para desembolsar debe existir fecha de inicio
        if not self.start_date:
            raise UserError(_("Debe ingresar Fecha de Inicio antes de desembolsar el préstamo."))

        # Create disbursement transaction
        transaction = self._create_disbursement_transaction()
        transaction.action_post()

        # Generate payment schedule
        self.generate_payment_schedule()

        self.write({
            'state': 'active',
            'disbursement_date': fields.Date.today(),
            #  'start_date': fields.Date.today(),
            'disbursement_transaction_id': transaction.id,
        })
        return True

    def _create_disbursement_transaction(self):
        """Create disbursement transaction"""
        return self.env['banking.transaction'].create({
            'account_id': self.account_id.id,
            'transaction_type': 'loan_disbursement',
            'amount': self.principal_amount,
            'description': f'Desembolso de préstamo: {self.name}',
            'loan_id': self.id,
            'company_id': self.company_id.id,
        })

    # TODO: similar al cálculo de intereses, lo mejor sería tener este método
    # en un API independiente.
    def generate_payment_schedule(self):
        """Generate amortization schedule.

        Primera vez: genera el calendario completo y lo guarda como snapshot
        permanente (is_initial_schedule=True).

        Regenerar (con pagos ya hechos): borra solo las cuotas pendientes
        programadas no-iniciales, y regenera desde el mes siguiente al
        último pago, con el saldo real pendiente.
        """
        self.ensure_one()

        if not self.start_date:
            raise UserError(_("Debe ingresar Fecha de Inicio antes de generar el calendario."))

        # Solo se puede regenerar si existe al menos un abono de capital previo
        has_prepayment = self.env['banking.loan.payment'].with_context(
            active_test=False
        ).search_count([
            ('loan_id', '=', self.id),
            ('line_type', '=', 'prepayment'),
        ])

        # Si el calendario inicial ya fue generado y NO hay ningún abono → bloquear
        initial_exists = bool(
            self.env['banking.loan.payment'].with_context(active_test=False).search(
                [('loan_id', '=', self.id), ('is_initial_schedule', '=', True)],
                limit=1
            )
        )

        if initial_exists and not has_prepayment:
            raise UserError(_(
                'El calendario solo puede regenerarse después de haber registrado '
                'al menos un Abono de Capital. '
                'Use el botón "Abonar Capital" primero.'
            ))

        # ¿Ya existe el calendario inicial (snapshot permanente)?
        initial_exists = bool(
            self.env['banking.loan.payment'].with_context(active_test=False).search(
                [('loan_id', '=', self.id), ('is_initial_schedule', '=', True)],
                limit=1
            )
        )

        # Cuotas pagadas reales (state=paid, line_type=quota) para calcular
        # desde dónde y con qué saldo debe regenerarse el calendario.
        paid_quotas = self.env['banking.loan.payment'].with_context(
            active_test=False
        ).search([
            ('loan_id', '=', self.id),
            ('state', '=', 'paid'),
            ('line_type', '=', 'quota'),
        ], order='due_date asc')

        if initial_exists:
            # Borrar solo cuotas programadas no-iniciales y activas
            self.env['banking.loan.payment'].with_context(active_test=False).search([
                ('loan_id', '=', self.id),
                ('state', '=', 'scheduled'),
                ('line_type', '=', 'quota'),
                ('is_initial_schedule', '=', False),
                ('active', '=', True),
            ]).unlink()
        else:
            # Primera vez → borrar cualquier cuota programada (no hay iniciales aún)
            self.payment_ids.filtered(
                lambda p: p.state == 'scheduled' and p.line_type == 'quota'
            ).unlink()

        if paid_quotas:
            # Hay pagos → regenerar desde el mes siguiente al último pago
            last_paid_date = paid_quotas[-1].due_date
            paid_principal = sum(paid_quotas.mapped('principal_amount'))
            remaining_balance = round(self.principal_amount - paid_principal, 2)
            remaining_months = self.term_months - len(paid_quotas)

            if remaining_months <= 0 or remaining_balance <= 0:
                return  # Préstamo ya pagado, no hay nada que regenerar

            from dateutil.relativedelta import relativedelta as _rd
            next_date = last_paid_date + _rd(months=1)

            if self.type_ == 'IS':
                # IS estricto: interés siempre sobre capital ORIGINAL (self.principal_amount),
                # no sobre el saldo restante. Si no, violaría la definición de interés simple.
                monthly_rate = (self.interest_rate or 0.0) / 100 / 12
                fixed_interest = round(self.principal_amount * monthly_rate, 2)
                fixed_capital = round(remaining_balance / remaining_months, 2)
                quotes = []
                bal = remaining_balance
                for i in range(remaining_months):
                    cap = round(bal, 2) if i == remaining_months - 1 else fixed_capital
                    quotes.append({
                        'amount': round(cap + fixed_interest, 2),
                        'date': next_date + _rd(months=i),
                        'principal': cap,
                        'interest': fixed_interest,
                    })
                    bal = round(bal - cap, 2)
                balance = remaining_balance
            else:
                quotes = self.generate_quotes(
                    self.type_, remaining_balance, next_date,
                    remaining_months, self.interest_rate
                )
                balance = remaining_balance
        else:
            # Sin pagos → generar desde el inicio (fecha de inicio del préstamo)
            quotes = self.generate_quotes(
                self.type_, self.principal_amount,
                self.start_date, self.term_months, self.interest_rate
            )
            balance = self.principal_amount

        # Crear las nuevas cuotas
        for quote in quotes:
            balance = round(balance - quote['principal'], 2)
            self.env['banking.loan.payment'].create({
                'loan_id': self.id,
                'due_date': quote['date'],
                'payment_amount': abs(quote['amount']),
                'principal_amount': abs(quote['principal']),
                'interest_amount': abs(quote['interest']),
                'outstanding_balance': max(balance, 0),
                'state': 'scheduled',
                'line_type': 'quota',
                'active': True,
                # True solo en la primera generación → congelado para siempre
                'is_initial_schedule': not initial_exists and not paid_quotas,
            })


    def action_cancel(self):
        """Cancel loan"""
        self.ensure_one()
        if self.state in ['active', 'disbursed']:
            raise UserError(_('No se puede cancelar un préstamo activo o desembolsado.'))
        self.write({'state': 'cancelled'})
        return True

    # -----------------------------------------------------------------------
    # Abono de Capital — Recálculo de Tabla de Amortización
    # -----------------------------------------------------------------------

    def action_open_prepayment_wizard(self):
        """Abre el wizard de abono extraordinario de capital."""
        self.ensure_one()
        if self.state != 'active':
            raise UserError(_('Solo se puede abonar capital a préstamos activos.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Abonar Capital'),
            'res_model': 'banking.loan.prepayment.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_loan_id': self.id,
            },
        }

    def _save_amortization_pdf(self):
        """
        Genera el PDF del calendario de amortización actual y lo guarda
        como adjunto del préstamo (ir.attachment). Se llama antes de
        recalcular la tabla tras un abono, para conservar el historial.
        """
        self.ensure_one()
        try:
            report = self.env.ref('eps_banking.action_report_banking_loan_schedule')
            pdf_content, _ = self.env['ir.actions.report']._render_qweb_pdf(
                report, res_ids=self.ids
            )
            filename = (
                f"Tabla_Amortizacion_{self.name}_{fields.Date.today()}.pdf"
            )
            self.env['ir.attachment'].create({
                'name': filename,
                'type': 'binary',
                'datas': base64.b64encode(pdf_content),
                'res_model': 'banking.loan',
                'res_id': self.id,
                'mimetype': 'application/pdf',
                'description': (
                    f'Tabla de amortización antes del abono del {fields.Date.today()}'
                ),
            })
        except Exception:
            # No bloquear el flujo si el PDF falla (log el error)
            import logging
            logging.getLogger(__name__).warning(
                'No se pudo generar el PDF del calendario para el préstamo %s', self.name
            )

    def apply_prepayment(self, amount, scenario, date):
        """
        Aplica un abono extraordinario de capital al préstamo y recalcula
        la tabla de amortización según el escenario elegido.

        :param amount: Monto del abono
        :param scenario: 'reduce_quota' (mantener tiempo) | 'reduce_time' (mantener cuota)
        :param date: Fecha del abono
        """
        self.ensure_one()

        # --- Guardar PDF del calendario actual como historial ---
        self._save_amortization_pdf()

        # --- Obtener cuotas pendientes (activas y sin pagar) ---
        pending_payments = self.payment_ids.filtered(
            lambda p: p.active and p.state in ['scheduled', 'overdue']
            and p.line_type == 'quota'
        ).sorted('due_date')

        if not pending_payments:
            raise UserError(_('No hay cuotas pendientes para recalcular.'))

        # --- Saldo actual = suma de capitales pendientes ---
        current_balance = sum(pending_payments.mapped('principal_amount'))

        if amount <= 0:
            raise UserError(_('El monto del abono debe ser mayor a cero.'))
        if amount >= current_balance:
            raise UserError(_(
                'El monto del abono (%.2f) debe ser menor al saldo pendiente (%.2f).'
            ) % (amount, current_balance))

        new_balance = current_balance - amount
        # El abono reemplaza el mes actual. El nuevo calendario arranca desde
        # el mes SIGUIENTE con (n_pendientes - 1) meses.
        # Ejemplo: 19 cuotas pendientes, abono en mes 5 → 18 meses desde mes 6.
        next_date = pending_payments[0].due_date + relativedelta(months=1)
        remaining_months = len(pending_payments) - 1

        if remaining_months <= 0:
            raise UserError(_('No quedan meses suficientes para recalcular tras el abono.'))

        # --- 1. Marcar cuotas pendientes como inactivas (histórico) ---
        pending_payments.write({'active': False})

        # --- 2. Crear línea de registro del abono ---
        self.env['banking.loan.payment'].create({
            'loan_id': self.id,
            'due_date': date,
            'payment_amount': amount,
            'principal_amount': amount,
            'interest_amount': 0.0,
            'outstanding_balance': new_balance,
            'state': 'paid',
            'line_type': 'prepayment',
            'active': True,
        })

        # --- 2b. Registrar transacción bancaria del abono (aparece en cuenta del socio) ---
        if self.account_id:
            self.env['banking.transaction'].create({
                'account_id': self.account_id.id,
                'transaction_type': 'capital_prepayment',
                'amount': amount,
                'date': fields.Datetime.now(),
                'description': f'Abono de Capital — {self.name}',
                'loan_id': self.id,
                'state': 'posted',
            })

        # --- 3. Generar nuevo calendario según escenario ---
        if scenario == 'reduce_quota':
            # Escenario 1: mismo número de meses restantes, reducir cuota
            self._recalculate_reduce_quota(new_balance, remaining_months, next_date)
        elif scenario == 'reduce_time':
            # Escenario 2: mantener cuota/capital original, reducir tiempo
            self._recalculate_reduce_time(new_balance, next_date)
        else:
            raise UserError(_('Escenario inválido: %s') % scenario)

    def _recalculate_reduce_quota(self, new_balance, remaining_months, next_date):
        """
        Escenario 1: mantener el número de meses, reducir la cuota.

        FR / DE: reutiliza generate_quotes (interés sobre saldo pendiente).
        IS:      interés SIEMPRE sobre capital ORIGINAL; solo el capital
                 se recalcula (nuevo_saldo / meses_restantes).
        """
        if self.type_ == 'IS':
            # IS estricto: interés fijo = capital_original × tasa
            monthly_rate = (self.interest_rate or 0.0) / 100 / 12
            fixed_interest = round(self.principal_amount * monthly_rate, 2)
            fixed_capital = round(new_balance / remaining_months, 2)
            balance = new_balance
            due_date = next_date
            for i in range(remaining_months):
                # Última cuota: ajusta capital al saldo exacto
                if i == remaining_months - 1:
                    capital = round(balance, 2)
                else:
                    capital = fixed_capital
                payment = round(capital + fixed_interest, 2)
                balance = round(balance - capital, 2)
                self.env['banking.loan.payment'].create({
                    'loan_id': self.id,
                    'due_date': due_date,
                    'payment_amount': payment,
                    'principal_amount': capital,
                    'interest_amount': fixed_interest,
                    'outstanding_balance': max(balance, 0),
                    'state': 'scheduled',
                    'line_type': 'quota',
                    'active': True,
                })
                due_date += relativedelta(months=1)
        else:
            quotes = self.generate_quotes(
                self.type_, new_balance, next_date, remaining_months, self.interest_rate
            )
            balance = new_balance
            for quote in quotes:
                balance -= quote['principal']
                self.env['banking.loan.payment'].create({
                    'loan_id': self.id,
                    'due_date': quote['date'],
                    'payment_amount': abs(quote['amount']),
                    'principal_amount': abs(quote['principal']),
                    'interest_amount': abs(quote['interest']),
                    'outstanding_balance': max(balance, 0),
                    'state': 'scheduled',
                    'line_type': 'quota',
                    'active': True,
                })

    def _recalculate_reduce_time(self, new_balance, next_date):
        """
        Escenario 2: mantener la cuota (FR/IS) o el capital (DE), reducir tiempo.

        - FR / IS: cuota fija original, interés sobre saldo actual, capital = cuota - interés
        - DE:      capital fijo original, interés sobre saldo actual, cuota = capital + interés
        """
        monthly_rate = (self.interest_rate or 0.0) / 100 / 12
        balance = new_balance
        due_date = next_date
        MAX_ITERATIONS = 1200  # salvaguarda (100 años)
        i = 0

        if self.type_ == 'IS':
            # IS estricto: interés SIEMPRE sobre capital ORIGINAL
            # Capital fijo = el mismo que el préstamo original (P/n)
            # Al reducir tiempo: misma cuota, menos meses
            fixed_interest = round(self.principal_amount * monthly_rate, 2)
            fixed_capital = round(self.principal_amount / self.term_months, 2)

            while balance > 0.001 and i < MAX_ITERATIONS:
                # Última cuota: ajusta si el saldo es menor al capital fijo
                if balance <= fixed_capital:
                    capital = round(balance, 2)
                else:
                    capital = fixed_capital
                payment_amount = round(capital + fixed_interest, 2)
                balance = round(balance - capital, 2)

                self.env['banking.loan.payment'].create({
                    'loan_id': self.id,
                    'due_date': due_date,
                    'payment_amount': payment_amount,
                    'principal_amount': capital,
                    'interest_amount': fixed_interest,
                    'outstanding_balance': max(balance, 0),
                    'state': 'scheduled',
                    'line_type': 'quota',
                    'active': True,
                })
                due_date += relativedelta(months=1)
                i += 1

        elif self.type_ == 'FR':
            # FR: cuota fija original, interés sobre saldo pendiente
            fixed_quota = self.monthly_payment

            while balance > 0.001 and i < MAX_ITERATIONS:
                interest = round(balance * monthly_rate, 2)
                capital = round(fixed_quota - interest, 2)

                # Última cuota: el capital no puede superar el saldo
                if capital >= balance:
                    capital = round(balance, 2)
                    payment_amount = round(capital + interest, 2)
                else:
                    payment_amount = round(fixed_quota, 2)

                balance = round(balance - capital, 2)

                self.env['banking.loan.payment'].create({
                    'loan_id': self.id,
                    'due_date': due_date,
                    'payment_amount': payment_amount,
                    'principal_amount': capital,
                    'interest_amount': interest,
                    'outstanding_balance': max(balance, 0),
                    'state': 'scheduled',
                    'line_type': 'quota',
                    'active': True,
                })

                due_date += relativedelta(months=1)
                i += 1

        elif self.type_ == 'DE':
            # Capital fijo = capital original por período
            fixed_capital = self.principal_amount / self.term_months

            while balance > 0.001 and i < MAX_ITERATIONS:
                interest = round(balance * monthly_rate, 2)

                # Última cuota: el capital no puede superar el saldo
                if balance <= fixed_capital:
                    capital = round(balance, 2)
                else:
                    capital = round(fixed_capital, 2)

                payment_amount = round(capital + interest, 2)
                balance = round(balance - capital, 2)

                self.env['banking.loan.payment'].create({
                    'loan_id': self.id,
                    'due_date': due_date,
                    'payment_amount': payment_amount,
                    'principal_amount': capital,
                    'interest_amount': interest,
                    'outstanding_balance': max(balance, 0),
                    'state': 'scheduled',
                    'line_type': 'quota',
                    'active': True,
                })

                due_date += relativedelta(months=1)
                i += 1

    def generate_quotes_validation(self, type_, amount, date_start, months, interest_rate):

        if type_ not in ["DE", "FR", "IS"]:
            raise UserError("El tipo debe ser DE (alemán), FR (francés) ó IS (interés simple)")

        try:
            amount = float(amount)
        except Exception:
            raise UserError("El monto debe ser numérico.")

        if amount <= 0:
            raise UserError("El monto debe ser mayor a 0.")

        try:
            months = int(months)
        except Exception:
            raise UserError("Los meses deben ser un número entero.")

        if months <= 0:
            raise UserError("Los meses deben ser mayores a 0.")

        try:
            interest_rate = float(interest_rate)
        except Exception:
            raise UserError("La tasa de interés debe ser numérica.")

        if interest_rate < 0:
            raise UserError("La tasa de interés no puede ser negativa.")

        try:
            datetime.strptime(date_start, "%Y-%m-%d").date()
        except Exception:
            raise UserError("La fecha debe tener formato YYYY-MM-DD.")

    def generate_quotes_is(self, amount, date_start, months, monthly_rate):
        """
        Sistema de Interés Simple.
        - Capital fijo = P / n
        - Interés fijo = P × tasa_mensual (sobre el monto ORIGINAL, no sobre saldo)
        - Cuota fija = capital + interés
        - Última cuota: ajusta por redondeo para que principal + interest = payment exactamente
        """
        result = []
        start = fields.Date.to_date(date_start)

        # Interés fijo sobre el capital original (no sobre saldo decreciente)
        fixed_interest = round(amount * monthly_rate, 2)
        # Capital fijo por período
        fixed_capital = round(amount / months, 2)
        # Cuota = suma exacta de los dos componentes redondeados
        quota_amount = round(fixed_capital + fixed_interest, 2)

        accumulated_capital = 0.0

        for i in range(months):
            due_date = start + relativedelta(months=i)

            if i == months - 1:
                # Última cuota: capital = saldo real para absorber redondeos
                capital = round(amount - accumulated_capital, 2)
                payment = round(capital + fixed_interest, 2)
            else:
                capital = fixed_capital
                payment = quota_amount

            accumulated_capital += capital

            result.append({
                'amount': payment,
                'date': due_date,
                'principal': capital,
                'interest': fixed_interest,
            })
        return result

    def generate_quotes_fr(self, amount, date_start, months, monthly_rate):
        # --- Sistema Francés (anualidad constante) ---
        # Cuota FIJA calculada por fórmula de anualidad.
        # Capital VARIABLE (crece cada mes) = cuota − interés del mes.
        # Interés VARIABLE (baja cada mes) = saldo pendiente × tasa mensual.
        result = []
        start = fields.Date.to_date(date_start)
        balance = amount

        if monthly_rate > 0:
            # --- Fórmula Anualidad ---
            numerator = monthly_rate * ((1 + monthly_rate)**months)
            denominator = ((1 + monthly_rate)**months) - 1
            fixed_quota = amount * (numerator / denominator)
        else:
            fixed_quota = amount / months

        for i in range(months):
            due_date = start + relativedelta(months=i)
            interest = round(balance * monthly_rate, 2)

            # Última cuota: ajusta capital por acumulación de redondeo
            if i == months - 1:
                capital = round(balance, 2)
                payment = round(capital + interest, 2)
            else:
                capital = round(fixed_quota - interest, 2)
                payment = round(fixed_quota, 2)

            balance = round(balance - capital, 2)

            result.append({
                'amount': payment,
                'date': due_date,
                'principal': capital,
                'interest': interest,
            })
        return result

    def generate_quotes_de(self, amount, date_start, months, monthly_rate):
        """
        Sistema Alemán (Deutsche Annuität).
        - Capital fijo por período = P / n
        - Interés variable = saldo × tasa mensual (decrece cada mes)
        - Cuota variable = capital + interés (decrece cada mes)
        - Última cuota: ajuste por redondeo acumulado
        """
        result = []
        start = fields.Date.to_date(date_start)
        balance = amount
        # Capital fijo = monto / plazo (ej. 10000/24 = 416.6667)
        fixed_capital = amount / months

        for i in range(months):
            due_date = start + relativedelta(months=i)
            interest = round(balance * monthly_rate, 2)

            # Última cuota: ajusta capital al saldo exacto (elimina diferencias de centavos)
            if i == months - 1:
                capital = round(balance, 2)
                payment = round(capital + interest, 2)
            else:
                capital = round(fixed_capital, 2)
                payment = round(capital + interest, 2)

            balance = round(balance - capital, 2)

            result.append({
                'amount': payment,
                'date': due_date,
                'principal': capital,
                'interest': interest,
            })
        return result

    def generate_quotes(self, type_, amount, date_start, months, interest_rate):
        result = []
        if date_start and amount:
            # VALIDACIONES
            date_start = date_start.strftime("%Y-%m-%d")
            self.generate_quotes_validation(type_, amount, date_start, months, interest_rate)
            # Convertimos tasa anual a mensual
            monthly_rate = (interest_rate or 0.0) / 100 / 12
            # Enrutamiento
            if type_ == 'IS':
                result = self.generate_quotes_is(amount, date_start, months, monthly_rate)
            elif type_ == 'FR':
                result = self.generate_quotes_fr(amount, date_start, months, monthly_rate)
            elif type_ == 'DE':
                result = self.generate_quotes_de(amount, date_start, months, monthly_rate)
        return result
