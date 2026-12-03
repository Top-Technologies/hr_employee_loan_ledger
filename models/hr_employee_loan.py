# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare, float_is_zero, float_round


class HrEmployeeLoan(models.Model):
    _name = 'hr.employee.loan'
    _description = 'Employee Deduction'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'loan_date desc, id desc'
    _check_company_auto = True

    DEDUCTION_TYPES = [
        ('salary_advance', 'Salary Advance'),
        ('program_advance', 'Program Advance'),
        ('misc_advance', 'Miscellaneous Advance'),
        ('loan', 'Loan'),
        ('other_deduction', 'Other Deduction'),
        ('cost_sharing', 'Cost Sharing'),
        ('penalty', 'Penalty'),
        ('credit_repays', 'Credit Repays'),
        ('court_case', 'Court Case'),
        ('advance_payment', 'Advance Payment'),
        ('tel_deduction', '20% Tel. Deduction'),
        ('debit_balance', 'Debit Balance'),
        ('pf_returnable', 'PF Returnable'),
        ('donation', 'Donation'),
    ]

    name = fields.Char(
        string='Reference',
        required=True,
        copy=False,
        readonly=True,
        default='New',
        tracking=True,
    )
    employee_id = fields.Many2one(
        comodel_name='hr.employee',
        string='Employee',
        required=True,
        index=True,
        tracking=True,
        check_company=True,
        ondelete='restrict',
    )
    department_id = fields.Many2one(
        related='employee_id.department_id',
        string='Department',
        store=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        comodel_name='res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
        tracking=True,
    )
    currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='Currency',
        required=True,
        default=lambda self: self.env.company.currency_id,
    )
    deduction_type = fields.Selection(
        selection=DEDUCTION_TYPES,
        string='Deduction Type',
        required=True,
        default='loan',
        tracking=True,
        index=True,
    )
    is_loan_type = fields.Boolean(
        string='Is Loan Type',
        compute='_compute_is_loan_type',
        store=True,
    )
    loan_date = fields.Date(
        string='Date Taken',
        required=True,
        default=fields.Date.context_today,
        tracking=True,
    )
    principal_amount = fields.Monetary(
        string='Amount',
        required=True,
        currency_field='currency_id',
        tracking=True,
    )
    interest_rate = fields.Float(
        string='Interest Rate (%)',
        digits=(16, 4),
        help='Annual interest rate as a percentage.',
        tracking=True,
    )
    interest_type = fields.Selection(
        selection=[
            ('flat', 'Flat Rate'),
            ('reducing', 'Reducing Balance'),
        ],
        string='Interest Type',
        required=True,
        default='flat',
        tracking=True,
    )
    installments = fields.Integer(
        string='Installments',
        required=True,
        default=12,
        tracking=True,
        help='Number of monthly installments / deduction periods.',
    )
    installment_amount = fields.Monetary(
        string='Installment Amount',
        compute='_compute_totals',
        store=True,
        currency_field='currency_id',
        help='Computed EMI / fixed installment based on interest type.',
    )
    total_interest = fields.Monetary(
        string='Total Interest',
        compute='_compute_totals',
        store=True,
        currency_field='currency_id',
    )
    total_payable = fields.Monetary(
        string='Total Payable',
        compute='_compute_totals',
        store=True,
        currency_field='currency_id',
    )
    balance_due = fields.Monetary(
        string='Balance Due',
        compute='_compute_balance_due',
        store=True,
        currency_field='currency_id',
        help='Remaining balance from the latest ledger line.',
    )
    total_debit = fields.Monetary(
        string='Total Debit',
        compute='_compute_balance_due',
        store=True,
        currency_field='currency_id',
    )
    total_credit = fields.Monetary(
        string='Total Credit',
        compute='_compute_balance_due',
        store=True,
        currency_field='currency_id',
    )
    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('approved', 'Approved'),
            ('active', 'Active'),
            ('paid', 'Paid'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status',
        default='draft',
        required=True,
        tracking=True,
        copy=False,
        index=True,
    )
    ledger_line_ids = fields.One2many(
        comodel_name='hr.employee.loan.ledger',
        inverse_name='loan_id',
        string='Ledger Lines',
        copy=False,
    )
    deduct_from_salary = fields.Boolean(
        string='Deduct from Salary',
        default=True,
        tracking=True,
        help='If enabled, create a payroll salary adjustment so each payslip '
             'deducts the installment and posts it to the deduction ledger when the payslip is paid.',
    )
    salary_attachment_id = fields.Many2one(
        comodel_name='hr.salary.attachment',
        string='Salary Adjustment',
        copy=False,
        readonly=True,
        ondelete='set null',
    )
    notes = fields.Text(string='Notes')

    @api.depends('deduction_type')
    def _compute_is_loan_type(self):
        for loan in self:
            loan.is_loan_type = loan.deduction_type == 'loan'

    def _get_deduction_type_label(self):
        self.ensure_one()
        return dict(self.DEDUCTION_TYPES).get(self.deduction_type, _('Deduction'))

    @api.onchange('deduction_type')
    def _onchange_deduction_type(self):
        if not self.interest_type:
            self.interest_type = 'flat'

    @api.depends(
        'principal_amount',
        'interest_rate',
        'interest_type',
        'installments',
        'currency_id',
    )
    def _compute_totals(self):
        for loan in self:
            currency = loan.currency_id or loan.company_id.currency_id
            principal = loan.principal_amount or 0.0
            rate = loan.interest_rate or 0.0
            n = loan.installments or 0

            if float_is_zero(principal, precision_rounding=currency.rounding) or n <= 0:
                loan.total_interest = 0.0
                loan.total_payable = 0.0
                loan.installment_amount = 0.0
                continue

            if loan.interest_type == 'flat':
                # Flat: Interest = P × annual_rate × years
                years = n / 12.0
                total_interest = principal * (rate / 100.0) * years
                total_payable = principal + total_interest
                installment = total_payable / n
            else:
                # Reducing balance EMI
                monthly_rate = (rate / 100.0) / 12.0
                if float_is_zero(monthly_rate, precision_digits=8):
                    installment = principal / n
                    total_interest = 0.0
                    total_payable = principal
                else:
                    factor = (1.0 + monthly_rate) ** n
                    installment = principal * monthly_rate * factor / (factor - 1.0)
                    total_payable = installment * n
                    total_interest = total_payable - principal

            loan.installment_amount = float_round(
                installment, precision_rounding=currency.rounding
            )
            loan.total_interest = float_round(
                total_interest, precision_rounding=currency.rounding
            )
            loan.total_payable = float_round(
                total_payable, precision_rounding=currency.rounding
            )

    @api.depends(
        'ledger_line_ids',
        'ledger_line_ids.running_balance',
        'ledger_line_ids.debit',
        'ledger_line_ids.credit',
        'ledger_line_ids.date',
    )
    def _compute_balance_due(self):
        for loan in self:
            lines = loan.ledger_line_ids.sorted(
                key=lambda l: (l.date or fields.Date.today(), l.id or 0)
            )
            loan.total_debit = sum(lines.mapped('debit'))
            loan.total_credit = sum(lines.mapped('credit'))
            loan.balance_due = lines[-1].running_balance if lines else 0.0

    @api.constrains('principal_amount', 'installments', 'interest_rate')
    def _check_loan_amounts(self):
        for loan in self:
            currency = loan.currency_id or loan.company_id.currency_id
            if float_compare(
                loan.principal_amount, 0.0, precision_rounding=currency.rounding
            ) <= 0:
                raise ValidationError(_('Amount must be greater than zero.'))
            if loan.installments <= 0:
                raise ValidationError(_('Number of installments must be greater than zero.'))
            if loan.interest_rate < 0:
                raise ValidationError(_('Interest rate cannot be negative.'))

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        if self.employee_id:
            self.company_id = self.employee_id.company_id
            self.currency_id = (
                self.employee_id.company_id.currency_id
                or self.env.company.currency_id
            )

    @api.onchange('company_id')
    def _onchange_company_id(self):
        if self.company_id and not self.currency_id:
            self.currency_id = self.company_id.currency_id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = (
                    self.env['ir.sequence'].next_by_code('hr.employee.loan') or 'New'
                )
            if not vals.get('company_id') and vals.get('employee_id'):
                employee = self.env['hr.employee'].browse(vals['employee_id'])
                vals['company_id'] = employee.company_id.id
            if not vals.get('currency_id'):
                company = self.env['res.company'].browse(
                    vals.get('company_id') or self.env.company.id
                )
                vals['currency_id'] = company.currency_id.id
        return super().create(vals_list)

    def write(self, vals):
        protected = {
            'principal_amount',
            'interest_rate',
            'interest_type',
            'installments',
            'loan_date',
            'employee_id',
            'currency_id',
            'deduction_type',
        }
        if protected.intersection(vals):
            locked = self.filtered(lambda l: l.state in ('active', 'paid'))
            if locked:
                raise UserError(
                    _(
                        'You cannot modify deduction terms on Active or Paid records. '
                        'Cancel and recreate, or post an Adjustment entry.'
                    )
                )
        res = super().write(vals)
        if 'deduct_from_salary' in vals:
            for loan in self:
                if loan.deduct_from_salary and loan.state == 'active':
                    loan._ensure_salary_attachment()
                    loan._sync_salary_attachment_amounts()
                elif not loan.deduct_from_salary:
                    loan._close_salary_attachment()
        return res

    def unlink(self):
        if self.filtered(lambda l: l.state not in ('draft', 'cancelled')):
            raise UserError(
                _('Only Draft or Cancelled deductions can be deleted.')
            )
        return super().unlink()

    def action_approve(self):
        for loan in self:
            if loan.state != 'draft':
                raise UserError(_('Only draft deductions can be approved.'))
            loan.state = 'approved'
        return True

    def action_activate(self):
        for loan in self:
            if loan.state not in ('draft', 'approved'):
                raise UserError(_('Only Draft or Approved deductions can be activated.'))
            if loan.ledger_line_ids.filtered(
                lambda l: l.transaction_type == 'disbursement'
            ):
                raise UserError(
                    _('Deduction %s already has an opening ledger entry.', loan.name)
                )
            loan._create_disbursement_entry()
            loan.state = 'active'
            if loan.deduct_from_salary:
                loan._ensure_salary_attachment()
        return True

    def action_cancel(self):
        for loan in self:
            if loan.state == 'paid':
                raise UserError(_('Paid deductions cannot be cancelled.'))
            if loan.ledger_line_ids and loan.state == 'active':
                raise UserError(
                    _(
                        'Active deductions with ledger entries cannot be cancelled. '
                        'Post adjusting repayments or reverse entries first.'
                    )
                )
            loan._close_salary_attachment()
            loan.state = 'cancelled'
        return True

    def action_reset_draft(self):
        for loan in self:
            if loan.state != 'cancelled':
                raise UserError(_('Only cancelled deductions can be reset to draft.'))
            if loan.ledger_line_ids:
                raise UserError(
                    _('Cannot reset to draft while ledger entries exist.')
                )
            loan.state = 'draft'
        return True

    def action_accrue_interest(self):
        """Post one monthly interest accrual based on current outstanding balance."""
        Ledger = self.env['hr.employee.loan.ledger']
        for loan in self:
            if loan.state != 'active':
                raise UserError(_('Interest can only be accrued on Active deductions.'))
            currency = loan.currency_id
            balance = loan.balance_due
            if float_is_zero(balance, precision_rounding=currency.rounding):
                raise UserError(_('Deduction %s has no outstanding balance.', loan.name))

            if loan.interest_type == 'flat':
                # Spread total scheduled interest evenly across installments
                interest = (loan.total_interest or 0.0) / (loan.installments or 1)
            else:
                monthly_rate = (loan.interest_rate or 0.0) / 100.0 / 12.0
                interest = balance * monthly_rate

            interest = float_round(interest, precision_rounding=currency.rounding)
            if float_is_zero(interest, precision_rounding=currency.rounding):
                raise UserError(_('Computed interest is zero; nothing to accrue.'))

            Ledger.create({
                'loan_id': loan.id,
                'date': fields.Date.context_today(loan),
                'transaction_type': 'interest',
                'reference': _('Monthly interest accrual'),
                'debit': interest,
                'credit': 0.0,
            })
            loan._sync_salary_attachment_amounts()
        return True

    def action_view_schedule(self):
        """Open a read-only amortization schedule preview (does not post ledger entries)."""
        self.ensure_one()
        wizard = self.env['hr.employee.loan.schedule.wizard'].create({
            'loan_id': self.id,
        })
        return {
            'type': 'ir.actions.act_window',
            'name': _('Amortization Schedule — %s', self.name),
            'res_model': 'hr.employee.loan.schedule.wizard',
            'res_id': wizard.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def action_register_payment(self):
        self.ensure_one()
        if self.state not in ('active', 'approved'):
            raise UserError(_('Payments can only be registered on Active deductions.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Register Deduction Payment'),
            'res_model': 'hr.employee.loan.payment.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_loan_id': self.id,
                'default_employee_id': self.employee_id.id,
                'default_currency_id': self.currency_id.id,
                'default_amount': min(
                    self.installment_amount or self.balance_due,
                    self.balance_due,
                ) if self.balance_due else 0.0,
            },
        }

    def _create_disbursement_entry(self):
        self.ensure_one()
        self.env['hr.employee.loan.ledger'].create({
            'loan_id': self.id,
            'date': self.loan_date or fields.Date.context_today(self),
            'transaction_type': 'disbursement',
            'reference': _(
                '%(type)s opening — %(ref)s',
                type=self._get_deduction_type_label(),
                ref=self.name,
            ),
            'debit': self.principal_amount,
            'credit': 0.0,
        })

    def _build_amortization_schedule(self):
        """Return list of dicts: interest, principal, payment, balance for each installment."""
        self.ensure_one()
        currency = self.currency_id
        principal = self.principal_amount
        n = self.installments
        schedule = []

        if self.interest_type == 'flat':
            total_interest = self.total_interest
            interest_per = total_interest / n if n else 0.0
            principal_per = principal / n if n else 0.0
            payment = self.installment_amount
            balance = principal
            for i in range(1, n + 1):
                # Last installment absorbs rounding remainder
                if i == n:
                    p = balance
                    interest = float_round(
                        total_interest - interest_per * (n - 1),
                        precision_rounding=currency.rounding,
                    )
                    payment_amt = float_round(
                        p + interest, precision_rounding=currency.rounding
                    )
                else:
                    p = float_round(principal_per, precision_rounding=currency.rounding)
                    interest = float_round(
                        interest_per, precision_rounding=currency.rounding
                    )
                    payment_amt = float_round(
                        payment, precision_rounding=currency.rounding
                    )
                balance = float_round(
                    balance - p, precision_rounding=currency.rounding
                )
                if float_compare(balance, 0.0, precision_rounding=currency.rounding) < 0:
                    balance = 0.0
                schedule.append({
                    'interest': interest,
                    'principal': p,
                    'payment': payment_amt,
                    'balance': balance,
                })
        else:
            monthly_rate = (self.interest_rate or 0.0) / 100.0 / 12.0
            payment = self.installment_amount
            balance = principal
            for i in range(1, n + 1):
                if float_is_zero(monthly_rate, precision_digits=8):
                    interest = 0.0
                else:
                    interest = float_round(
                        balance * monthly_rate, precision_rounding=currency.rounding
                    )
                if i == n:
                    p = balance
                    payment_amt = float_round(
                        p + interest, precision_rounding=currency.rounding
                    )
                else:
                    payment_amt = float_round(
                        payment, precision_rounding=currency.rounding
                    )
                    p = float_round(
                        payment_amt - interest, precision_rounding=currency.rounding
                    )
                    if float_compare(p, balance, precision_rounding=currency.rounding) > 0:
                        p = balance
                        payment_amt = float_round(
                            p + interest, precision_rounding=currency.rounding
                        )
                balance = float_round(
                    balance - p, precision_rounding=currency.rounding
                )
                if float_compare(balance, 0.0, precision_rounding=currency.rounding) < 0:
                    balance = 0.0
                schedule.append({
                    'interest': interest,
                    'principal': p,
                    'payment': payment_amt,
                    'balance': balance,
                })
        return schedule

    def _ensure_salary_attachment(self):
        """Create / reopen a payroll salary adjustment for optional salary deduction."""
        Attachment = self.env['hr.salary.attachment'].sudo()
        input_type = self.env.ref(
            'hr_payroll.input_attachment_salary', raise_if_not_found=False
        )
        if not input_type:
            raise UserError(
                _('Payroll salary attachment type "Attachment of Salary" was not found.')
            )

        for loan in self:
            if not loan.deduct_from_salary or loan.state not in ('active', 'approved'):
                continue

            currency = loan.currency_id or loan.company_id.currency_id
            monthly = loan.installment_amount or loan.balance_due
            if float_is_zero(monthly, precision_rounding=currency.rounding):
                monthly = loan.balance_due
            total = max(loan.total_payable or 0.0, loan.balance_due or 0.0, monthly)

            attachment = loan.salary_attachment_id.sudo()
            if attachment:
                vals = {
                    'monthly_amount': monthly,
                    'total_amount': max(total, attachment.paid_amount + loan.balance_due),
                    'description': _(
                        '%(type)s — %(ref)s',
                        type=loan._get_deduction_type_label(),
                        ref=loan.name,
                    ),
                }
                if attachment.state != 'open' and loan.state == 'active':
                    vals.update({'state': 'open', 'date_end': False})
                attachment.write(vals)
                continue

            attachment = Attachment.create({
                'employee_ids': [(6, 0, [loan.employee_id.id])],
                'company_id': loan.company_id.id,
                'description': _(
                    '%(type)s — %(ref)s',
                    type=loan._get_deduction_type_label(),
                    ref=loan.name,
                ),
                'other_input_type_id': input_type.id,
                'duration_type': 'limited',
                'monthly_amount': monthly,
                'total_amount': total,
                'date_start': loan.loan_date or fields.Date.context_today(loan),
                'state': 'open',
                'loan_id': loan.id,
            })
            loan.with_context(allow_loan_ledger_edit=True).write({
                'salary_attachment_id': attachment.id,
            })

    def _close_salary_attachment(self):
        for loan in self:
            attachment = loan.salary_attachment_id.sudo()
            if attachment and attachment.state == 'open':
                attachment.action_close()

    def _sync_salary_attachment_amounts(self):
        """Keep salary adjustment total aligned with remaining loan balance + interest."""
        for loan in self:
            if not loan.deduct_from_salary:
                continue
            attachment = loan.salary_attachment_id.sudo()
            if not attachment:
                continue
            currency = loan.currency_id or loan.company_id.currency_id
            # If loan already paid, close adjustment
            if float_is_zero(loan.balance_due, precision_rounding=currency.rounding):
                loan._close_salary_attachment()
                continue

            monthly = loan.installment_amount or loan.balance_due
            if float_is_zero(monthly, precision_rounding=currency.rounding):
                monthly = max(loan.balance_due, currency.rounding)
            needed_total = float_round(
                attachment.paid_amount + loan.balance_due,
                precision_rounding=currency.rounding,
            )
            if float_compare(needed_total, monthly, precision_rounding=currency.rounding) < 0:
                needed_total = monthly

            vals = {}
            if attachment.state != 'open' and loan.state == 'active':
                vals.update({'state': 'open', 'date_end': False})
            if float_compare(
                monthly, attachment.monthly_amount, precision_rounding=currency.rounding
            ) != 0:
                vals['monthly_amount'] = monthly
            if float_compare(
                needed_total, attachment.total_amount, precision_rounding=currency.rounding
            ) > 0:
                vals['total_amount'] = needed_total
            if vals:
                attachment.write(vals)

    def _post_payroll_repayment(self, amount, payment_date=None, payslip=None):
        """Post a ledger repayment from a paid payslip salary adjustment."""
        self.ensure_one()
        currency = self.currency_id or self.company_id.currency_id
        amount = float_round(amount or 0.0, precision_rounding=currency.rounding)
        if float_is_zero(amount, precision_rounding=currency.rounding):
            return

        # Avoid duplicate posts for the same payslip
        payslip_token = False
        if payslip:
            payslip_token = '[PS:%s]' % payslip.id
            existing = self.ledger_line_ids.filtered(
                lambda l: l.transaction_type == 'repayment'
                and payslip_token in (l.reference or '')
            )
            if existing:
                return

        balance = self.balance_due
        if float_compare(amount, balance, precision_rounding=currency.rounding) > 0:
            amount = balance
        if float_is_zero(amount, precision_rounding=currency.rounding):
            self._close_salary_attachment()
            return

        if payslip:
            reference = _(
                'Payroll deduction — %(payslip)s %(token)s',
                payslip=payslip.name or payslip.display_name,
                token=payslip_token,
            )
        else:
            reference = _('Payroll deduction')

        self.env['hr.employee.loan.ledger'].sudo().create({
            'loan_id': self.id,
            'date': payment_date or fields.Date.context_today(self),
            'transaction_type': 'repayment',
            'reference': reference,
            'debit': 0.0,
            'credit': amount,
        })
        self._sync_salary_attachment_amounts()

    def action_open_salary_attachment(self):
        self.ensure_one()
        if not self.salary_attachment_id:
            raise UserError(_('No salary adjustment is linked to this deduction.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Salary Adjustment'),
            'res_model': 'hr.salary.attachment',
            'res_id': self.salary_attachment_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def _sync_paid_state(self):
        """Set state to paid when running balance reaches zero; reopen if balance returns."""
        for loan in self:
            currency = loan.currency_id or loan.company_id.currency_id
            if loan.state == 'active' and float_is_zero(
                loan.balance_due, precision_rounding=currency.rounding
            ):
                loan.state = 'paid'
                loan._close_salary_attachment()
            elif loan.state == 'paid' and float_compare(
                loan.balance_due, 0.0, precision_rounding=currency.rounding
            ) > 0:
                loan.state = 'active'
                if loan.deduct_from_salary:
                    loan._ensure_salary_attachment()
