# -*- coding: utf-8 -*-


def migrate(cr, version):
    """Preserve old selection values before the column is replaced by Many2one."""
    cr.execute(
        """
        SELECT 1
          FROM information_schema.columns
         WHERE table_name = 'hr_employee_loan'
           AND column_name = 'deduction_type'
        """
    )
    if cr.fetchone():
        cr.execute(
            """
            SELECT 1
              FROM information_schema.columns
             WHERE table_name = 'hr_employee_loan'
               AND column_name = 'deduction_type_legacy'
            """
        )
        if not cr.fetchone():
            cr.execute(
                """
                ALTER TABLE hr_employee_loan
                RENAME COLUMN deduction_type TO deduction_type_legacy
                """
            )
