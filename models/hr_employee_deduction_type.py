# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class HrEmployeeDeductionType(models.Model):
    _name = 'hr.employee.deduction.type'
    _description = 'Employee Deduction Type'
    _order = 'sequence, name'

    name = fields.Char(string='Name', required=True, translate=True)
    code = fields.Char(
        string='Code',
        required=True,
        help='Technical code used for migration and reporting (e.g. court_case, tel_deduction).',
    )
    sequence = fields.Integer(string='Sequence', default=10)
    active = fields.Boolean(default=True)
    description = fields.Text(string='Description')

    has_installments = fields.Boolean(
        string='Has Installments',
        default=True,
        help='If disabled, installment count is hidden (e.g. infinite / open-ended deductions).',
    )
    is_infinite = fields.Boolean(
        string='Infinite / Open-Ended',
        default=False,
        help='No fixed installment plan. Payroll deduction runs unlimited until closed or balance is paid.',
    )
    is_tel_deduction = fields.Boolean(
        string='Telephone Deduction Breakdown',
        default=False,
        help='Show International Calls/SMS, Gift Package, Over/Under Adjustment and Excess Usage fields.',
    )

    _code_uniq = models.Constraint(
        'UNIQUE(code)',
        'Deduction type code must be unique.',
    )

    @api.constrains('is_infinite', 'has_installments', 'is_tel_deduction')
    def _check_flags(self):
        for rec in self:
            if rec.is_infinite and rec.has_installments:
                raise ValidationError(
                    _('Infinite types cannot use installments. Disable "Has Installments".')
                )
            if rec.is_tel_deduction and rec.is_infinite:
                raise ValidationError(
                    _('Telephone deduction types cannot be infinite.')
                )

    @api.onchange('is_infinite')
    def _onchange_is_infinite(self):
        if self.is_infinite:
            self.has_installments = False
