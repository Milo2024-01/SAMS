"""
Database Models for Scholarship Application Management System (SAMS)
Roles: student, marketing, registrar, coordinator, admin (OIC), cashier
"""
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

# ── Scholarship Type Constants ──────────────────────────────────────────────
SCHOLARSHIP_TYPES = {
    'academic': 'Academic Scholarship',
    'financial_indigent': 'Financial Assistance – Indigent',
    'financial_working': 'Financial Assistance – Working Student',
    'partnership_hizon': 'Partnership – Hizon',
    'partnership_calalag': 'Partnership – Calalag',
    'partnership_nbi': 'Partnership – NBI',
    'partnership_pnp': 'Partnership – PNP',
}

# Coverage rules per type
SCHOLARSHIP_RULES = {
    'academic': {
        'min_percentage': 20,
        'max_percentage': 100,
        'maintaining_grade': 1.75,
        'no_failing': True,
        'requires_interview': True,
        'description': '20-100% discount. Maintaining grade of 1.75 required. Interview required.',
    },
    'financial_indigent': {
        'min_percentage': 50,
        'max_percentage': 50,
        'maintaining_grade': None,
        'no_failing': True,
        'requires_interview': True,
        'description': '50% discount. No maintaining grade but no failing subjects. Interview required.',
    },
    'financial_working': {
        'min_percentage': 30,
        'max_percentage': 50,
        'maintaining_grade': None,
        'no_failing': True,
        'requires_interview': True,
        'description': '30-50% discount. No maintaining grade but no failing subjects. Interview required.',
    },
    'partnership_hizon': {
        'min_percentage': 60,
        'max_percentage': 60,
        'maintaining_grade': None,
        'no_failing': True,
        'requires_interview': False,
        'description': '60% discount. No maintaining grade but no failing subjects.',
    },
    'partnership_calalag': {
        'min_percentage': 50,
        'max_percentage': 50,
        'maintaining_grade': None,
        'no_failing': True,
        'requires_interview': False,
        'description': '50% discount. No maintaining grade but no failing subjects.',
    },
    'partnership_nbi': {
        'min_percentage': 50,
        'max_percentage': 50,
        'maintaining_grade': None,
        'no_failing': True,
        'requires_interview': False,
        'description': '50% discount. No maintaining grade but no failing subjects.',
    },
    'partnership_pnp': {
        'min_percentage': 50,
        'max_percentage': 50,
        'maintaining_grade': None,
        'no_failing': True,
        'requires_interview': False,
        'description': '50% discount. No maintaining grade but no failing subjects.',
    },
}

# Required documents per scholarship category
REQUIRED_DOCUMENTS = {
    'academic': [
        {'type': 'application_form', 'label': 'Scholarship Application Form', 'required': True},
        {'type': 'transcript_grades', 'label': 'Transcript of Records / Report Card', 'required': True},
        {'type': 'good_moral_certificate', 'label': 'Certificate of Good Moral Character', 'required': True},
        {'type': 'birth_certificate', 'label': 'Photocopy of Birth Certificate', 'required': True},
        {'type': 'id_photos', 'label': '2 pcs 2x2 ID Photos', 'required': True},
    ],
    'financial_indigent': [
        {'type': 'application_form', 'label': 'Scholarship Application Form', 'required': True},
        {'type': 'indigent_certificate', 'label': 'Indigent Certificate from Barangay', 'required': True},
    ],
    'financial_working': [
        {'type': 'application_form', 'label': 'Scholarship Application Form', 'required': True},
        {'type': 'payslip_or_coe', 'label': 'Payslip or Certificate of Employment with Salary', 'required': True},
    ],
    'partnership': [
        {'type': 'application_form', 'label': 'Scholarship Application Form', 'required': True},
        {'type': 'endorsement_letter', 'label': 'Endorsement Letter', 'required': True},
    ],
}

# Documents required for continuing students (renewal)
CONTINUING_STUDENT_DOCUMENTS = [
    {'type': 'gradeslip', 'label': 'Grade Slip / Latest Grades', 'required': True},
]

# Workflow stages
APPLICATION_STAGES = {
    'draft':                  {'label': 'Draft',                         'order': 0},
    'submitted':              {'label': 'Submitted',                     'order': 1},
    'marketing_endorsed':     {'label': 'Endorsed by Marketing',         'order': 2},
    'registrar_verified':     {'label': 'Documents Verified by Registrar','order': 3},
    'registrar_rejected':     {'label': 'Registrar Rejected',            'order': 3},
    'for_interview':          {'label': 'Scheduled for Interview',       'order': 4},
    'interview_done':         {'label': 'Interview Completed',           'order': 5},
    'agreement_sent':         {'label': 'Scholarship Agreement Sent',    'order': 6},
    'coordinator_approved':   {'label': 'Coordinator Approved Discount', 'order': 7},
    'coordinator_rejected':   {'label': 'Coordinator Rejected',          'order': 7},
    'oic_approved':           {'label': 'OIC / Admin Confirmed',         'order': 8},
    'oic_rejected':           {'label': 'OIC / Admin Rejected',          'order': 8},
    'cashier_assessed':       {'label': 'Cashier Assessment Printed',    'order': 9},
    'active':                 {'label': 'Active Scholar',                'order': 10},
    'terminated':             {'label': 'Terminated',                    'order': 11},
}


# ── MODELS ──────────────────────────────────────────────────────────────────

class ScholarshipType(db.Model):
    """Scholarship types that can be managed by admin."""
    __tablename__ = 'scholarship_types'

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)  # e.g., 'academic', 'partnership_hizon'
    name = db.Column(db.String(100), nullable=False)  # e.g., 'Academic Scholarship'
    description = db.Column(db.Text)
    min_percentage = db.Column(db.Float, default=0)
    max_percentage = db.Column(db.Float, default=100)
    maintaining_grade = db.Column(db.Float)  # e.g., 1.75
    no_failing_grade = db.Column(db.Boolean, default=True)
    requires_interview = db.Column(db.Boolean, default=False)
    required_documents = db.Column(db.Text)  # Comma-separated list of required docs
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    scholarships = db.relationship('Scholarship', backref='type_obj', lazy=True)


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    role = db.Column(db.String(30), nullable=False, default='student')
    phone = db.Column(db.String(20))
    address = db.Column(db.String(200))
    is_active = db.Column(db.Boolean, default=True)
    is_verified = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Student-specific
    student_number = db.Column(db.String(50))
    applicant_type = db.Column(db.String(20))
    birth_date = db.Column(db.Date)
    barangay = db.Column(db.String(100))
    municipality = db.Column(db.String(100))
    province = db.Column(db.String(100))

    # E-signature (base64)
    signature_data = db.Column(db.Text)

    # Relationships
    applications = db.relationship('Application', backref='applicant', lazy=True,
                                   foreign_keys='Application.student_id')
    documents = db.relationship('Document', backref='owner', lazy=True,
                                foreign_keys='Document.user_id')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"


class Scholarship(db.Model):
    __tablename__ = 'scholarships'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    requirements = db.Column(db.Text)
    scholarship_type = db.Column(db.String(50), nullable=False)
    type_id = db.Column(db.Integer, db.ForeignKey('scholarship_types.id'))

    min_percentage = db.Column(db.Float, default=0)
    max_percentage = db.Column(db.Float, default=100)
    coverage_percentage = db.Column(db.Float, default=100)
    maintaining_grade = db.Column(db.Float)  # e.g., 1.75
    no_failing_grade = db.Column(db.Boolean, default=True)
    requires_interview = db.Column(db.Boolean, default=False)

    slots = db.Column(db.Integer, default=50)
    slots_filled = db.Column(db.Integer, default=0)
    academic_year = db.Column(db.String(20))
    semester = db.Column(db.String(20))
    is_active = db.Column(db.Boolean, default=True)
    application_start = db.Column(db.DateTime)
    application_end = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))

    applications = db.relationship('Application', backref='scholarship', lazy=True)

    @property
    def available_slots(self):
        return self.slots - self.slots_filled

    @property
    def is_open(self):
        now = datetime.utcnow()
        if self.application_start and self.application_end:
            return self.is_active and self.application_start <= now <= self.application_end
        return self.is_active

    @property
    def type_label(self):
        return SCHOLARSHIP_TYPES.get(self.scholarship_type, self.scholarship_type)

    @property
    def rules(self):
        return SCHOLARSHIP_RULES.get(self.scholarship_type, {})


class Application(db.Model):
    __tablename__ = 'applications'

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    scholarship_id = db.Column(db.Integer, db.ForeignKey('scholarships.id'), nullable=False)
    reference_number = db.Column(db.String(50), unique=True)
    applicant_type = db.Column(db.String(20), default='new')

    # Academic
    gpa = db.Column(db.Float)
    lowest_grade = db.Column(db.Float)
    school_name = db.Column(db.String(100))
    course = db.Column(db.String(100))
    year_level = db.Column(db.String(20))

    # Financial
    monthly_income = db.Column(db.Float)
    family_income = db.Column(db.Float)

    # Employment
    job_title = db.Column(db.String(100))
    employer_name = db.Column(db.String(100))

    # Awarded coverage
    coverage_percentage = db.Column(db.Float)

    essay = db.Column(db.Text)
    special_circumstances = db.Column(db.Text)

    # Workflow
    status = db.Column(db.String(50), default='draft')
    current_stage = db.Column(db.String(50), default='draft')

    # Marketing
    marketing_endorser_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    marketing_endorsed_at = db.Column(db.DateTime)
    marketing_notes = db.Column(db.Text)

    # Registrar (e-sig)
    registrar_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    registrar_verified_at = db.Column(db.DateTime)
    registrar_notes = db.Column(db.Text)
    registrar_signature = db.Column(db.Text)
    registrar_approved = db.Column(db.Boolean)

    # Coordinator (interview + discount e-sig)
    coordinator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    interview_date = db.Column(db.DateTime)
    interview_location = db.Column(db.String(200))
    interview_meeting_link = db.Column(db.String(500))
    interview_notes = db.Column(db.Text)
    interview_score = db.Column(db.Float)

    # Scholarship Agreement (coordinator → student → coordinator)
    agreement_file = db.Column(db.String(500))           # PDF uploaded by coordinator
    agreement_sent_at = db.Column(db.DateTime)
    signed_agreement_file = db.Column(db.String(500))    # signed PDF uploaded by student
    signed_agreement_uploaded_at = db.Column(db.DateTime)

    coordinator_approved_at = db.Column(db.DateTime)
    coordinator_notes = db.Column(db.Text)
    coordinator_signature = db.Column(db.Text)
    coordinator_approved = db.Column(db.Boolean)

    # OIC / Admin (e-sig)
    oic_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    oic_confirmed_at = db.Column(db.DateTime)
    oic_notes = db.Column(db.Text)
    oic_signature = db.Column(db.Text)
    oic_approved = db.Column(db.Boolean)

    # Cashier (e-sig print)
    cashier_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    cashier_assessed_at = db.Column(db.DateTime)
    cashier_notes = db.Column(db.Text)
    cashier_signature = db.Column(db.Text)
    fee_assessment_amount = db.Column(db.Float)

    # Dates
    submitted_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    documents = db.relationship('Document', backref='application', lazy=True)
    workflow_history = db.relationship('WorkflowHistory', backref='application', lazy=True)

    marketing_endorser = db.relationship('User', foreign_keys=[marketing_endorser_id])
    registrar = db.relationship('User', foreign_keys=[registrar_id])
    coordinator = db.relationship('User', foreign_keys=[coordinator_id])
    oic = db.relationship('User', foreign_keys=[oic_id])
    cashier = db.relationship('User', foreign_keys=[cashier_id])

    @property
    def status_label(self):
        return APPLICATION_STAGES.get(self.status, {}).get('label', self.status)

    def generate_reference_number(self):
        import uuid
        year = datetime.utcnow().strftime('%Y')
        unique = str(uuid.uuid4().hex)[:8].upper()
        self.reference_number = f"SAMS-{year}-{unique}"
        return self.reference_number


class WorkflowHistory(db.Model):
    __tablename__ = 'workflow_history'

    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey('applications.id'), nullable=False)
    from_stage = db.Column(db.String(50))
    to_stage = db.Column(db.String(50), nullable=False)
    action = db.Column(db.String(200))
    notes = db.Column(db.Text)
    performed_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    performed_at = db.Column(db.DateTime, default=datetime.utcnow)
    performer = db.relationship('User', foreign_keys=[performed_by])


class Document(db.Model):
    __tablename__ = 'documents'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    application_id = db.Column(db.Integer, db.ForeignKey('applications.id'))
    document_type = db.Column(db.String(50), nullable=False)
    document_label = db.Column(db.String(200))
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255))
    file_path = db.Column(db.String(500), nullable=False)
    file_size = db.Column(db.Integer)
    mime_type = db.Column(db.String(100))

    is_verified = db.Column(db.Boolean, default=False)
    verified_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    verification_notes = db.Column(db.Text)
    verified_at = db.Column(db.DateTime)
    
    is_rejected = db.Column(db.Boolean, default=False)
    rejection_notes = db.Column(db.Text)
    rejected_at = db.Column(db.DateTime)
    
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

    verifier = db.relationship('User', foreign_keys=[verified_by])
    
    @property
    def status(self):
        if self.is_rejected:
            return 'rejected'
        elif self.is_verified:
            return 'verified'
        return 'pending'


class Notification(db.Model):
    __tablename__ = 'notifications'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    notification_type = db.Column(db.String(30))
    link = db.Column(db.String(500))
    is_read = db.Column(db.Boolean, default=False)
    read_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship('User', backref='notifications')


class ActivityLog(db.Model):
    __tablename__ = 'activity_logs'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    action = db.Column(db.String(100), nullable=False)
    entity_type = db.Column(db.String(50))
    entity_id = db.Column(db.Integer)
    details = db.Column(db.Text)
    ip_address = db.Column(db.String(50))
    user_agent = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship('User', backref='activity_logs')


class SystemSetting(db.Model):
    __tablename__ = 'system_settings'

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    value = db.Column(db.Text)
    description = db.Column(db.String(500))
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    updated_by = db.Column(db.Integer, db.ForeignKey('users.id'))


class PasswordResetRequest(db.Model):
    """Track password reset requests for admin notification."""
    __tablename__ = 'password_reset_requests'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    email = db.Column(db.String(120), nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, resolved, rejected
    resolved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    resolved_at = db.Column(db.DateTime)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', foreign_keys=[user_id], backref='password_reset_requests')
    resolver = db.relationship('User', foreign_keys=[resolved_by])
