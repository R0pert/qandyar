from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    national_code = db.Column(db.String(20), unique=True, nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    role = db.Column(db.String(20), default='patient')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class MedicalHistory(db.Model):
    __tablename__ = 'medical_history'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Personal Info
    age = db.Column(db.Integer)
    height = db.Column(db.Float)
    weight = db.Column(db.Float)
    
    # Visit Reason
    visit_reason = db.Column(db.Text)
    
    # Medical History
    diabetes_duration = db.Column(db.String(50))
    high_blood_pressure = db.Column(db.Boolean, default=False)
    heart_disease = db.Column(db.Boolean, default=False)
    neurological_disease = db.Column(db.Boolean, default=False)
    kidney_disease = db.Column(db.Boolean, default=False)
    eye_disease = db.Column(db.Boolean, default=False)
    foot_ulcer = db.Column(db.Boolean, default=False)
    other_diseases = db.Column(db.Text)
    
    submission_date = db.Column(db.DateTime, default=datetime.utcnow)
    version = db.Column(db.Integer, default=1)
    
    # Relationship
    user = db.relationship('User', backref=db.backref('medical_histories', lazy=True))

class MedicalDocument(db.Model):
    __tablename__ = 'medical_documents'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    content_type = db.Column(db.String(100), nullable=False)
    size = db.Column(db.Integer, nullable=False)
    data = db.Column(db.LargeBinary, nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    field_index = db.Column(db.Integer, default=0)
    document_type = db.Column(db.String(50), nullable=False)
    
    # OCR Fields
    ocr_text = db.Column(db.Text)  # Store extracted text
    ocr_processed = db.Column(db.Boolean, default=False)  # Whether OCR has been run
    ocr_processed_at = db.Column(db.DateTime)  # When OCR was run
    ocr_language = db.Column(db.String(10), default='eng')  # Language for OCR
    
    # Relationship
    user = db.relationship('User', backref=db.backref('documents', lazy=True))

class MedicationImage(db.Model):
    __tablename__ = 'medication_images'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    image_type = db.Column(db.String(50), nullable=False)  # 'oral' or 'insulin'
    filename = db.Column(db.String(255), nullable=False)
    content_type = db.Column(db.String(100), nullable=False)
    size = db.Column(db.Integer, nullable=False)
    data = db.Column(db.LargeBinary, nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    field_index = db.Column(db.Integer, default=0)
    
    # For oral medications
    frequency = db.Column(db.String(100))
    
    # For insulin - store as JSON string
    dosing_schedule = db.Column(db.Text)
    
    # Relationship
    user = db.relationship('User', backref=db.backref('medication_images', lazy=True))

class Appointment(db.Model):
    __tablename__ = 'appointments'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    appointment_date = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(20), default='pending')
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship
    user = db.relationship('User', backref=db.backref('appointments', lazy=True))

class Medication(db.Model):
    __tablename__ = 'medications'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    dosage = db.Column(db.String(100), nullable=False)
    times_per_day = db.Column(db.Integer, nullable=False)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship
    user = db.relationship('User', backref=db.backref('medications', lazy=True))