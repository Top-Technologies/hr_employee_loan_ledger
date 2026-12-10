{
    'name': 'Employee Deduction Management & Ledger',
    'version': '19.0.1.3.0',
    'category': 'Human Resources',
    'summary': 'Configurable employee deductions with ledger, tel breakdown, and optional salary deduction',
    'description': """
Employee Deduction Management & Ledger
======================================
Adds a deduction lifecycle on the employee form:

* Configurable deduction types (Salary Advance, Loan, Court Case, 20% Tel., etc.)
* Court Case / infinite types without installments
* 20% Tel. Deduction breakdown with automatic total
* Interest type and rate available for all types
* Chronological ledger and optional payroll salary deduction
    """,
    'author': 'Top Technologies',
    'license': 'LGPL-3',
    'depends': ['hr', 'mail', 'hr_payroll'],
    'data': [
        'security/hr_employee_loan_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'data/hr_employee_deduction_type_data.xml',
        'views/hr_employee_deduction_type_views.xml',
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
