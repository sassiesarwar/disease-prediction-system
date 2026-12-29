-- Oracle 19c: patient feedback and doctor ratings
CREATE TABLE feedback (
    feedback_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    appointment_id NUMBER NOT NULL UNIQUE REFERENCES appointments(appointment_id),
    patient_id NUMBER NOT NULL REFERENCES patients(patient_id),
    doctor_id NUMBER NOT NULL REFERENCES doctors(doctor_id),
    rating NUMBER(1) NOT NULL CHECK (rating BETWEEN 1 AND 5),
    feedback_text VARCHAR2(300),
    created_at DATE DEFAULT SYSDATE
);
