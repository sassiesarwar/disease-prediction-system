INSERT INTO specializations (spec_name) VALUES ('General Physician');
INSERT INTO specializations (spec_name) VALUES ('Neurologist');
INSERT INTO specializations (spec_name) VALUES ('Gastroenterologist');
INSERT INTO specializations (spec_name) VALUES ('Dermatologist');
INSERT INTO specializations (spec_name) VALUES ('Cardiologist');

INSERT INTO doctors (full_name, spec_id, phone, email, available_days, fee) VALUES ('Dr. Ahmed Khan', (SELECT spec_id FROM specializations WHERE spec_name = 'General Physician'), '0300-0000001', 'doctor1@example.com', 'Mon-Fri', 1000);
INSERT INTO doctors (full_name, spec_id, phone, email, available_days, fee) VALUES ('Dr. Sana Malik', (SELECT spec_id FROM specializations WHERE spec_name = 'Neurologist'), '0300-0000002', 'doctor2@example.com', 'Mon-Wed', 2000);
INSERT INTO doctors (full_name, spec_id, phone, email, available_days, fee) VALUES ('Dr. Bilal Hussain', (SELECT spec_id FROM specializations WHERE spec_name = 'Gastroenterologist'), '0300-0000003', 'doctor3@example.com', 'Tue-Sat', 1800);
INSERT INTO doctors (full_name, spec_id, phone, email, available_days, fee) VALUES ('Dr. Ayesha Raza', (SELECT spec_id FROM specializations WHERE spec_name = 'Dermatologist'), '0300-0000004', 'doctor4@example.com', 'Mon-Thu', 1500);
INSERT INTO doctors (full_name, spec_id, phone, email, available_days, fee) VALUES ('Dr. Imran Shah', (SELECT spec_id FROM specializations WHERE spec_name = 'Cardiologist'), '0300-0000005', 'doctor5@example.com', 'Wed-Sun', 2500);

INSERT INTO diseases (disease_name, description, spec_id) VALUES ('Flu', 'Viral infection of nose, throat and lungs', (SELECT spec_id FROM specializations WHERE spec_name = 'General Physician'));
INSERT INTO diseases (disease_name, description, spec_id) VALUES ('Common Cold', 'Mild viral infection of nose and throat', (SELECT spec_id FROM specializations WHERE spec_name = 'General Physician'));
INSERT INTO diseases (disease_name, description, spec_id) VALUES ('Typhoid', 'Bacterial infection spread through contaminated food and water', (SELECT spec_id FROM specializations WHERE spec_name = 'General Physician'));
INSERT INTO diseases (disease_name, description, spec_id) VALUES ('Migraine', 'Severe recurring headache often with nausea', (SELECT spec_id FROM specializations WHERE spec_name = 'Neurologist'));
INSERT INTO diseases (disease_name, description, spec_id) VALUES ('Gastroenteritis', 'Inflammation of stomach and intestines', (SELECT spec_id FROM specializations WHERE spec_name = 'Gastroenterologist'));
INSERT INTO diseases (disease_name, description, spec_id) VALUES ('Eczema', 'Skin condition causing itchy and inflamed patches', (SELECT spec_id FROM specializations WHERE spec_name = 'Dermatologist'));
INSERT INTO diseases (disease_name, description, spec_id) VALUES ('Hypertension', 'Persistently high blood pressure', (SELECT spec_id FROM specializations WHERE spec_name = 'Cardiologist'));

INSERT INTO symptoms (symptom_name) VALUES ('Fever');
INSERT INTO symptoms (symptom_name) VALUES ('Cough');
INSERT INTO symptoms (symptom_name) VALUES ('Headache');
INSERT INTO symptoms (symptom_name) VALUES ('Body Pain');
INSERT INTO symptoms (symptom_name) VALUES ('Fatigue');
INSERT INTO symptoms (symptom_name) VALUES ('Sneezing');
INSERT INTO symptoms (symptom_name) VALUES ('Runny Nose');
INSERT INTO symptoms (symptom_name) VALUES ('Sore Throat');
INSERT INTO symptoms (symptom_name) VALUES ('Nausea');
INSERT INTO symptoms (symptom_name) VALUES ('Vomiting');
INSERT INTO symptoms (symptom_name) VALUES ('Diarrhea');
INSERT INTO symptoms (symptom_name) VALUES ('Stomach Pain');
INSERT INTO symptoms (symptom_name) VALUES ('Skin Rash');
INSERT INTO symptoms (symptom_name) VALUES ('Itching');
INSERT INTO symptoms (symptom_name) VALUES ('Dizziness');
INSERT INTO symptoms (symptom_name) VALUES ('Chest Pain');
INSERT INTO symptoms (symptom_name) VALUES ('Sensitivity to Light');

INSERT INTO disease_symptoms (disease_id, symptom_id) SELECT d.disease_id, s.symptom_id FROM diseases d, symptoms s WHERE d.disease_name = 'Flu' AND s.symptom_name IN ('Fever', 'Cough', 'Headache', 'Body Pain', 'Fatigue', 'Sore Throat');
INSERT INTO disease_symptoms (disease_id, symptom_id) SELECT d.disease_id, s.symptom_id FROM diseases d, symptoms s WHERE d.disease_name = 'Common Cold' AND s.symptom_name IN ('Sneezing', 'Runny Nose', 'Sore Throat', 'Cough');
INSERT INTO disease_symptoms (disease_id, symptom_id) SELECT d.disease_id, s.symptom_id FROM diseases d, symptoms s WHERE d.disease_name = 'Typhoid' AND s.symptom_name IN ('Fever', 'Headache', 'Stomach Pain', 'Fatigue', 'Diarrhea');
INSERT INTO disease_symptoms (disease_id, symptom_id) SELECT d.disease_id, s.symptom_id FROM diseases d, symptoms s WHERE d.disease_name = 'Migraine' AND s.symptom_name IN ('Headache', 'Nausea', 'Dizziness', 'Sensitivity to Light');
INSERT INTO disease_symptoms (disease_id, symptom_id) SELECT d.disease_id, s.symptom_id FROM diseases d, symptoms s WHERE d.disease_name = 'Gastroenteritis' AND s.symptom_name IN ('Nausea', 'Vomiting', 'Diarrhea', 'Stomach Pain', 'Fever');
INSERT INTO disease_symptoms (disease_id, symptom_id) SELECT d.disease_id, s.symptom_id FROM diseases d, symptoms s WHERE d.disease_name = 'Eczema' AND s.symptom_name IN ('Skin Rash', 'Itching');
INSERT INTO disease_symptoms (disease_id, symptom_id) SELECT d.disease_id, s.symptom_id FROM diseases d, symptoms s WHERE d.disease_name = 'Hypertension' AND s.symptom_name IN ('Headache', 'Chest Pain', 'Dizziness', 'Fatigue');

COMMIT;