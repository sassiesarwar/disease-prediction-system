-- SQLite version of the schema, used only for the free live demo deployment.
-- The main project database is Oracle 19c (see 01_create_tables.sql).

CREATE TABLE specializations (
    spec_id INTEGER PRIMARY KEY AUTOINCREMENT,
    spec_name VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE doctors (
    doctor_id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name VARCHAR(100) NOT NULL,
    spec_id INTEGER NOT NULL REFERENCES specializations(spec_id),
    phone VARCHAR(20),
    email VARCHAR(100) UNIQUE,
    available_days VARCHAR(60),
    fee REAL CHECK (fee >= 0)
);

CREATE TABLE patients (
    patient_id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    gender VARCHAR(10) CHECK (gender IN ('Male','Female','Other')),
    date_of_birth DATE,
    phone VARCHAR(20),
    status VARCHAR(10) DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','BLOCKED')),
    created_at DATE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE admins (
    admin_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL
);

CREATE TABLE diseases (
    disease_id INTEGER PRIMARY KEY AUTOINCREMENT,
    disease_name VARCHAR(100) NOT NULL UNIQUE,
    description VARCHAR(500),
    spec_id INTEGER REFERENCES specializations(spec_id)
);

CREATE TABLE symptoms (
    symptom_id INTEGER PRIMARY KEY AUTOINCREMENT,
    symptom_name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE disease_symptoms (
    disease_id INTEGER NOT NULL REFERENCES diseases(disease_id),
    symptom_id INTEGER NOT NULL REFERENCES symptoms(symptom_id),
    PRIMARY KEY (disease_id, symptom_id)
);

CREATE TABLE predictions (
    prediction_id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id),
    disease_id INTEGER NOT NULL REFERENCES diseases(disease_id),
    confidence REAL CHECK (confidence BETWEEN 0 AND 100),
    predicted_at DATE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE appointments (
    appointment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id),
    doctor_id INTEGER NOT NULL REFERENCES doctors(doctor_id),
    appointment_date DATE NOT NULL,
    status VARCHAR(10) DEFAULT 'PENDING' CHECK (status IN ('PENDING','APPROVED','REJECTED','CANCELLED')),
    created_at DATE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE feedback (
    feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id INTEGER NOT NULL UNIQUE REFERENCES appointments(appointment_id),
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id),
    doctor_id INTEGER NOT NULL REFERENCES doctors(doctor_id),
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    feedback_text VARCHAR(300),
    created_at DATE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE activity_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    action VARCHAR(300) NOT NULL,
    log_time DATE DEFAULT CURRENT_TIMESTAMP
);

CREATE VIEW v_appointment_summary AS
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

CREATE TRIGGER trg_appointment_log_insert
AFTER INSERT ON appointments
BEGIN
    INSERT INTO activity_logs (action)
    VALUES ('Appointment ' || NEW.appointment_id || ' booked with status ' || NEW.status);
END;

CREATE TRIGGER trg_appointment_log_update
AFTER UPDATE OF status ON appointments
BEGIN
    INSERT INTO activity_logs (action)
    VALUES ('Appointment ' || NEW.appointment_id || ' status changed from ' || OLD.status || ' to ' || NEW.status);
END;
