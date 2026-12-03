# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools import float_is_zero


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    loan_ids = fields.One2many(
        comodel_name='hr.employee.loan',
        inverse_name='employee_id',
        string='Deductions',
    )
    loan_ledger_ids = fields.One2many(
        comodel_name='hr.employee.loan.ledger',
        inverse_name='employee_id',
        string='Deduction Ledger',
    )
    loan_count = fields.Integer(
        string='Deduction Count',
        compute='_compute_loan_kpis',
    )
    loan_balance_total = fields.Monetary(
        string='Active Deduction Balance',
        compute='_compute_loan_kpis',
        currency_field='currency_id',
    )
    loan_principal_total = fields.Monetary(
        string='Total Amount',
        compute='_compute_loan_kpis',
        currency_field='currency_id',
    )
    loan_interest_total = fields.Monetary(
        string='Total Interest Accrued',
        compute='_compute_loan_kpis',
        currency_field='currency_id',
    )

    @api.depends(
        'loan_ids',
        'loan_ids.state',
        'loan_ids.principal_amount',
        'loan_ids.balance_due',
        'loan_ids.currency_id',
        'loan_ledger_ids',
        'loan_ledger_ids.transaction_type',
        'loan_ledger_ids.debit',
        'currency_id',
    )
    def _compute_loan_kpis(self):
        Ledger = self.env['hr.employee.loan.ledger']
        for employee in self:
            currency = employee.currency_id or employee.company_id.currency_id
            loans = employee.loan_ids
            active_loans = loans.filtered(lambda l: l.state in ('active', 'approved'))
            employee.loan_count = len(loans)
            employee.loan_principal_total = sum(loans.mapped('principal_amount'))
            employee.loan_balance_total = sum(active_loans.mapped('balance_due'))

            interest_lines = Ledger.search([
                ('employee_id', '=', employee.id),
                ('transaction_type', '=', 'interest'),
            ])
            employee.loan_interest_total = sum(interest_lines.mapped('debit'))

            # Normalize zero with currency precision for display consistency
            if currency and float_is_zero(
                employee.loan_balance_total, precision_rounding=currency.rounding
            ):
                employee.loan_balance_total = 0.0

    def action_open_employee_loans(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Employee Deductions'),
            'res_model': 'hr.employee.loan',
            'view_mode': 'list,form',
            'domain': [('employee_id', '=', self.id)],
            'context': {
                'default_employee_id': self.id,
                'default_company_id': self.company_id.id,
                'default_currency_id': (
                    self.currency_id.id
                    or self.company_id.currency_id.id
                ),
            },
        }

    def action_register_loan_payment(self):
        self.ensure_one()
        active_loans = self.loan_ids.filtered(lambda l: l.state == 'active')
        if not active_loans:
            raise UserError(_('This employee has no active deductions to repay.'))
        loan = active_loans[:1]
        return {
            'type': 'ir.actions.act_window',
            'name': _('Register Deduction Payment'),
            'res_model': 'hr.employee.loan.payment.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_employee_id': self.id,
                'default_loan_id': loan.id,
                'default_currency_id': loan.currency_id.id,
                'default_amount': min(
                    loan.installment_amount or loan.balance_due,
                    loan.balance_due,
                ),
            },
        }
