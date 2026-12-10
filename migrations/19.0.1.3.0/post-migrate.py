# -*- coding: utf-8 -*-


def migrate(cr, version):
    """Map legacy selection codes to configurable deduction types."""
    cr.execute(
        """
        SELECT 1
          FROM information_schema.columns
         WHERE table_name = 'hr_employee_loan'
           AND column_name = 'deduction_type_legacy'
        """
    )
    if not cr.fetchone():
        return

    cr.execute(
        """
        UPDATE hr_employee_loan AS loan
           SET deduction_type_id = dtype.id
          FROM hr_employee_deduction_type AS dtype
         WHERE loan.deduction_type_id IS NULL
           AND loan.deduction_type_legacy IS NOT NULL
           AND dtype.code = loan.deduction_type_legacy
        """
    )
    # Fallback remaining rows to Loan type
    cr.execute(
        """
        UPDATE hr_employee_loan AS loan
           SET deduction_type_id = dtype.id
          FROM hr_employee_deduction_type AS dtype
         WHERE loan.deduction_type_id IS NULL
           AND dtype.code = 'loan'
        """
    )
    cr.execute(
        """
        ALTER TABLE hr_employee_loan
        DROP COLUMN IF EXISTS deduction_type_legacy
        """
    )
