# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class BankingWarrantyConfigurationLine(models.Model):
    _name = 'banking.warranty.configuration.line'
    _description = 'Configuración de Garantías por Monto'
    _order = 'min_amount'

    company_id = fields.Many2one(
        'res.company',
        string='Compañía',
        required=True,
        ondelete='cascade',
        index=True
    )

    min_amount = fields.Float(
        string='Monto Mínimo',
        required=True,
        digits=(16, 2),
        help='Monto mínimo para aplicar esta regla de garantías'
    )

    max_amount = fields.Float(
        string='Monto Máximo',
        required=True,
        digits=(16, 2),
        help='Monto máximo para aplicar esta regla de garantías'
    )

    warranty_number = fields.Integer(
        string='Garantes',
        required=True,
        default=0,
        help='Cantidad de garantes requeridos para préstamos en este rango de montos'
    )

    # Validaciones en tiempo real
    @api.onchange('min_amount')
    def _onchange_min_amount(self):
        if self.min_amount and self.min_amount < 0:
            self.min_amount = 0
            return {
                'warning': {
                    'title': _('Valor no válido'),
                    'message': _('El monto mínimo no puede ser negativo. Se ha ajustado a 0.')
                }
            }

    @api.onchange('max_amount')
    def _onchange_max_amount(self):
        if self.max_amount and self.max_amount < 0:
            self.max_amount = 0
            return {
                'warning': {
                    'title': _('Valor no válido'),
                    'message': _('El monto máximo no puede ser negativo. Se ha ajustado a 0.')
                }
            }

    @api.onchange('warranty_number')
    def _onchange_warranty_number(self):
        if self.warranty_number and self.warranty_number < 0:
            self.warranty_number = 0
            return {
                'warning': {
                    'title': _('Valor no válido'),
                    'message': _('El número de garantes no puede ser negativo. Se ha ajustado a 0.')
                }
            }

    # Validación: min_amount debe ser menor que max_amount
    @api.constrains('min_amount', 'max_amount')
    def _check_amount_range(self):
        for record in self:
            if record.min_amount < 0:
                raise ValidationError(_('El monto mínimo no puede ser negativo.'))
            
            if record.max_amount < 0:
                raise ValidationError(_('El monto máximo no puede ser negativo.'))
            
            if record.min_amount >= record.max_amount:
                raise ValidationError(_(
                    'El monto mínimo (%.2f) debe ser menor que el monto máximo (%.2f).'
                ) % (record.min_amount, record.max_amount))

    # Validación: warranty_number no puede ser negativo
    @api.constrains('warranty_number')
    def _check_warranty_number(self):
        for record in self:
            if record.warranty_number < 0:
                raise ValidationError(_('El número de garantes no puede ser negativo.'))

    # Validación: no permitir rangos solapados para la misma compañía
    @api.constrains('company_id', 'min_amount', 'max_amount')
    def _check_no_overlapping_ranges(self):
        for record in self:
            overlapping = self.search([
                ('id', '!=', record.id),
                ('company_id', '=', record.company_id.id),
                '|', '|',
                '&', ('min_amount', '<=', record.min_amount), ('max_amount', '>', record.min_amount),
                '&', ('min_amount', '<', record.max_amount), ('max_amount', '>=', record.max_amount),
                '&', ('min_amount', '>=', record.min_amount), ('max_amount', '<=', record.max_amount),
            ])
            
            if overlapping:
                raise ValidationError(_(
                    'Ya existe una configuración de garantías con este rango de montos.\n'
                    'Verifica las configuraciones existentes: %.2f - %.2f'
                ) % (overlapping[0].min_amount, overlapping[0].max_amount))
