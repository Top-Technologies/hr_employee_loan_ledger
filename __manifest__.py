{
    'name': 'Employee Loan Management & Ledger',
    'version': '19.0.1.1.0',
    'category': 'Human Resources',
    'summary': 'Employee loan agreements with interest amortization and chronological ledger',
    'description': """
Employee Loan Management & Ledger
=================================
Adds a complete loan lifecycle on the employee form:

* Loan agreements with Flat Rate or Reducing Balance interest
* Chronological transaction ledger (disbursement, interest, repayment, adjustment)
* Running balance with overpayment protection and auto-paid state
* Optional Deduct from Salary via payroll Salary Adjustments
* Register Payment wizard for ad-hoc / payroll repayments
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
