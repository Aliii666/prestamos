# -*- coding: utf-8 -*-

import re
from datetime import date

from odoo import models, fields, api
from odoo.exceptions import ValidationError
from stdnum.ec import ci


class Partner(models.Model):
    _inherit = 'res.partner'

    company_id = fields.Many2one(
        'res.company', # Es buena práctica especificar el modelo
        default=False, # Por defecto False para que los socios EPS sean GLOBALES y no den conflictos Odoo.
    )
    eps_customer = fields.Boolean(
        string='Socio EPS',
        default=True,
        tracking=True,
        help='Indica que esta persona es un socio activo de la EPS (Entidad de Promoción y Servicios). '
             'Activo: el socio tiene acceso a cuentas, préstamos y servicios. '
             'Inactivo: el registro existe pero no tiene acceso a los servicios EPS.'
    )
    tipo_id = fields.Selection([
        ('cedula', 'Cédula'),
        ('pasaporte', 'Pasaporte')
    ], string='Tipo ID', default='cedula', required=True, tracking=True)
    identifier = fields.Char('Identificador', required=True, tracking=True)

    ci = fields.Char('Cédula (Deprecated)')
    pasaporte = fields.Char('Pasaporte (Deprecated)')
    incoming_date = fields.Date('Fecha de Ingreso', tracking=True)
    birth_date = fields.Date('Fecha de Nacimiento', tracking=True)
    age = fields.Integer('Edad', compute='_compute_age', store=True)
    elderly = fields.Boolean(
        'Tercera Edad',
        compute='_compute_elderly',
        store=True,
        tracking=True
    )
    gender = fields.Selection([
        ('male', 'Masculino'),
        ('female', 'Femenino'),
        ('non_binary', 'No binario'),
        ('other', 'Otro'),
        ('prefer_not', 'Prefiero no decirlo'),
    ], 'Género', tracking=True)
    gender_other = fields.Char(
        string='Género (especifique)',
        help='Ingrese su género cuando selecciona la opción "Otro".',
        tracking=True,
    )
    disability = fields.Boolean('Discapacidad', default=False, tracking=True)
    household_head = fields.Boolean('Cabeza de Hogar', default=False, tracking=True)
    email = fields.Char(tracking=True)
    phone = fields.Char(tracking=True)
    mobile = fields.Char(tracking=True)

    # Nuevo campo para identificar la empresa donde trabaja, sin heredar comercialmente el facturador.
    employer_id = fields.Many2one(
        'res.partner',
        string='Organización o Institución donde trabaja',
        domain="[('is_company', '=', True)]",
        help="Institución a la que pertenece el socio. A diferencia de 'Compañía Padre', este campo no afecta la facturación ni la contabilidad cruzada del socio ni restringe la compañía de Odoo."
    )

    is_in_active_company = fields.Boolean(
        compute='_compute_is_in_active_company',
        search='_search_is_in_active_company',
        string='En empresa activa',
        help="Campo técnico oculto usado por las vistas para mostrar solo socios que pertenezcan a las empresas actualmente seleccionadas por el usuario en sistema multi-empresa."
    )

    @api.depends_context('company')
    def _compute_is_in_active_company(self):
        # Obtiene los res.partner (instituciones) vinculados a las compañías marcadas en la interfaz de Odoo
        active_company_partners = self.env.companies.mapped('partner_id').ids
        for partner in self:
            # Es verdadero si NO tiene organización, o si la organización es una de las empresas marcadas arriba.
            partner.is_in_active_company = not partner.employer_id or (partner.employer_id.id in active_company_partners)

    @api.model
    def _search_is_in_active_company(self, operator, value):
        """
        Filtro multi-empresa SIMPLIFICADO.
        Cuando el filtro 'Sin organización' está activo, devolvemos dominio vacío para mostrar TODO.
        """
        # Si el filtro "Sin organización" está activo → NO filtramos por empresa
        if self.env.context.get('search_default_no_organization', False):
            return []  # Dominio vacío = muestra todos (con y sin organización)

        # Lógica normal: solo socios con organización en empresas seleccionadas
        cids = self.env.context.get('allowed_company_ids', self.env.companies.ids)
        if not cids:
            return [('id', '=', False)]

        companies = self.env['res.company'].browse(cids)
        active_employer_ids = companies.mapped('partner_id').ids

        want_true = (operator in ('=', 'in') and bool(value)) or (operator in ('!=', 'not in') and not bool(value))

        if want_true:
            return [('employer_id', 'in', active_employer_ids)]  # QUITAMOS el '!= False' aquí
        else:
            return [('employer_id', 'not in', active_employer_ids)]

    # Filtro directo para "Sin organización" (reemplaza el campo computed)
    def _search_no_organization_filter(self, operator, value):
        """ Filtro directo en el XML, no necesita campo computed """
        if operator == '=' and value:
            return [('employer_id', '=', False)]
        return [('employer_id', '!=', False)]




    # --- Aportes de membresía del socio ---
    contribution_ids = fields.One2many(
        'banking.contribution',
        'partner_id',
        string='Aportes',
        readonly=True,
    )

    # --- Transacciones bancarias del socio (via cuenta) ---
    banking_transaction_ids = fields.One2many(
        'banking.transaction',
        'partner_id',
        string='Transacciones',
        readonly=True,
    )

    parentesco = fields.Selection([
        ('padre', 'Padre'),
        ('madre', 'Madre'),
        ('hijo', 'Hijo/a'),
        ('hermano', 'Hermano/a'),
        ('abuelo', 'Abuelo/a'),
        ('nieto', 'Nieto/a'),
        ('tio', 'Tío/a'),
        ('sobrino', 'Sobrino/a'),
        ('primo', 'Primo/a'),
        ('conyugue', 'Cónyuge / Pareja'),
        ('otro', 'Otro familiar'),
    ], string='Parentesco', tracking=True,
       help='Relación familiar del contacto con el socio principal.')

    # --- INICIO ISSUE #33: VALORES POR DEFECTO ---
    @api.model
    def default_get(self, fields_list):
        """
        Precarga valores por defecto:
        - País: Ecuador
        - Provincia: Pichincha
        - Idioma: Español
        - Tipo de contacto: Contacto (no Otro)
        - Cuando es contacto hijo: NO hereda la dirección del padre
        """
        defaults = super().default_get(fields_list)

        # Tipo de contacto por defecto → 'contact' (no 'other')
        if 'type' in fields_list and 'type' not in defaults:
            defaults['type'] = 'contact'

        # Si es un contacto hijo (se abre desde la pestaña Contactos de un socio),
        # limpiar los campos de dirección heredados del padre — cada contacto
        # tiene su propia dirección y no debe heredar la del socio.
        is_child_contact = bool(self.env.context.get('default_parent_id'))
        if is_child_contact:
            for field in ('street', 'street2', 'city', 'zip'):
                if field in fields_list:
                    defaults[field] = ''
            # Limpiar ciudad/ZIP que Odoo puede haber heredado del padre
            defaults.pop('city', None)
            defaults.pop('zip', None)
            defaults['street'] = ''
            defaults['street2'] = ''

        # Buscar Ecuador por las siglas EC
        ecuador = self.env['res.country'].search([('code', '=', 'EC')], limit=1)

        if ecuador:
            defaults['country_id'] = ecuador.id

            pichincha = self.env['res.country.state'].search([
                ('name', 'ilike', 'Pichincha'),
                ('country_id', '=', ecuador.id)
            ], limit=1)

            if pichincha:
                defaults['state_id'] = pichincha.id

        # Asignar Idioma
        lang = self.env['res.lang'].search([
            ('code', 'in', ['es_EC', 'es_ES']),
            ('active', '=', True)
        ], limit=1)

        if lang:
            defaults['lang'] = lang.code

        return defaults
    # --- FIN ISSUE #33 ---

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('tipo_id') == 'pasaporte' and vals.get('identifier'):
                vals['identifier'] = vals['identifier'].upper()
        return super().create(vals_list)

    @api.depends('birth_date')
    def _compute_age(self):
        today = fields.Date.context_today(self)
        for record in self:
            if not record.birth_date:
                record.age = 0
                continue

            age = today.year - record.birth_date.year
            if (today.month, today.day) < (record.birth_date.month, record.birth_date.day):
                age -= 1

            record.age = max(age, 0)

    @api.depends('age')
    def _compute_elderly(self):
        for record in self:
            record.elderly = bool(record.age and record.age >= 65)

    @api.constrains('birth_date')
    def _check_birth_date_not_future(self):
        today = fields.Date.context_today(self)
        for record in self:
            if record.birth_date and record.birth_date > today:
                raise ValidationError("La fecha de nacimiento no puede ser mayor a la fecha actual.")

    def write(self, vals):
        if vals.get('tipo_id') == 'pasaporte' and vals.get('identifier'):
            vals['identifier'] = vals['identifier'].upper()
        elif 'identifier' in vals and any(r.tipo_id == 'pasaporte' for r in self):
            vals['identifier'] = vals['identifier'].upper()
        return super().write(vals)

    @api.constrains('identifier', 'tipo_id')
    def _constrains_identifier(self):
        for record in self:
            if not record.identifier:
                continue

            identifier = record.identifier.strip()

            if record.tipo_id == 'cedula':
                # ── Cédula ecuatoriana ──────────────────────────────────────────
                # Debe tener exactamente 10 dígitos numéricos.
                if not identifier.isdigit() or len(identifier) != 10:
                    raise ValidationError(
                        f"Cédula «{identifier}» inválida para {record.name}. "
                        f"Debe contener exactamente 10 dígitos numéricos."
                    )
                # Validación de dígito verificador (algoritmo módulo 10 del BCE).
                if not ci.is_valid(identifier):
                    raise ValidationError(
                        f"Cédula «{identifier}» inválida para {record.name}. "
                        f"El dígito verificador no es correcto."
                    )

            elif record.tipo_id == 'pasaporte':
                # ── Pasaporte OACI / ICAO ───────────────────────────────────────
                # Estándar ICAO 9303: 8-9 caracteres alfanuméricos (letras A-Z y dígitos).
                # Se permite flexibilidad para emitentes fuera del estándar: mín 6, máx 12.
                passport_clean = identifier.upper()
                passport_pattern = r'^[A-Z0-9]{6,12}$'
                if not re.match(passport_pattern, passport_clean):
                    raise ValidationError(
                        f"Pasaporte «{identifier}» inválido para {record.name}. "
                        f"Debe contener entre 6 y 12 caracteres alfanuméricos (letras y números, sin espacios ni símbolos)."
                    )

    # --- INICIO ISSUE #XX: APORTES (AÑO ACTUAL) ---
    paid_amount_year = fields.Float(
        'Aportado (año actual)',
        compute='_compute_contribution_year_amounts',
    )

    pending_amount = fields.Float(
        'Monto pendiente (año actual)',
        compute='_compute_contribution_year_amounts',
    )

    def _get_monthly_contribution_amount(self):
        """
        Devuelve el monto mensual definido en la configuración (issue #34).
        Ajustar el nombre del campo según como se haya implementado.
        """
        self.ensure_one()
        return getattr(self.company_id, 'monthly_contribution_amount', 0.0) or 0.0

    def _compute_contribution_year_amounts(self):
        today = fields.Date.context_today(self)
        year = today.year
        month_due = today.month

        date_from = date(year, 1, 1)
        date_to = today

        partner_ids = [p.id for p in self]
        if not partner_ids:
            for p in self:
                p.paid_amount_year = 0.0
                p.pending_amount = 0.0
            return

        # Total aportado en el año (hasta la fecha actual) por SQL para rendimiento
        self.env.cr.execute("""
            SELECT partner_id, COALESCE(SUM(amount), 0)
              FROM banking_contribution
             WHERE partner_id = ANY(%s)
               AND type_ = 'normal'
               AND date >= %s
               AND date <= %s
          GROUP BY partner_id
        """, (partner_ids, date_from, date_to))

        paid_map = dict(self.env.cr.fetchall())

        for partner in self:
            monthly = partner._get_monthly_contribution_amount()
            expected = monthly * month_due
            paid = paid_map.get(partner.id, 0.0)

            partner.paid_amount_year = paid
            partner.pending_amount = max(0.0, expected - paid)
    # --- FIN ISSUE #XX ---
