# -*- coding: utf-8 -*-
from odoo.tests import tagged
from odoo.exceptions import ValidationError

from .common import BankingTestCommon, generate_valid_ec_cedula


@tagged('at_install', '-post_install')
class TestPartnerValidations(BankingTestCommon):

    def test_partner_cedula_positive(self):
        # Generar una cédula válida
        valid = generate_valid_ec_cedula("010203040")

        partner = self.env['res.partner'].create({
            'name': 'Socio Cédula Válida',
            'company_id': self.company.id,
            'eps_customer': True,
            'tipo_id': 'cedula',
            'identifier': valid,
            'birth_date': '1990-01-01',
        })

        self.assertEqual(partner.identifier, valid)

    def test_partner_cedula_negative_invalid(self):
        # Genero una cédula válida y luego daño el último dígito (verificador)
        valid = generate_valid_ec_cedula("010203040")
        bad_last = (int(valid[-1]) + 1) % 10
        invalid = valid[:-1] + str(bad_last)

        def _do():
            self.env['res.partner'].create({
                'name': 'Socio Cédula Inválida',
                'company_id': self.company.id,
                'eps_customer': True,
                'tipo_id': 'cedula',
                'identifier': invalid,
                'birth_date': '1990-01-01',
            })

        self.assertRaisesValidation(_do, "Cédula")

    def test_partner_passport_positive_uppercase(self):
        # Debe convertir a mayúsculas (por override en create/write)
        p = self.env['res.partner'].create({
            'name': 'Socio Pasaporte lower',
            'company_id': self.company.id,
            'eps_customer': True,
            'tipo_id': 'pasaporte',
            'identifier': 'ab123456',
            'birth_date': '1990-01-01',
        })
        self.assertEqual(p.identifier, 'AB123456')

    def test_partner_passport_negative_format(self):
        # Formato inválido: debe ser alfanumérico y 6-20 chars
        def _do():
            self.env['res.partner'].create({
                'name': 'Socio Pasaporte Malo',
                'company_id': self.company.id,
                'eps_customer': True,
                'tipo_id': 'pasaporte',
                'identifier': 'ABC-12',
                'birth_date': '1990-01-01',
            })

        self.assertRaisesValidation(_do, "Pasaporte")