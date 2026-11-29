CREATE TABLE specializations (
    spec_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    spec_name VARCHAR2(80) NOT NULL UNIQUE
);

CREATE TABLE doctors (
    doctor_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR2(100) NOT NULL,
    spec_id NUMBER NOT NULL REFERENCES specializations(spec_id),
    phone VARCHAR2(20),
    email VARCHAR2(100) UNIQUE,
    available_days VARCHAR2(60),
    fee NUMBER(8,2) CHECK (fee >= 0)
);

CREATE TABLE patients (
    patient_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR2(100) NOT NULL,
    email VARCHAR2(100) NOT NULL UNIQUE,
    password_hash VARCHAR2(255) NOT NULL,
    gender VARCHAR2(10) CHECK (gender IN ('Male','Female','Other')),
    date_of_birth DATE,
    phone VARCHAR2(20),
    status VARCHAR2(10) DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','BLOCKED')),
    created_at DATE DEFAULT SYSDATE
);

CREATE TABLE admins (
    admin_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username VARCHAR2(50) NOT NULL UNIQUE,
    password_hash VARCHAR2(255) NOT NULL
);

CREATE TABLE diseases (
    disease_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    disease_name VARCHAR2(100) NOT NULL UNIQUE,
    description VARCHAR2(500),
    spec_id NUMBER REFERENCES specializations(spec_id)
);

CREATE TABLE symptoms (
    symptom_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    symptom_name VARCHAR2(100) NOT NULL UNIQUE
);

CREATE TABLE disease_symptoms (
    disease_id NUMBER NOT NULL REFERENCES diseases(disease_id),
    symptom_id NUMBER NOT NULL REFERENCES symptoms(symptom_id),
    PRIMARY KEY (disease_id, symptom_id)
);

CREATE TABLE predictions (
    prediction_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id NUMBER NOT NULL REFERENCES patients(patient_id),
    disease_id NUMBER NOT NULL REFERENCES diseases(disease_id),
    confidence NUMBER(5,2) CHECK (confidence BETWEEN 0 AND 100),
    predicted_at DATE DEFAULT SYSDATE
);

CREATE TABLE appointments (
    appointment_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id NUMBER NOT NULL REFERENCES patients(patient_id),
    doctor_id NUMBER NOT NULL REFERENCES doctors(doctor_id),
    appointment_date DATE NOT NULL,
    status VARCHAR2(10) DEFAULT 'PENDING' CHECK (status IN ('PENDING','APPROVED','REJECTED','CANCELLED')),
    created_at DATE DEFAULT SYSDATE
);