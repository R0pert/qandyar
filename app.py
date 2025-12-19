from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from database import db, User, MedicalHistory, Appointment, MedicalDocument, Medication, MedicationImage
from models import init_db
from datetime import datetime, timedelta
import os
from werkzeug.utils import secure_filename
import json
from flask_migrate import Migrate
from ocr_utils import extract_text_from_image, extract_all_text, detect_document_language




app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Initialize database
init_db(app)

# Helper functions
def get_current_user():
    if 'user_id' in session:
        return User.query.get(session['user_id'])
    return None

def is_doctor():
    user = get_current_user()
    return user and user.role == 'doctor'

def is_patient():
    user = get_current_user()
    return user and user.role == 'patient'

# Filters
@app.template_filter('from_json')
def from_json_filter(value):
    try:
        if value:
            return json.loads(value)
        return []
    except (ValueError, TypeError):
        return []

# Initialize Flask-Migrate
migrate = Migrate(app, db)

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        name = request.form['name']
        national_code = request.form['national_code']
        phone = request.form['phone']
        
        if User.query.filter_by(username=username).first():
            flash('Username already exists', 'danger')
            return redirect(url_for('register'))
        
        if User.query.filter_by(national_code=national_code).first():
            flash('National code already registered', 'danger')
            return redirect(url_for('register'))
        
        user = User(
            username=username,
            password=password,  # In production, hash this password
            name=name,
            national_code=national_code,
            phone=phone,
            role='patient'
        )
        
        db.session.add(user)
        db.session.commit()
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username, password=password).first()
        
        if user:
            session['user_id'] = user.id
            session['user_role'] = user.role
            flash('Login successful!', 'success')
            
            if user.role == 'doctor':
                return redirect(url_for('doctor_dashboard'))
            else:
                return redirect(url_for('patient_dashboard'))
        else:
            flash('Invalid credentials', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out', 'info')
    return redirect(url_for('index'))

@app.route('/dashboard')
def dashboard():
    user = get_current_user()
    if not user:
        return redirect(url_for('login'))
    
    if user.role == 'doctor':
        return redirect(url_for('doctor_dashboard'))
    else:
        return redirect(url_for('patient_dashboard'))

@app.route('/patient/dashboard')
def patient_dashboard():
    if not is_patient():
        return redirect(url_for('login'))
    
    user = get_current_user()
    appointments = Appointment.query.filter_by(user_id=user.id).order_by(Appointment.appointment_date.desc()).limit(5).all()
    medical_history = MedicalHistory.query.filter_by(user_id=user.id).order_by(MedicalHistory.submission_date.desc()).first()
    medications = Medication.query.filter_by(user_id=user.id).order_by(Medication.created_at.desc()).limit(3).all()
    
    return render_template('dashboard.html', 
                         user=user, 
                         appointments=appointments, 
                         medical_history=medical_history,
                         medications=medications,
                         is_patient=True)

@app.route('/doctor/dashboard')
def doctor_dashboard():
    if not is_doctor():
        return redirect(url_for('login'))
    
    user = get_current_user()
    today = datetime.now().date()
    tomorrow = today + timedelta(days=1)
    
    today_appointments = Appointment.query.filter(
        db.func.date(Appointment.appointment_date) == today,
        Appointment.status.in_(['pending', 'confirmed'])
    ).order_by(Appointment.appointment_date).all()
    
    total_patients = User.query.filter_by(role='patient').count()
    pending_appointments = Appointment.query.filter_by(status='pending').count()
    
    return render_template('dashboard.html', 
                         user=user, 
                         today_appointments=today_appointments,
                         total_patients=total_patients,
                         pending_appointments=pending_appointments,
                         is_doctor=True)

@app.route('/medical-history', methods=['GET', 'POST'])
def medical_history():
    if not is_patient():
        return redirect(url_for('login'))
    
    user = get_current_user()
    
    if request.method == 'POST':
        # Handle medical history form submission
        medical_history = MedicalHistory(
            user_id=user.id,
            age=request.form.get('age'),
            height=request.form.get('height'),
            weight=request.form.get('weight'),
            visit_reason=request.form.get('visit_reason'),
            diabetes_duration=request.form.get('diabetes_duration'),
            high_blood_pressure='high_blood_pressure' in request.form,
            heart_disease='heart_disease' in request.form,
            neurological_disease='neurological_disease' in request.form,
            kidney_disease='kidney_disease' in request.form,
            eye_disease='eye_disease' in request.form,
            foot_ulcer='foot_ulcer' in request.form,
            other_diseases=request.form.get('other_diseases')
        )
        
        db.session.add(medical_history)
        db.session.commit()
        
        flash('Medical history submitted successfully!', 'success')
        return redirect(url_for('patient_dashboard'))
    
    # Get latest medical history for the form
    latest_history = MedicalHistory.query.filter_by(user_id=user.id).order_by(MedicalHistory.submission_date.desc()).first()
    
    return render_template('patient-medical_form.html', 
                         user=user, 
                         medical_history=latest_history)

@app.route('/patient/appointments')
def patient_appointments():
    if not is_patient():
        return redirect(url_for('login'))
    
    user = get_current_user()
    appointments = Appointment.query.filter_by(user_id=user.id).order_by(Appointment.appointment_date.desc()).all()
    
    return render_template('patient_appointment.html', 
                         user=user, 
                         appointments=appointments)

@app.route('/doctor/appointments')
def doctor_appointments():
    if not is_doctor():
        return redirect(url_for('login'))
    
    appointments = Appointment.query.order_by(Appointment.appointment_date.desc()).all()
    
    return render_template('doctor_appointment.html', 
                         appointments=appointments)

@app.route('/book-appointment', methods=['POST'])
def book_appointment():
    if not is_patient():
        return redirect(url_for('login'))
    
    user = get_current_user()
    appointment_datetime_str = request.form.get('appointment_datetime')
    notes = request.form.get('notes', '')
    
    if not appointment_datetime_str:
        flash('Please select both date and time', 'danger')
        return redirect(url_for('patient_appointments'))
    
    try:
        # Parse the combined datetime string
        appointment_date = datetime.strptime(appointment_datetime_str, '%Y-%m-%dT%H:%M')
        
        # Check if appointment slot is available
        existing_appointment = Appointment.query.filter(
            Appointment.appointment_date == appointment_date,
            Appointment.status.in_(['pending', 'confirmed'])
        ).first()
        
        if existing_appointment:
            flash('This time slot is already booked. Please choose another time.', 'danger')
            return redirect(url_for('patient_appointments'))
        
        appointment = Appointment(
            user_id=user.id,
            appointment_date=appointment_date,
            notes=notes,
            status='pending'
        )
        
        db.session.add(appointment)
        db.session.commit()
        
        # Format the appointment time for the success message
        time_str = appointment_date.strftime('%I:%M %p').lstrip('0')
        date_str = appointment_date.strftime('%B %d, %Y')
        flash(f'Appointment booked successfully for {time_str} on {date_str}!', 'success')
        
    except ValueError as e:
        flash(f'Invalid date/time format: {str(e)}', 'danger')
    except Exception as e:
        flash(f'Error booking appointment: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('patient_appointments'))

@app.route('/update-appointment-status/<int:appointment_id>', methods=['POST'])
def update_appointment_status(appointment_id):
    if not is_doctor():
        return redirect(url_for('login'))
    
    appointment = Appointment.query.get_or_404(appointment_id)
    new_status = request.form['status']
    
    if new_status in ['pending', 'confirmed', 'cancelled', 'completed']:
        appointment.status = new_status
        db.session.commit()
        flash('Appointment status updated!', 'success')
    
    return redirect(url_for('doctor_appointments'))

@app.route('/patient/medical-history')
def patient_medical_history():
    if not is_patient():
        return redirect(url_for('login'))
    
    user = get_current_user()
    medical_history = MedicalHistory.query.filter_by(user_id=user.id).order_by(MedicalHistory.submission_date.desc()).all()
    
    return render_template('medical_history.html', 
                         user=user, 
                         medical_history_list=medical_history)

@app.route('/doctor/patients')
def doctor_patients():
    if not is_doctor():
        return redirect(url_for('login'))
    
    patients = User.query.filter_by(role='patient').all()
    return render_template('doctor_medications.html', patients=patients)


@app.route('/doctor/patient/<int:patient_id>')
def doctor_patient_detail(patient_id):
    if not is_doctor():
        return redirect(url_for('login'))
    
    patient = User.query.get_or_404(patient_id)
    if patient.role != 'patient':
        flash('User is not a patient', 'danger')
        return redirect(url_for('doctor_patients'))
    
    # Get all medical history records for this patient
    medical_history_list = MedicalHistory.query.filter_by(
        user_id=patient.id
    ).order_by(MedicalHistory.submission_date.desc()).all()
    
    # Get all appointments for this patient
    appointments = Appointment.query.filter_by(
        user_id=patient.id
    ).order_by(Appointment.appointment_date.desc()).all()
    
    # Get latest medical history
    latest_medical_history = medical_history_list[0] if medical_history_list else None
    
    # Get medication images with parsed schedules
    medication_images = MedicationImage.query.filter_by(
        user_id=patient.id
    ).order_by(MedicationImage.uploaded_at.desc()).all()
    
    # Parse dosing schedules for insulin images
    medication_images_with_data = []
    for image in medication_images:
        schedule_data = []
        if image.image_type == 'insulin' and image.dosing_schedule:
            try:
                schedule_data = json.loads(image.dosing_schedule)
            except (ValueError, TypeError):
                schedule_data = []
        
        medication_images_with_data.append({
            'image': image,
            'schedule': schedule_data
        })
    
    return render_template('doctor_patient_detail.html',
                         patient=patient,
                         medical_history_list=medical_history_list,
                         latest_medical_history=latest_medical_history,
                         appointments=appointments,
                         medication_images_with_data=medication_images_with_data)

@app.route('/doctor/patient/<int:patient_id>/prescribe', methods=['GET', 'POST'])
def prescribe_medication(patient_id):
    if not is_doctor():
        return redirect(url_for('login'))
    
    patient = User.query.get_or_404(patient_id)
    if patient.role != 'patient':
        flash('User is not a patient', 'danger')
        return redirect(url_for('doctor_patients'))
    
    if request.method == 'POST':
        name = request.form['name']
        dosage = request.form['dosage']
        times_per_day = request.form['times_per_day']
        notes = request.form.get('notes', '')
        
        medication = Medication(
            user_id=patient.id,
            name=name,
            dosage=dosage,
            times_per_day=times_per_day,
            notes=notes
        )
        
        db.session.add(medication)
        db.session.commit()
        
        flash(f'Medication prescribed successfully for {patient.name}!', 'success')
        return redirect(url_for('doctor_patient_detail', patient_id=patient.id))
    
    return render_template('doctor_prescribe_medication.html', patient=patient)

@app.route('/doctor/patient/<int:patient_id>/medications')
def doctor_patient_medications(patient_id):
    if not is_doctor():
        return redirect(url_for('login'))
    
    patient = User.query.get_or_404(patient_id)
    if patient.role != 'patient':
        flash('User is not a patient', 'danger')
        return redirect(url_for('doctor_patients'))
    
    medications = Medication.query.filter_by(user_id=patient.id).order_by(Medication.created_at.desc()).all()
    
    return render_template('doctor_patient_medications.html', 
                         patient=patient, 
                         medications=medications)

@app.route('/doctor/medication/<int:medication_id>/delete', methods=['POST'])
def delete_medication(medication_id):
    if not is_doctor():
        return redirect(url_for('login'))
    
    medication = Medication.query.get_or_404(medication_id)
    patient_id = medication.user_id
    
    db.session.delete(medication)
    db.session.commit()
    
    flash('Medication deleted successfully!', 'success')
    return redirect(url_for('doctor_patient_medications', patient_id=patient_id))

# Update patient_medications route to show actual medications
@app.route('/patient/medications')
def patient_medications():
    if not is_patient():
        return redirect(url_for('login'))
    
    user = get_current_user()
    medications = Medication.query.filter_by(user_id=user.id).order_by(Medication.created_at.desc()).all()
    
    return render_template('patient_medications.html', 
                         user=user, 
                         medications=medications)



# Configure upload settings
ALLOWED_EXTENSIONS = {'pdf', 'jpg', 'jpeg', 'png', 'gif', 'doc', 'docx', 'txt', 'dcm', 'dicom'}
MAX_FILE_SIZE = 16 * 1024 * 1024  # 16MB

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/patient/medical-documents')
def patient_medical_documents():
    if not is_patient():
        return redirect(url_for('login'))
    
    user = get_current_user()
    
    # Get all documents grouped by type
    document_types = ['heart', 'neurological', 'eye', 'labtest', 'drug', 'insulin']
    documents_by_type = {}
    
    for doc_type in document_types:
        documents_by_type[doc_type] = MedicalDocument.query.filter_by(
            user_id=user.id, 
            document_type=doc_type
        ).order_by(MedicalDocument.uploaded_at.desc()).all()
    
    # Get all documents for the table
    all_documents = MedicalDocument.query.filter_by(user_id=user.id).order_by(
        MedicalDocument.uploaded_at.desc()
    ).all()
    
    return render_template('patient_medical_documents.html',
                         user=user,
                         documents_by_type=documents_by_type,
                         all_documents=all_documents)

@app.route('/upload-medical-document', methods=['POST'])
def upload_medical_document():
    if not is_patient():
        return redirect(url_for('login'))
    
    user = get_current_user()
    
    if 'file' not in request.files:
        flash('No file selected', 'danger')
        return redirect(url_for('patient_medical_documents'))
    
    file = request.files['file']
    document_type = request.form.get('document_type')
    
    if file.filename == '':
        flash('No file selected', 'danger')
        return redirect(url_for('patient_medical_documents'))
    
    if not document_type:
        flash('Please select document type', 'danger')
        return redirect(url_for('patient_medical_documents'))
    
    if file and allowed_file(file.filename):
        if file.content_length > MAX_FILE_SIZE:
            flash('File size exceeds 16MB limit', 'danger')
            return redirect(url_for('patient_medical_documents'))
        
        try:
            filename = secure_filename(file.filename)
            file_data = file.read()
            
            medical_document = MedicalDocument(
                filename=filename,
                content_type=file.content_type,
                size=len(file_data),
                data=file_data,
                document_type=document_type,
                user_id=user.id,
                field_index=0  # You can implement indexing logic if needed
            )
            
            db.session.add(medical_document)
            db.session.commit()
            
            flash(f'Document "{filename}" uploaded successfully!', 'success')
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error uploading file: {str(e)}', 'danger')
            
    else:
        flash('Invalid file type. Allowed types: PDF, JPG, PNG, GIF, DOC, TXT, DICOM', 'danger')
    
    return redirect(url_for('patient_medical_documents'))

@app.route('/view-medical-document/<int:document_id>')
def view_medical_document(document_id):
    if not (is_patient() or is_doctor()):
        return redirect(url_for('login'))
    
    document = MedicalDocument.query.get_or_404(document_id)
    
    # Check if user has permission to view this document
    current_user = get_current_user()
    if current_user.role == 'patient' and document.user_id != current_user.id:
        flash('Access denied', 'danger')
        return redirect(url_for('patient_medical_documents'))
    
    # For doctors, they can view any patient's documents
    # For images and PDFs, return the file
    if document.filename.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.pdf')):
        from flask import Response
        return Response(document.data, mimetype=document.content_type)
    else:
        # For other file types, force download
        return download_medical_document(document_id)

@app.route('/download-medical-document/<int:document_id>')
def download_medical_document(document_id):
    if not (is_patient() or is_doctor()):
        return redirect(url_for('login'))
    
    document = MedicalDocument.query.get_or_404(document_id)
    
    # Check if user has permission to download this document
    current_user = get_current_user()
    if current_user.role == 'patient' and document.user_id != current_user.id:
        flash('Access denied', 'danger')
        return redirect(url_for('patient_medical_documents'))
    
    # Doctors can download any patient's documents
    from flask import Response
    response = Response(document.data, mimetype=document.content_type)
    response.headers['Content-Disposition'] = f'attachment; filename={document.filename}'
    return response

@app.route('/delete-medical-document/<int:document_id>', methods=['POST'])
def delete_medical_document(document_id):
    if not is_patient():
        return redirect(url_for('login'))
    
    document = MedicalDocument.query.get_or_404(document_id)
    
    # Check if user owns this document
    current_user = get_current_user()
    if document.user_id != current_user.id:
        flash('Access denied', 'danger')
        return redirect(url_for('patient_medical_documents'))
    
    try:
        db.session.delete(document)
        db.session.commit()
        flash('Document deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting document: {str(e)}', 'danger')
    
    return redirect(url_for('patient_medical_documents'))

# Doctor view of patient documents
@app.route('/doctor/patient/<int:patient_id>/documents')
def doctor_view_patient_documents(patient_id):
    if not is_doctor():
        return redirect(url_for('login'))
    
    patient = User.query.get_or_404(patient_id)
    if patient.role != 'patient':
        flash('User is not a patient', 'danger')
        return redirect(url_for('doctor_patients'))
    
    # Get all documents grouped by type
    document_types = ['heart', 'neurological', 'eye', 'labtest', 'drug', 'insulin']
    documents_by_type = {}
    
    for doc_type in document_types:
        documents_by_type[doc_type] = MedicalDocument.query.filter_by(
            user_id=patient.id, 
            document_type=doc_type
        ).order_by(MedicalDocument.uploaded_at.desc()).all()
    
    all_documents = MedicalDocument.query.filter_by(user_id=patient.id).order_by(
        MedicalDocument.uploaded_at.desc()
    ).all()
    
    return render_template('doctor_patient_documents.html',
                         patient=patient,
                         documents_by_type=documents_by_type,
                         all_documents=all_documents)

# Medication image routes
@app.route('/patient/medication-images')
def patient_medication_images():
    if not is_patient():
        return redirect(url_for('login'))
    
    user = get_current_user()
    
    # Get images by type
    oral_images = MedicationImage.query.filter_by(
        user_id=user.id, 
        image_type='oral'
    ).order_by(MedicationImage.uploaded_at.desc()).all()
    
    insulin_images = MedicationImage.query.filter_by(
        user_id=user.id, 
        image_type='insulin'
    ).order_by(MedicationImage.uploaded_at.desc()).all()
    
    return render_template('patient_medication_images.html',
                         user=user,
                         oral_images=oral_images,
                         insulin_images=insulin_images)

@app.route('/upload-medication-image', methods=['POST'])
def upload_medication_image():
    if not is_patient():
        return redirect(url_for('login'))
    
    user = get_current_user()
    
    if 'file' not in request.files:
        flash('No file selected', 'danger')
        return redirect(url_for('patient_medication_images'))
    
    file = request.files['file']
    image_type = request.form.get('image_type')
    
    if file.filename == '':
        flash('No file selected', 'danger')
        return redirect(url_for('patient_medication_images'))
    
    if not image_type:
        flash('Please select medication type', 'danger')
        return redirect(url_for('patient_medication_images'))
    
    allowed_extensions = {'jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp'}
    
    def allowed_file(filename):
        return '.' in filename and \
               filename.rsplit('.', 1)[1].lower() in allowed_extensions
    
    if file and allowed_file(file.filename):
        if file.content_length > 16 * 1024 * 1024:  # 16MB
            flash('File size exceeds 16MB limit', 'danger')
            return redirect(url_for('patient_medication_images'))
        
        try:
            filename = secure_filename(file.filename)
            file_data = file.read()
            
            # Prepare medication image data
            medication_image = MedicationImage(
                filename=filename,
                content_type=file.content_type,
                size=len(file_data),
                data=file_data,
                image_type=image_type,
                user_id=user.id,
                field_index=0
            )
            
            # Add type-specific data
            if image_type == 'oral':
                frequency = request.form.get('frequency', '')
                if not frequency:
                    flash('Please enter frequency for oral medication', 'danger')
                    return redirect(url_for('patient_medication_images'))
                medication_image.frequency = frequency
                
            elif image_type == 'insulin':
                # Process dosing schedule
                frequencies = request.form.getlist('frequency[]')
                dosages = request.form.getlist('dosage[]')
                
                if not frequencies or not dosages or len(frequencies) != len(dosages):
                    flash('Please add at least one dosing schedule item', 'danger')
                    return redirect(url_for('patient_medication_images'))
                
                dosing_schedule = []
                for freq, dose in zip(frequencies, dosages):
                    if freq and dose:  # Skip empty entries
                        dosing_schedule.append({
                            'frequency': freq,
                            'dosage': dose
                        })
                
                if not dosing_schedule:
                    flash('Please add at least one dosing schedule item', 'danger')
                    return redirect(url_for('patient_medication_images'))
                
                medication_image.dosing_schedule = json.dumps(dosing_schedule)
            
            db.session.add(medication_image)
            db.session.commit()
            
            flash(f'Medication image uploaded successfully!', 'success')
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error uploading image: {str(e)}', 'danger')
            
    else:
        flash('Invalid file type. Allowed types: JPG, PNG, GIF, BMP, WebP', 'danger')
    
    return redirect(url_for('patient_medication_images'))

@app.route('/view-medication-image/<int:image_id>')
def view_medication_image(image_id):
    if not (is_patient() or is_doctor()):
        return redirect(url_for('login'))
    
    image = MedicationImage.query.get_or_404(image_id)
    
    # Check if user has permission to view this image
    current_user = get_current_user()
    if current_user.role == 'patient' and image.user_id != current_user.id:
        flash('Access denied', 'danger')
        return redirect(url_for('patient_medication_images'))
    
    from flask import Response
    return Response(image.data, mimetype=image.content_type)

@app.route('/download-medication-image/<int:image_id>')
def download_medication_image(image_id):
    if not (is_patient() or is_doctor()):
        return redirect(url_for('login'))
    
    image = MedicationImage.query.get_or_404(image_id)
    
    # Check if user has permission to download this image
    current_user = get_current_user()
    if current_user.role == 'patient' and image.user_id != current_user.id:
        flash('Access denied', 'danger')
        return redirect(url_for('patient_medication_images'))
    
    from flask import Response
    response = Response(image.data, mimetype=image.content_type)
    response.headers['Content-Disposition'] = f'attachment; filename={image.filename}'
    return response

@app.route('/delete-medication-image/<int:image_id>', methods=['POST'])
def delete_medication_image(image_id):
    if not is_patient():
        return redirect(url_for('login'))
    
    image = MedicationImage.query.get_or_404(image_id)
    
    # Check if user owns this image
    current_user = get_current_user()
    if image.user_id != current_user.id:
        flash('Access denied', 'danger')
        return redirect(url_for('patient_medication_images'))
    
    try:
        db.session.delete(image)
        db.session.commit()
        flash('Medication image deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting image: {str(e)}', 'danger')
    
    return redirect(url_for('patient_medication_images'))

# Doctor view of patient medication images
@app.route('/doctor/patient/<int:patient_id>/medication-images')
def doctor_view_patient_medication_images(patient_id):
    if not is_doctor():
        return redirect(url_for('login'))
    
    patient = User.query.get_or_404(patient_id)
    if patient.role != 'patient':
        flash('User is not a patient', 'danger')
        return redirect(url_for('doctor_patients'))
    
    # Get images by type
    oral_images = MedicationImage.query.filter_by(
        user_id=patient.id, 
        image_type='oral'
    ).order_by(MedicationImage.uploaded_at.desc()).all()
    
    insulin_images = MedicationImage.query.filter_by(
        user_id=patient.id, 
        image_type='insulin'
    ).order_by(MedicationImage.uploaded_at.desc()).all()
    
    # Parse dosing schedules for insulin images
    insulin_images_with_schedule = []
    for image in insulin_images:
        schedule_data = []
        if image.dosing_schedule:
            try:
                schedule_data = json.loads(image.dosing_schedule)
            except (ValueError, TypeError):
                schedule_data = []
        
        insulin_images_with_schedule.append({
            'image': image,
            'schedule': schedule_data
        })
    
    # Calculate last upload date
    last_upload = None
    if oral_images:
        last_upload = oral_images[0].uploaded_at if not last_upload else max(last_upload, oral_images[0].uploaded_at)
    if insulin_images:
        insulin_latest = insulin_images[0].uploaded_at
        last_upload = insulin_latest if not last_upload else max(last_upload, insulin_latest)
    
    return render_template('doctor_patient_medication_images.html',
                         patient=patient,
                         oral_images=oral_images,
                         insulin_images_with_schedule=insulin_images_with_schedule,
                         last_upload=last_upload)

import json
from datetime import datetime


# OCR Processing Route
@app.route('/process-document-ocr/<int:document_id>', methods=['POST'])
def process_document_ocr(document_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    document = MedicalDocument.query.get_or_404(document_id)
    
    # Check permissions
    if session['user_role'] == 'patient' and document.user_id != session['user_id']:
        flash('Access denied', 'danger')
        return redirect(url_for('patient_medical_documents'))
    
    # Check if document is an image
    if not document.content_type.startswith('image/'):
        flash('OCR can only process images', 'warning')
        return redirect(request.referrer or url_for('patient_medical_documents'))
    
    try:
        # Process OCR
        ocr_text = extract_text_from_image(document.data, language='eng+fas+ara')
        
        if ocr_text:
            # Get text statistics
            text_stats = extract_all_text(ocr_text)
            
            # Save to database
            document.ocr_text = ocr_text
            document.ocr_processed = True
            document.ocr_processed_at = datetime.utcnow()
            document.ocr_language = text_stats.get('language', 'eng')
            
            db.session.commit()
            
            # Show statistics in success message
            char_count = text_stats.get('character_count', 0)
            word_count = text_stats.get('word_count', 0)
            flash(f'OCR processing completed! Extracted {word_count} words ({char_count} characters)', 'success')
        else:
            flash('No text could be extracted from the image', 'warning')
            
    except Exception as e:
        db.session.rollback()
        flash(f'OCR processing failed: {str(e)}', 'danger')
    
    return redirect(request.referrer or url_for('patient_medical_documents'))

# View OCR Results
@app.route('/view-document-ocr/<int:document_id>')
def view_document_ocr(document_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    document = MedicalDocument.query.get_or_404(document_id)
    
    # Check permissions
    if session['user_role'] == 'patient' and document.user_id != session['user_id']:
        flash('Access denied', 'danger')
        return redirect(url_for('patient_medical_documents'))
    
    # Get text statistics
    text_stats = {}
    if document.ocr_text:
        text_stats = extract_all_text(document.ocr_text)
    
    return render_template('view_ocr_results.html',
                         document=document,
                         text_stats=text_stats)

# Auto-process OCR on upload (optional)
def process_ocr_on_upload(document_id):
    """Background task to process OCR after upload"""
    document = MedicalDocument.query.get(document_id)
    if not document:
        return
    
    # Only process images
    if document.content_type.startswith('image/'):
        try:
            ocr_text = extract_text_from_image(document.data, language='eng+fas+ara')
            if ocr_text:
                document.ocr_text = ocr_text
                document.ocr_processed = True
                document.ocr_processed_at = datetime.utcnow()
                document.ocr_language = detect_document_language(ocr_text)
                db.session.commit()
        except Exception as e:
            print(f"Auto-OCR failed for document {document_id}: {str(e)}")

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)