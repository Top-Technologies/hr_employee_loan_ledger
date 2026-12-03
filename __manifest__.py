{
    'name': 'Employee Deduction Management & Ledger',
    'version': '19.0.1.2.0',
    'category': 'Human Resources',
    'summary': 'Employee deductions (loan, advances, penalties, etc.) with ledger and optional salary deduction',
    'description': """
Employee Deduction Management & Ledger
======================================
Adds a deduction lifecycle on the employee form:

* Deduction types: Salary Advance, Loan, Cost Sharing, Penalty, Donation, and more
* Chronological transaction ledger (opening, interest, repayment, adjustment)
* Running balance with overpayment protection and auto-paid state
* Optional Deduct from Salary via payroll Salary Adjustments
* Register Payment wizard for ad-hoc repayments
* Multi-company rules; HR Manager create/approve, HR User read
    """,
    'author': 'Top Technologies',
    'license': 'LGPL-3',
    'depends': ['hr', 'mail', 'hr_payroll'],
    'data': [
        'security/hr_employee_loan_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'views/hr_employee_loan_views.xml',
        'views/hr_employee_loan_ledger_views.xml',
        'views/hr_employee_views.xml',
        'views/hr_employee_loan_payment_wizard_views.xml',
        'views/hr_employee_loan_schedule_wizard_views.xml',
        'views/hr_employee_loan_menus.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
