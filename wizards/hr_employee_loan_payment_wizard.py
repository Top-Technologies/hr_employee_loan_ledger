# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare, float_is_zero, float_round


class HrEmployeeLoanPaymentWizard(models.TransientModel):
    _name = 'hr.employee.loan.payment.wizard'
    _description = 'Register Employee Deduction Payment'

    employee_id = fields.Many2one(
        comodel_name='hr.employee',
        string='Employee',
        required=True,
    )
    loan_id = fields.Many2one(
        comodel_name='hr.employee.loan',
        string='Deduction',
        required=True,
        domain="[('employee_id', '=', employee_id), ('state', '=', 'active')]",
    )
    currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='Currency',
        required=True,
    )
    payment_date = fields.Date(
        string='Payment Date',
        required=True,
        default=fields.Date.context_today,
    )
    amount = fields.Monetary(
        string='Payment Amount',
        required=True,
        currency_field='currency_id',
    )
    balance_due = fields.Monetary(
        string='Balance Due',
        related='loan_id.balance_due',
        readonly=True,
        currency_field='currency_id',
    )
    reference = fields.Char(
        string='Reference',
        help='e.g. Payroll deduction, cash receipt, bank transfer ref.',
    )
    payment_source = fields.Selection(
        selection=[
            ('payroll', 'Payroll Deduction'),
            ('cash', 'Cash / Bank'),
            ('other', 'Other'),
        ],
        string='Payment Source',
        default='payroll',
        required=True,
    )

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        if self.employee_id:
            active = self.employee_id.loan_ids.filtered(lambda l: l.state == 'active')
            if len(active) == 1:
                self.loan_id = active
            elif self.loan_id and self.loan_id.employee_id != self.employee_id:
                self.loan_id = False

    @api.onchange('loan_id')
    def _onchange_loan_id(self):
        if self.loan_id:
            self.currency_id = self.loan_id.currency_id
            self.employee_id = self.loan_id.employee_id
            suggested = min(
                self.loan_id.installment_amount or self.loan_id.balance_due,
                self.loan_id.balance_due,
            )
            self.amount = suggested

    @api.constrains('amount', 'loan_id')
    def _check_amount(self):
        for wiz in self:
            currency = wiz.currency_id or wiz.loan_id.currency_id
            rounding = currency.rounding if currency else 0.01
            if float_compare(wiz.amount, 0.0, precision_rounding=rounding) <= 0:
                raise ValidationError(_('Payment amount must be greater than zero.'))
            if wiz.loan_id and float_compare(
                wiz.amount, wiz.loan_id.balance_due, precision_rounding=rounding
            ) > 0:
                raise ValidationError(
                    _(
                        'Payment amount %(amount)s exceeds balance due %(balance)s.',
                        amount=wiz.amount,
                        balance=wiz.loan_id.balance_due,
                    )
                )

    def action_confirm(self):
        self.ensure_one()
        loan = self.loan_id
        if loan.state != 'active':
            raise UserError(_('Payments can only be posted on Active deductions.'))

        currency = loan.currency_id
        amount = float_round(self.amount, precision_rounding=currency.rounding)
        if float_is_zero(amount, precision_rounding=currency.rounding):
            raise UserError(_('Payment amount must be greater than zero.'))
        if float_compare(amount, loan.balance_due, precision_rounding=currency.rounding) > 0:
            raise UserError(
                _(
                    'Overpayment not allowed. Balance due is %(balance)s.',
                    balance=loan.balance_due,
                )
            )

        source_label = dict(self._fields['payment_source'].selection).get(
            self.payment_source, ''
        )
        reference = self.reference or _(
            '%(source)s repayment — %(deduction)s',
            source=source_label,
            deduction=loan.name,
        )

        self.env['hr.employee.loan.ledger'].create({
            'loan_id': loan.id,
            'date': self.payment_date,
            'transaction_type': 'repayment',
            'reference': reference,
            'debit': 0.0,
            'credit': amount,
        })
        return {'type': 'ir.actions.act_window_close'}
