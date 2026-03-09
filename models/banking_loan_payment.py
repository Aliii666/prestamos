# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class BankingLoanPayment(models.Model):
    _name = 'banking.loan.payment'
    _description = 'Pago de Préstamo'
    _order = 'due_date'

    company_id = fields.Many2one(
        'res.company',
        related='loan_id.company_id',
        store=True,
        index=True
    )
    name = fields.Char(
        string='Referencia de Pago',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('Nuevo')
    )
    loan_id = fields.Many2one(
        'banking.loan',
        string='Préstamo',
        required=True,
        ondelete='cascade',
        domain="[('company_id', '=', company_id)]"
    )

    date = fields.Date(string='Fecha de Pago')
    due_date = fields.Date(string='Fecha de Vencimiento', required=True)

    payment_amount = fields.Monetary(
        string='Monto de Pago',
        required=True,
        currency_field='currency_id'
    )
    principal_amount = fields.Monetary(
        string='Principal',
        required=True,
        currency_field='currency_id'
    )
    interest_amount = fields.Monetary(
        string='Interés',
        required=True,
        currency_field='currency_id'
    )
    outstanding_balance = fields.Monetary(
        string='Saldo Después del Pago',
        currency_field='currency_id'
    )
    late_fee = fields.Monetary(string='Mora', currency_field='currency_id')

    currency_id = fields.Many2one('res.currency', related='loan_id.currency_id', store=True)

    state = fields.Selection([
        ('scheduled', 'Programado'),
        ('paid', 'Pagado'),
        ('overdue', 'Vencido'),
        ('cancelled', 'Cancelado')
    ], string='Estado', default='scheduled')

    # Permite desactivar cuotas al hacer recálculo sin perder el historial
    active = fields.Boolean(
        string='Activo',
        default=True,
        help='Las cuotas inactivas son históricas (generadas antes de un abono de capital).'
    )

    # Distingue cuotas normales de líneas de abono extraordinario
    line_type = fields.Selection([
        ('quota', 'Cuota'),
        ('prepayment', 'Abono de Capital'),
    ], string='Tipo de Línea', default='quota', required=True)

    # Marca las cuotas del calendario ORIGINAL (generado al desembolsar).
    # Estas cuotas NUNCA se borran — solo se desactivan si hay un abono.
    # Sirve para el tab "Calendario de Pagos Inicial" (snapshot congelado).
    is_initial_schedule = fields.Boolean(
        string='Calendario Inicial',
        default=False,
        help='True = cuota del calendario original al desembolso. Nunca se modifica.'
    )


    transaction_id = fields.Many2one('banking.transaction', string='Transacción de Pago', readonly=True)
    move_id = fields.Many2one('account.move', string='Asiento Contable', readonly=True)
    payment_date = fields.Date(string='Fecha Real de Pago')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('Nuevo')) == _('Nuevo'):
                vals['name'] = self.env['ir.sequence'].next_by_code('banking.loan.payment') or _('Nuevo')
        return super().create(vals_list)

    def action_pay(self):
        """Process payment"""
        self.ensure_one()
        if self.state not in ['scheduled', 'overdue']:
            raise UserError(_('Solo los pagos programados o vencidos pueden ser pagados.'))

        # Create payment transaction
        transaction = self._create_payment_transaction()
        transaction.action_post()

        # Create accounting move
        move = self._create_account_move()

        # Update payment
        self.write({
            'state': 'paid',
            'payment_date': fields.Date.today(),
            'transaction_id': transaction.id,
            'move_id': move.id,
        })

        # Check if loan is fully paid
        if self.loan_id.outstanding_balance == 0:
            self.loan_id.write({'state': 'paid'})

    def _create_payment_transaction(self):
        """Create bank transaction"""
        return self.env['banking.transaction'].create({
            'account_id': self.loan_id.account_id.id,
            'transaction_type': 'loan_payment',
            'amount': self.payment_amount + self.late_fee,
            'description': f'Pago de préstamo: {self.loan_id.name}',
            'loan_id': self.loan_id.id,
            'company_id': self.company_id.id,
        })

    def _create_account_move(self):
        """Create accounting entry — always balanced:
           Debit  = payment_amount + late_fee (total cobrado)
           Credit = principal + interest_credit + late_fee
           interest_credit = total_debit - principal - late_fee  (absorbs rounding)
        """
        total_debit = round(self.payment_amount + self.late_fee, 2)
        principal_credit = round(self.principal_amount, 2)
        # Interés = lo que queda tras principal + mora (garantiza balance)
        interest_credit = round(total_debit - principal_credit - self.late_fee, 2)

        lines = [
            # Débito: cuenta bancaria (dinero que entra)
            (0, 0, {
                'account_id': self.loan_id.credit_account_id.id,
                'debit': total_debit,
                'credit': 0.0,
                'partner_id': self.loan_id.partner_id.id,
            }),
            # Crédito: cuenta por cobrar (capital)
            (0, 0, {
                'account_id': self.loan_id.debit_account_id.id,
                'debit': 0.0,
                'credit': principal_credit,
                'partner_id': self.loan_id.partner_id.id,
            }),
        ]

        # Crédito: ingreso por interés (solo si hay interés real)
        if interest_credit > 0 and self.loan_id.interest_income_account_id:
            lines.append((0, 0, {
                'account_id': self.loan_id.interest_income_account_id.id,
                'debit': 0.0,
                'credit': interest_credit,
                'partner_id': self.loan_id.partner_id.id,
            }))
        elif interest_credit != 0:
            # Si hay interés pero no está configurada la cuenta, va al capital
            # para no dejar el asiento desbalanceado
            lines[1] = (0, 0, {
                'account_id': self.loan_id.debit_account_id.id,
                'debit': 0.0,
                'credit': round(principal_credit + interest_credit, 2),
                'partner_id': self.loan_id.partner_id.id,
            })

        # Crédito: mora (si aplica)
        if self.late_fee > 0 and self.loan_id.interest_income_account_id:
            lines.append((0, 0, {
                'account_id': self.loan_id.interest_income_account_id.id,
                'debit': 0.0,
                'credit': round(self.late_fee, 2),
                'partner_id': self.loan_id.partner_id.id,
            }))

        move_vals = {
            'journal_id': self.loan_id.account_id.account_journal_id.id,
            'date': fields.Date.today(),
            'ref': self.name,
            'company_id': self.company_id.id,
            'line_ids': lines,
        }
        move = self.env['account.move'].create(move_vals)
        move.action_post()
        return move

    def check_overdue(self):
        """Mark payment as overdue if past due date"""
        today = fields.Date.today()
        for record in self:
            if record.state == 'scheduled' and record.due_date < today:
                late_fee = record.calculate_late_fee()
                record.write({
                    'state': 'overdue',
                    'late_fee': late_fee,
                })

    def calculate_late_fee(self):
        """Calculate late fee"""
        days_late = (fields.Date.today() - self.due_date).days
        # Simple 1% penalty per month late
        return self.payment_amount * 0.01 * (days_late / 30)

    def action_cancel(self):
        """Cancel scheduled payment"""
        self.ensure_one()
        if self.state != 'scheduled':
            raise UserError(_('Solo los pagos programados pueden ser cancelados.'))
        self.write({'state': 'cancelled'})
