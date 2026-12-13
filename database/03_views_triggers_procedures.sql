-- 1) Table for system activity logs
CREATE TABLE activity_logs (
    log_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    action VARCHAR2(300) NOT NULL,
    log_time DATE DEFAULT SYSDATE
);

-- 2) View: appointment summary (joins 4 tables)
CREATE OR REPLACE VIEW v_appointment_summary AS
SELECT a.appointment_id,
       p.full_name AS patient_name,
       d.full_name AS doctor_name,
       s.spec_name,
       a.appointment_date,
       a.status
FROM appointments a
JOIN patients p ON p.patient_id = a.patient_id
JOIN doctors d ON d.doctor_id = a.doctor_id
JOIN specializations s ON s.spec_id = d.spec_id;

-- 3) Trigger: log every new appointment and every status change
CREATE OR REPLACE TRIGGER trg_appointment_log
AFTER INSERT OR UPDATE OF status ON appointments
FOR EACH ROW
BEGIN
    IF INSERTING THEN
        INSERT INTO activity_logs (action)
        VALUES ('Appointment ' || :NEW.appointment_id || ' booked with status ' || :NEW.status);
    ELSE
        INSERT INTO activity_logs (action)
        VALUES ('Appointment ' || :NEW.appointment_id || ' status changed from ' || :OLD.status || ' to ' || :NEW.status);
    END IF;
END;
/

-- 4) Function: number of active appointments of a doctor
CREATE OR REPLACE FUNCTION fn_doctor_appointment_count (p_doctor_id IN NUMBER)
RETURN NUMBER
IS
    v_count NUMBER;
BEGIN
    SELECT COUNT(*) INTO v_count
    FROM appointments
    WHERE doctor_id = p_doctor_id
      AND status IN ('PENDING', 'APPROVED');
    RETURN v_count;
END;
/

-- 5) Procedure: book an appointment with checks
CREATE OR REPLACE PROCEDURE sp_book_appointment (
    p_patient_id IN NUMBER,
    p_doctor_id IN NUMBER,
    p_date IN DATE,
    p_message OUT VARCHAR2
)
IS
    v_duplicate NUMBER;
BEGIN
    IF TRUNC(p_date) < TRUNC(SYSDATE) THEN
        p_message := 'Cannot book a date in the past';
        RETURN;
    END IF;
    SELECT COUNT(*) INTO v_duplicate
    FROM appointments
    WHERE patient_id = p_patient_id
      AND doctor_id = p_doctor_id
      AND appointment_date = TRUNC(p_date)
      AND status IN ('PENDING', 'APPROVED');
    IF v_duplicate > 0 THEN
        p_message := 'Appointment already exists for this date';
        RETURN;
    END IF;
    INSERT INTO appointments (patient_id, doctor_id, appointment_date)
    VALUES (p_patient_id, p_doctor_id, TRUNC(p_date));
    COMMIT;
    p_message := 'Appointment booked successfully';
END;
/

SHOW ERRORS