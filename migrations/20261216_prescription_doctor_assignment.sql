-- Allow patients to assign readable, pending prescriptions to an active doctor.
-- Safe to re-run against Oracle databases.
DECLARE
    column_count PLS_INTEGER;
    constraint_count PLS_INTEGER;
BEGIN
    SELECT COUNT(*) INTO column_count
    FROM user_tab_columns
    WHERE table_name = 'PRESCRIPTIONS'
      AND column_name = 'ASSIGNED_DOCTOR_ID';

    IF column_count = 0 THEN
        EXECUTE IMMEDIATE 'ALTER TABLE prescriptions ADD (assigned_doctor_id NUMBER)';
    END IF;

    SELECT COUNT(*) INTO constraint_count
    FROM user_constraints
    WHERE table_name = 'PRESCRIPTIONS'
      AND constraint_name = 'FK_PRESC_ASSIGNED_DOCTOR';

    IF constraint_count = 0 THEN
        EXECUTE IMMEDIATE
            'ALTER TABLE prescriptions ADD CONSTRAINT fk_presc_assigned_doctor ' ||
            'FOREIGN KEY (assigned_doctor_id) REFERENCES doctors (doctor_id) ON DELETE SET NULL';
    END IF;
END;
/
