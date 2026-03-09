# -*- coding: utf-8 -*-

from odoo import models, fields, api
from odoo.exceptions import UserError, ValidationError


class BankingPartnerReportWizard(models.TransientModel):
    _name = 'banking.partner.report.wizard'
    _description = 'Wizard: Listado de Socios'

    state = fields.Selection([
        ('draft', 'Parámetros'),
        ('preview', 'Vista Previa'),
    ], default='draft', string='Estado')

    company_id = fields.Many2one(
        'res.company',
        string='Compañía',
        required=True,
        default=lambda self: self.env.company,
    )
    date_start = fields.Date(
        string='Fecha Inicio',
        required=True,
    )
    date_end = fields.Date(
        string='Fecha Fin',
        required=True,
    )
    account_ids = fields.Many2many(
        'banking.account',
        string='Cuentas',
        readonly=True,
    )

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for record in self:
            if record.date_start and record.date_end and record.date_start > record.date_end:
                raise ValidationError(
                    'La Fecha Inicio no puede ser mayor que la Fecha Fin.'
                )

    def get_accounts(self):
        """Retorna las cuentas bancarias filtradas por compañía y rango de fechas."""
        self.ensure_one()
        return self.env['banking.account'].search([
            ('company_id', '=', self.company_id.id),
            ('opening_date', '>=', self.date_start),
            ('opening_date', '<=', self.date_end),
        ], order='opening_date asc, name asc')

    def action_preview(self):
        """Carga los datos y avanza al estado de vista previa."""
        self.ensure_one()
        accounts = self.get_accounts()
        if not accounts:
            raise UserError(
                'No se encontraron socios para la compañía y rango de fechas seleccionados.\n'
                'Por favor, seleccione un rango de fechas válido o verifique que la compañía sea la correcta.'
            )
        self.write({
            'state': 'preview',
            'account_ids': [(6, 0, accounts.ids)],
        })
        # Reabre el mismo wizard en el nuevo estado
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def action_print_report(self):
        """Genera el PDF con los datos ya filtrados."""
        self.ensure_one()
        return self.env.ref(
            'eps_banking.action_report_banking_partner_list'
        ).report_action(self)
