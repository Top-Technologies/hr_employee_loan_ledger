# -*- coding: utf-8 -*-
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.tools import float_round


class HrEmployeeLoanScheduleWizard(models.TransientModel):
    _name = 'hr.employee.loan.schedule.wizard'
    _description = 'Employee Loan Amortization Schedule Preview'

    loan_id = fields.Many2one(
        comodel_name='hr.employee.loan',
        string='Loan',
        required=True,
        readonly=True,
    )
    currency_id = fields.Many2one(
        related='loan_id.currency_id',
        readonly=True,
    )
    line_ids = fields.One2many(
        comodel_name='hr.employee.loan.schedule.wizard.line',
        inverse_name='wizard_id',
        string='Schedule',
    )

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        loan = self.env['hr.employee.loan'].browse(
            self.env.context.get('default_loan_id')
            or self.env.context.get('active_id')
        )
        if loan:
            res['loan_id'] = loan.id
        return res

    @api.model_create_multi
    def create(self, vals_list):
        wizards = super().create(vals_list)
        for wizard in wizards:
            wizard._generate_preview_lines()
        return wizards

    def _generate_preview_lines(self):
        self.ensure_one()
        self.line_ids.unlink()
        loan = self.loan_id
        currency = loan.currency_id
        schedule = loan._build_amortization_schedule()
        start_date = loan.loan_date or fields.Date.context_today(loan)
        balance = loan.principal_amount
        lines = []
        for idx, row in enumerate(schedule, start=1):
            balance = float_round(
                row['balance'], precision_rounding=currency.rounding
            )
            lines.append({
                'wizard_id': self.id,
                'sequence': idx,
                'due_date': start_date + relativedelta(months=idx),
                'interest_amount': float_round(
                    row['interest'], precision_rounding=currency.rounding
                ),
                'principal_amount': float_round(
                    row['principal'], precision_rounding=currency.rounding
                ),
                'payment_amount': float_round(
                    row['payment'], precision_rounding=currency.rounding
                ),
                'balance': balance,
            })
        self.env['hr.employee.loan.schedule.wizard.line'].create(lines)


class HrEmployeeLoanScheduleWizardLine(models.TransientModel):
    _name = 'hr.employee.loan.schedule.wizard.line'
    _description = 'Employee Loan Amortization Schedule Line'
    _order = 'sequence asc'

    wizard_id = fields.Many2one(
        comodel_name='hr.employee.loan.schedule.wizard',
        required=True,
        ondelete='cascade',
    )
    currency_id = fields.Many2one(
        related='wizard_id.currency_id',
        readonly=True,
    )
    sequence = fields.Integer(string='#')
    due_date = fields.Date(string='Due Date')
    interest_amount = fields.Monetary(string='Interest', currency_field='currency_id')
    principal_amount = fields.Monetary(string='Principal', currency_field='currency_id')
    payment_amount = fields.Monetary(string='Payment', currency_field='currency_id')
    balance = fields.Monetary(string='Remaining Balance', currency_field='currency_id')
