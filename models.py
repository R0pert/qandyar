from database import db, User, MedicalHistory, Appointment, MedicalDocument, Medication

def init_db(app):
    db.init_app(app)
    with app.app_context():
        db.create_all()
        # Create default doctor user
        doctor = User.query.filter_by(role='doctor').first()
        if not doctor:
            doctor = User(
                username='doctor',
                password='doctor123',
                name='Dr. Smith',
                national_code='1234567890',
                phone='09123456789',
                role='doctor'
            )
            db.session.add(doctor)
            db.session.commit()