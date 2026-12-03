# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare, float_is_zero, float_round


class HrEmployeeLoanLedger(models.Model):
    _name = 'hr.employee.loan.ledger'
    _description = 'Employee Deduction Ledger'
    _order = 'date asc, id asc'
    _check_company_auto = True

    loan_id = fields.Many2one(
        comodel_name='hr.employee.loan',
        string='Deduction',
        required=True,
        index=True,
        ondelete='cascade',
        check_company=True,
    )
    employee_id = fields.Many2one(
        related='loan_id.employee_id',
        string='Employee',
        store=True,
        readonly=True,
        index=True,
    )
    company_id = fields.Many2one(
        related='loan_id.company_id',
        string='Company',
        store=True,
        readonly=True,
        index=True,
    )
    currency_id = fields.Many2one(
        related='loan_id.currency_id',
        string='Currency',
        store=True,
        readonly=True,
    )
    date = fields.Date(
        string='Date',
        required=True,
        default=fields.Date.context_today,
        index=True,
    )
    transaction_type = fields.Selection(
        selection=[
            ('disbursement', 'Disbursement'),
            ('interest', 'Interest Accrual'),
            ('repayment', 'Repayment'),
            ('adjustment', 'Adjustment'),
        ],
        string='Type',
        required=True,
        index=True,
    )
    reference = fields.Char(string='Description')
    debit = fields.Monetary(
        string='Debit (+)',
        currency_field='currency_id',
        default=0.0,
        help='Increases balance: principal disbursed + interest accrued.',
    )
    credit = fields.Monetary(
        string='Credit (-)',
        currency_field='currency_id',
        default=0.0,
        help='Decreases balance: payments / payroll deductions.',
    )
    running_balance = fields.Monetary(
        string='Running Balance',
        compute='_compute_running_balance',
        store=True,
        currency_field='currency_id',
        help='Remaining balance after this sequential transaction.',
    )

    @api.depends(
        'loan_id',
        'loan_id.ledger_line_ids',
        'loan_id.ledger_line_ids.date',
        'loan_id.ledger_line_ids.debit',
        'loan_id.ledger_line_ids.credit',
        'date',
        'debit',
        'credit',
    )
    def _compute_running_balance(self):
        """Chronological: previous_balance + debit - credit (per loan)."""
        loans = self.mapped('loan_id')
        balance_map = {}
        for loan in loans:
            currency = loan.currency_id or loan.company_id.currency_id
            rounding = currency.rounding if currency else 0.01
            balance = 0.0
            lines = loan.ledger_line_ids.sorted(
                key=lambda l: (l.date or fields.Date.today(), l.id or 0)
            )
            for line in lines:
                balance = float_round(
                    balance + (line.debit or 0.0) - (line.credit or 0.0),
                    precision_rounding=rounding,
                )
                balance_map[line.id] = balance

        for line in self:
            if not line.loan_id:
                rounding = line.currency_id.rounding if line.currency_id else 0.01
                line.running_balance = float_round(
                    (line.debit or 0.0) - (line.credit or 0.0),
                    precision_rounding=rounding,
                )
            else:
                line.running_balance = balance_map.get(line.id, 0.0)

    @api.constrains('debit', 'credit', 'transaction_type')
    def _check_debit_credit(self):
        for line in self:
            currency = line.currency_id or line.company_id.currency_id
            rounding = currency.rounding if currency else 0.01
            debit = line.debit or 0.0
            credit = line.credit or 0.0

            if float_compare(debit, 0.0, precision_rounding=rounding) < 0:
                raise ValidationError(_('Debit cannot be negative.'))
            if float_compare(credit, 0.0, precision_rounding=rounding) < 0:
                raise ValidationError(_('Credit cannot be negative.'))
            if float_is_zero(debit, precision_rounding=rounding) and float_is_zero(
                credit, precision_rounding=rounding
            ):
                raise ValidationError(
                    _('Either Debit or Credit must be greater than zero.')
                )
            if (
                float_compare(debit, 0.0, precision_rounding=rounding) > 0
                and float_compare(credit, 0.0, precision_rounding=rounding) > 0
            ):
                raise ValidationError(
                    _('A ledger line cannot have both Debit and Credit amounts.')
                )
            if line.transaction_type in ('disbursement', 'interest') and float_compare(
                credit, 0.0, precision_rounding=rounding
            ) > 0:
                raise ValidationError(
                    _('Disbursement and Interest Accrual lines must use Debit only.')
                )
            if line.transaction_type == 'repayment' and float_compare(
                debit, 0.0, precision_rounding=rounding
            ) > 0:
                raise ValidationError(_('Repayment lines must use Credit only.'))

    @api.constrains('credit', 'debit', 'loan_id', 'date')
    def _check_overpayment(self):
        """Prevent any credit that would drive the chronological balance below zero."""
        for line in self:
            currency = line.currency_id or line.company_id.currency_id
            rounding = currency.rounding if currency else 0.01
            if not line.loan_id or float_is_zero(
                line.credit or 0.0, precision_rounding=rounding
            ):
                continue

            line_key = (line.date or fields.Date.today(), line.id or 0)
            prior_balance = 0.0
            for pl in line.loan_id.ledger_line_ids.sorted(
                key=lambda l: (l.date or fields.Date.today(), l.id or 0)
            ):
                pl_key = (pl.date or fields.Date.today(), pl.id or 0)
                if pl.id == line.id or pl_key >= line_key:
                    continue
                prior_balance = float_round(
                    prior_balance + (pl.debit or 0.0) - (pl.credit or 0.0),
                    precision_rounding=rounding,
                )

            available = float_round(
                prior_balance + (line.debit or 0.0),
                precision_rounding=rounding,
            )
            if float_compare(line.credit, available, precision_rounding=rounding) > 0:
                raise ValidationError(
                    _(
                        'Overpayment not allowed. Credit %(credit)s would exceed '
                        'current balance %(balance)s on loan %(loan)s.',
                        credit=line.credit,
                        balance=available,
                        loan=line.loan_id.display_name,
                    )
                )

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        # Ensure full chronological recompute across siblings
        lines.mapped('loan_id').ledger_line_ids._compute_running_balance()
        lines.mapped('loan_id')._sync_paid_state()
        return lines

    def write(self, vals):
        locked_loans = self.mapped('loan_id').filtered(
            lambda l: l.state in ('paid', 'cancelled')
        )
        if locked_loans and not self.env.context.get('allow_loan_ledger_edit'):
            editable_keys = set(vals.keys()) - {
                'running_balance',
                'employee_id',
                'company_id',
                'currency_id',
            }
            if editable_keys:
                raise UserError(
                    _('Cannot modify ledger lines of Paid or Cancelled loans.')
                )
        res = super().write(vals)
        if any(k in vals for k in ('debit', 'credit', 'date', 'loan_id')):
            loans = self.mapped('loan_id')
            loans.ledger_line_ids._compute_running_balance()
            loans._sync_paid_state()
        return res

    def unlink(self):
        loans = self.mapped('loan_id')
        if loans.filtered(lambda l: l.state in ('paid', 'cancelled')):
            if not self.env.context.get('allow_loan_ledger_edit'):
                raise UserError(
                    _('Cannot delete ledger lines of Paid or Cancelled loans.')
                )
        res = super().unlink()
        remaining = loans.exists()
        if remaining:
            remaining.ledger_line_ids._compute_running_balance()
            remaining._sync_paid_state()
        return res
