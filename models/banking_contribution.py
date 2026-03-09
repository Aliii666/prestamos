# -*- coding: utf-8 -*-


from odoo import models, fields, api, _
from odoo.exceptions import ValidationError




class BankingContribution(models.Model):
   _name = 'banking.contribution'
   _description = 'Aportes para Caja de Ahorro'
   _inherit = ['mail.thread', 'mail.activity.mixin']
   _order = 'date desc, id desc'


   company_id = fields.Many2one(
       'res.company',
       string='Compañía',
       required=True,
       default=lambda self: self.env.company,
       index=True,
       tracking=True
   )

   partner_id = fields.Many2one(
        'res.partner',
        string='Socio',
        required=True,
        index=True,
        tracking=True
    )

    
   name = fields.Char(
       string='Descripción',
       required=True,
       tracking=True,
       help="Descripción del aporte"
   )
   date = fields.Date(
       string='Fecha del Aporte',
       required=True,
       default=fields.Date.context_today,
       tracking=True,
       help="Fecha en la que se registra el aporte."
   )
   amount = fields.Monetary(
       string='Monto',
       required=True,
       currency_field='currency_id',
       tracking=True,
       help="Monto del aporte a depositar"
   )
   currency_id = fields.Many2one(
       'res.currency',
       string='Moneda',
       required=True,
       default=lambda self: self.env.company.currency_id
   )
   type_ = fields.Selection([
       ('normal', 'Normal'),
       ('extra', 'Extra')
   ], string='Tipo de Aporte', required=True, default='normal', tracking=True,
       help="Normal: Aporte mensual o extraordinario planificado\n"
            "Extra: Aporte extraordinario adicional")

   # Mostrar fecha completa en formato dd-mm-YYYY (solo para vista list)
   date_display = fields.Char(
       string='Fecha',
       compute='_compute_date_display',
       store=False,
       readonly=True
   )

   _sql_constraints = [
       ('amount_positive', 'CHECK(amount > 0)',
        'El monto del aporte debe ser mayor a cero!')
   ]

   @api.depends('date')
   def _compute_date_display(self):
       for rec in self:
           rec.date_display = rec.date.strftime('%d-%m-%Y') if rec.date else ''

   @api.onchange('date', 'type_', 'amount')
   def _onchange_date_type(self):
       """Generar nombre automáticamente al cambiar fecha o tipo"""
       # Validar y corregir monto negativo
       if self.amount and self.amount < 0:
           self.amount = abs(self.amount)  # Convertir a positivo
           return {
               'warning': {
                   'title': _('Advertencia'),
                   'message': _('El monto del aporte no puede ser negativo. Se ha convertido a valor positivo.')
               }
           }
       
       # Validar fecha no futura y resetear si es futura
       if self.date:
           today = fields.Date.today()
           if self.date > today:
               self.date = today
               return {
                   'warning': {
                       'title': _('Advertencia'),
                       'message': _('La fecha del aporte no puede ser futura. Se ha ajustado a la fecha de hoy: %s') % today.strftime('%d/%m/%Y')
                   }
               }
       
       # Generar nombre
       if self.date and self.type_:
           type_str = dict(self._fields['type_'].selection).get(self.type_)
           self.name = f"Aporte {type_str} - {self.date}"

   @api.constrains('date')
   def _check_date(self):
       """Validar que la fecha no sea futura"""
       for record in self:
           today = fields.Date.today()
           if record.date and record.date > today:
               raise ValidationError(
                   _("La fecha del aporte no puede ser futura. "
                     "La fecha máxima permitida es: %s") % today.strftime('%d/%m/%Y')
               )

   @api.constrains('amount')
   def _check_amount(self):
       """Validar que el monto sea positivo"""
       for record in self:
           if record.amount <= 0:
               raise ValidationError(_("El monto del aporte debe ser mayor a cero."))


   @api.model_create_multi
   def create(self, vals_list):
       """Generar nombre automáticamente"""
       for vals in vals_list:
           # Siempre generar el nombre automáticamente
           date_str = vals.get('date', str(fields.Date.today()))
           type_str = dict(self._fields['type_'].selection).get(vals.get('type_', 'normal'))
           vals['name'] = f"Aporte {type_str} - {date_str}"
       return super().create(vals_list)
