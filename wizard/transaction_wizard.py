from odoo import models, fields, api

class TransactionWizard(models.TransientModel):
    _name = 'banking.transaction.wizard'
    _description = 'Reporte de Transacciones'

    bank_account_id = fields.Many2one('banking.account', string='Cuenta Bancaria', required=True)
    date_start = fields.Date(string='Fecha de Inicio', required=True)
    date_end = fields.Date(string='Fecha Final', required=True)

    def action_print_report(self):
        #En esta funcion llama al reporte PDF
        return self.env.ref('eps_banking.action_report_transactions').report_action(self)
        