"""
Database Models for Scholarship Application Management System (SAMS)
Based on Section 3.2 Scholarship Types, Eligibility, Coverage and Requirements
"""
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

# Scholarship Type Constants
SCHOLARSHIP_TYPES = {
    'merit': 'Merit Scholarship',
    'academic': 'Academic Scholarship',
    'financial_assistance_indigent': 'Financial Assistance (Indigent)',
    'financial_assistance_working': 'Financial Assistance (Working Student)',
    'partnership_afp': 'Partnership Scholarship (AFP)',
    'partnership_nbi': 'Partnership Scholarship (NBI)',
    'partnership_pnp': 'Partnership Scholarship (PNP)',
    'partnership_lgu': 'Partnership Scholarship (LGU)',
    'promotional': 'Promotional Scholarship Grant'
}

# Coverage Levels based on policy
COVERAGE_LEVELS = {
    'merit': {
        'highest_honors': {'percentage': 100, 'label': 'Highest Honors - 100% Scholarship'},
        'high_honors': {'percentage': 50, 'label': 'High Honors - 50% Scholarship'}
    },
    'academic': {
        'level_1': {'percentage': 100, 'label': 'Avg 1.25 (no grade < 1.50) - 100% Scholarship', 'avg_gpa': 1.25, 'min_grade': 1.50},
        'level_2': {'percentage': 50, 'label': 'Avg 1.50 (no grade < 1.75) - 50% Scholarship', 'avg_gpa': 1.50, 'min_grade': 1.75},
        'level_3': {'percentage': 20, 'label': 'Avg 1.75 (no grade < 2.00) - 20% Scholarship', 'avg_gpa': 1.75, 'min_grade': 2.00}
    },
    'financial_assistance_indigent': {
        'standard': {'percentage': 50, 'label': 'Indigent SHS Graduate - 50% Scholarship'}
    },
    'financial_assistance_working': {
        'level_1': {'percentage': 50, 'label': 'Monthly Income ≤ Php17,500 - 50% Scholarship', 'max_income': 17500},
        'level_2': {'percentage': 40, 'label': 'Monthly Income Php20,000-22,499 - 40% Scholarship', 'min_income': 20000, 'max_income': 22499},
        'level_3': {'percentage': 30, 'label': 'Monthly Income Php22,500-25,000 - 30% Scholarship', 'min_income': 22500, 'max_income': 25000}
    },
    'partnership_lgu': {
        'standard': {'percentage': 50, 'label': 'LGU Constituent - 50% Scholarship'}
    },
    'partnership_afp': {
        'mou_based': {'percentage': None, 'label': 'Based on MOU/MOA approved by CEO/COO'}
    },
    'partnership_nbi': {
        'mou_based': {'percentage': None, 'label': 'Based on MOU/MOA approved by CEO/COO'}
    },
    'partnership_pnp': {
        'mou_based': {'percentage': None, 'label': 'Based on MOU/MOA approved by CEO/COO'}
    },
    'promotional': {
        'campaign_based': {'percentage': None, 'label': 'Based on approved grant/campaign terms'}
    }
}

# Required Documents per Scholarship Type
REQUIRED_DOCUMENTS = {
    'merit': [
        {'type': 'application_form', 'label': 'Scholarship Application Form', 'required': True},
        {'type': 'shs_report_card', 'label': 'SHS Report Card (Form 138 or equivalent)', 'required': True},
        {'type': 'certificate_honors', 'label': 'Certificate of Honors or Graduation Ranking', 'required': True},
        {'type': 'good_moral_certificate', 'label': 'Certificate of Good Moral Character (New)', 'required': True, 'condition': 'new'},
        {'type': 'clearance_form', 'label': 'Scholarship End of Term Clearance Form (Continuing)', 'required': True, 'condition': 'continuing'},
        {'type': 'birth_certificate', 'label': 'Photocopy of Birth Certificate', 'required': True},
        {'type': 'id_photos', 'label': '2 pcs. 2x2 ID Photos (New)', 'required': True, 'condition': 'new'}
    ],
    'academic': [
        {'type': 'application_form', 'label': 'Scholarship Application Form', 'required': True},
        {'type': 'transcript_grades', 'label': 'Copy of Grades or Official Transcript of Records (TOR)', 'required': True}
    ],
    'financial_assistance_indigent': [
        {'type': 'application_form', 'label': 'Scholarship Application Form', 'required': True},
        {'type': 'certificate_indigency', 'label': 'Certificate of Indigency (Barangay/DSWD/LGU)', 'required': True},
        {'type': 'shs_report_card', 'label': 'SHS Report Card (Form 138) or Certificate of Completion', 'required': True},
        {'type': 'birth_certificate', 'label': 'Photocopy of Birth Certificate', 'required': True},
        {'type': 'good_moral_certificate', 'label': 'Certificate of Good Moral Character (New)', 'required': True, 'condition': 'new'},
        {'type': 'clearance_form', 'label': 'Scholarship End of Term Clearance Form (Continuing)', 'required': True, 'condition': 'continuing'},
        {'type': 'id_photos', 'label': '2 pcs. 2x2 ID Photos', 'required': True},
        {'type': '4ps_id', 'label': '4Ps ID or DSWD Household Member ID (if applicable)', 'required': False},
        {'type': 'itr', 'label': "Parents'/Guardian's Latest ITR (if applicable)", 'required': False},
        {'type': 'tax_exemption', 'label': 'BIR Tax Exemption Certificate (if applicable)', 'required': False},
        {'type': 'no_income_affidavit', 'label': 'Affidavit of No Income (if applicable)', 'required': False}
    ],
    'financial_assistance_working': [
        {'type': 'application_form', 'label': 'Scholarship Application Form', 'required': True},
        {'type': 'shs_report_card', 'label': 'SHS Report Card (Form 138) / HE: TOR or Latest Grades', 'required': True},
        {'type': 'certificate_employment', 'label': 'Certificate of Employment (with Job Title, Period, Salary, Contact)', 'required': True},
        {'type': 'certificate_residency', 'label': 'Certificate of Residency and Source of Income (if applicable)', 'required': False},
        {'type': 'good_moral_certificate', 'label': 'Certificate of Good Moral Character (New)', 'required': True, 'condition': 'new'},
        {'type': 'clearance_form', 'label': 'Scholarship End of Term Clearance Form (Continuing)', 'required': True, 'condition': 'continuing'},
        {'type': 'id_photos', 'label': '2 pcs. 2x2 ID Photos (New)', 'required': True, 'condition': 'new'}
    ],
    'partnership': [
        {'type': 'application_form', 'label': 'Scholarship Application Form', 'required': True},
        {'type': 'shs_report_card', 'label': 'SHS Report Card (Form 138) / HE: TOR or Latest Grades', 'required': True},
        {'type': 'id_photos', 'label': '2 pcs. 2x2 ID Photos', 'required': True},
        {'type': 'agency_endorsement', 'label': 'Agency/LGU Endorsement Letter', 'required': True},
        {'type': 'dependent_certificate', 'label': 'Certificate of Dependency (for AFP/NBI/PNP)', 'required': False}
    ],
    'promotional': [
        {'type': 'application_form', 'label': 'Scholarship Application Form', 'required': True},
        {'type': 'shs_report_card', 'label': 'SHS Report Card (Form 138) / HE: TOR or Latest Grades', 'required': True},
        {'type': 'good_moral_certificate', 'label': 'Certificate of Good Moral Character (New)', 'required': True, 'condition': 'new'},
        {'type': 'clearance_form', 'label': 'Scholarship End of Term Clearance Form (Continuing)', 'required': True, 'condition': 'continuing'},
        {'type': 'id_photos', 'label': '2 pcs. 2x2 ID Photos', 'required': True}
    ]
}

# Application Workflow Stages (Section 4.0 Procedure)
APPLICATION_STAGES = {
    'draft': {'label': 'Draft', 'order': 0},
    'submitted': {'label': 'Submitted to Admissions', 'order': 1, 'timeline': 'Day 1'},
    'admissions_review': {'label': 'Admissions Review', 'order': 2, 'timeline': 'Day 1'},
    'registrar_verification': {'label': 'Registrar Document Verification', 'order': 3, 'timeline': 'Day 2-3'},
    'registrar_approved': {'label': 'Registrar Approved', 'order': 4},
    'registrar_rejected': {'label': 'Registrar Rejected', 'order': 4},
    'for_interview': {'label': 'For Interview Assessment', 'order': 5, 'timeline': 'Day 3-4'},
    'interview_scheduled': {'label': 'Interview Scheduled', 'order': 6},
    'interview_completed': {'label': 'Interview Completed', 'order': 7},
    'interview_approved': {'label': 'Interview Panel Approved', 'order': 8},
    'interview_rejected': {'label': 'Interview Panel Rejected', 'order': 8},
    'campus_director_review': {'label': 'Campus Director Review', 'order': 9, 'timeline': 'Day 4'},
    'campus_director_approved': {'label': 'Campus Director Approved', 'order': 10},
    'campus_director_rejected': {'label': 'Campus Director Rejected', 'order': 10},
    'contract_preparation': {'label': 'Contract Preparation', 'order': 11, 'timeline': 'Day 5'},
    'awaiting_signature': {'label': 'Awaiting Student Signature', 'order': 12},
    'contract_signed': {'label': 'Contract Signed', 'order': 13},
    'fee_assessment': {'label': 'Fee Assessment by Cashier', 'order': 14},
    'active': {'label': 'Active Scholar', 'order': 15},
    'renewed': {'label': 'Renewed', 'order': 16},
    'terminated': {'label': 'Terminated', 'order': 17},
    'graduated': {'label': 'Graduated', 'order': 18}
}


class User(UserMixin, db.Model):
    """User model for all system users"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    # Roles: student, admissions, registrar, campus_director, coordinator (handles interviews), cashier, admin
    role = db.Column(db.String(30), nullable=False, default='student')
    phone = db.Column(db.String(20))
    address = db.Column(db.String(200))
    is_active = db.Column(db.Boolean, default=True)
    is_verified = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Additional fields for student profile
    student_number = db.Column(db.String(50))
    applicant_type = db.Column(db.String(20))  # new, continuing
    birth_date = db.Column(db.Date)
    barangay = db.Column(db.String(100))
    municipality = db.Column(db.String(100))
    province = db.Column(db.String(100))
    
    # Relationships
    applications = db.relationship('Application', backref='applicant', lazy=True, foreign_keys='Application.student_id')
    documents = db.relationship('Document', backref='owner', lazy=True, foreign_keys='Document.user_id')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"


class Scholarship(db.Model):
    """Scholarship programs based on Section 3.2 policy"""
    __tablename__ = 'scholarships'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    
    # Scholarship Type (merit, academic, financial_assistance_indigent, etc.)
    scholarship_type = db.Column(db.String(50), nullable=False)
    
    # Coverage configuration (stored as JSON)
    coverage_levels = db.Column(db.Text)  # JSON of available coverage percentages
    custom_percentage = db.Column(db.Float)  # For MOU/MOA based or custom grants
    
    currency = db.Column(db.String(10), default='PHP')
    slots = db.Column(db.Integer, default=10)
    slots_filled = db.Column(db.Integer, default=0)
    
    # Eligibility criteria based on policy
    eligibility_criteria = db.Column(db.Text)  # JSON with specific requirements
    min_gpa = db.Column(db.Float, default=0.0)  # For academic scholarships
    max_gpa = db.Column(db.Float)  # Maximum allowable GPA (for grade maintenance)
    no_failing_grades = db.Column(db.Boolean, default=True)
    
    # Financial criteria (for working students/indigent)
    max_monthly_income = db.Column(db.Float)
    min_monthly_income = db.Column(db.Float)
    
    # Required documents (JSON array of document types)
    required_documents = db.Column(db.Text)
    
    # Scholar duties configuration
    student_assistance_hours = db.Column(db.Integer, default=50)  # Hours per term
    duties_description = db.Column(db.Text)
    
    # Maximum residency
    max_residency_years = db.Column(db.Integer)
    max_residency_terms = db.Column(db.Integer)
    
    # Status and dates
    is_active = db.Column(db.Boolean, default=True)
    application_start = db.Column(db.DateTime)
    application_end = db.Column(db.DateTime)
    academic_year = db.Column(db.String(20))
    semester = db.Column(db.String(20))
    
    # Renewal settings
    renewable = db.Column(db.Boolean, default=True)
    renewal_min_gpa = db.Column(db.Float, default=0.0)
    renewal_conditions = db.Column(db.Text)
    requires_term_revalidation = db.Column(db.Boolean, default=True)
    
    # Interview requirement
    requires_interview = db.Column(db.Boolean, default=True)
    
    # For partnership scholarships
    partner_agency = db.Column(db.String(100))  # AFP, NBI, PNP, LGU name
    mou_moa_reference = db.Column(db.String(100))
    
    # For promotional scholarships
    promotional_period_start = db.Column(db.DateTime)
    promotional_period_end = db.Column(db.DateTime)
    requires_finance_approval = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    # Relationships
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


class Application(db.Model):
    """Scholarship applications following Section 4.0 Procedure"""
    __tablename__ = 'applications'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    scholarship_id = db.Column(db.Integer, db.ForeignKey('scholarships.id'), nullable=False)
    
    # Application reference number
    reference_number = db.Column(db.String(50), unique=True)
    
    # Applicant type
    applicant_type = db.Column(db.String(20), default='new')  # new, continuing
    
    # Academic data
    gpa = db.Column(db.Float)
    lowest_grade = db.Column(db.Float)  # For checking no failing grades
    school_name = db.Column(db.String(100))
    course = db.Column(db.String(100))
    year_level = db.Column(db.String(20))
    honors_status = db.Column(db.String(50))  # highest_honors, high_honors, etc.
    
    # Financial data
    monthly_income = db.Column(db.Float)  # For working students
    family_income = db.Column(db.Float)  # Annual family income
    is_indigent = db.Column(db.Boolean, default=False)
    is_working_student = db.Column(db.Boolean, default=False)
    
    # Employment info (for working students)
    job_title = db.Column(db.String(100))
    employer_name = db.Column(db.String(100))
    employment_start_date = db.Column(db.Date)
    
    # Partnership info
    agency_affiliation = db.Column(db.String(50))  # AFP, NBI, PNP, LGU
    is_dependent = db.Column(db.Boolean, default=False)
    
    # Coverage level awarded
    coverage_level = db.Column(db.String(50))  # level_1, level_2, highest_honors, etc.
    coverage_percentage = db.Column(db.Float)  # Actual percentage awarded
    
    # Additional information
    essay = db.Column(db.Text)
    special_circumstances = db.Column(db.Text)
    
    # Workflow status (based on Section 4.0 Procedure)
    status = db.Column(db.String(50), default='draft')
    current_stage = db.Column(db.String(50), default='draft')
    
    # OCR data
    ocr_extracted_data = db.Column(db.Text)
    ocr_verified = db.Column(db.Boolean, default=False)
    
    # Stage 1: Admissions Review
    admissions_reviewer_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    admissions_review_date = db.Column(db.DateTime)
    admissions_notes = db.Column(db.Text)
    admissions_complete = db.Column(db.Boolean, default=False)
    
    # Stage 2: Registrar Verification (Day 2-3)
    registrar_reviewer_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    registrar_review_date = db.Column(db.DateTime)
    registrar_notes = db.Column(db.Text)
    registrar_approved = db.Column(db.Boolean)
    endorsement_form_signed_registrar = db.Column(db.Boolean, default=False)
    
    # Stage 3: Interview Panel Assessment (Day 3-4)
    interview_panel_notes = db.Column(db.Text)
    interview_panel_approved = db.Column(db.Boolean)
    interview_assessment_form = db.Column(db.Text)  # JSON form data
    endorsement_form_signed_panel = db.Column(db.Boolean, default=False)
    
    # Stage 4: Campus Director Approval (Day 4)
    campus_director_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    campus_director_review_date = db.Column(db.DateTime)
    campus_director_notes = db.Column(db.Text)
    campus_director_approved = db.Column(db.Boolean)
    endorsement_form_signed_director = db.Column(db.Boolean, default=False)
    
    # Stage 5: Coordinator Contract Preparation (Day 5)
    coordinator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    contract_prepared_date = db.Column(db.DateTime)
    terms_discussed = db.Column(db.Boolean, default=False)
    
    # E-signature
    signature_data = db.Column(db.Text)
    signed_at = db.Column(db.DateTime)
    agreement_accepted = db.Column(db.Boolean, default=False)
    
    # Stage 6: Cashier Fee Assessment
    cashier_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    fee_assessment_date = db.Column(db.DateTime)
    fee_assessment_amount = db.Column(db.Float)  # Amount to be paid
    cor_issued = db.Column(db.Boolean, default=False)  # Certificate of Registration
    
    # Legacy review fields
    reviewed_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    review_notes = db.Column(db.Text)
    review_date = db.Column(db.DateTime)
    
    # Important dates
    submitted_at = db.Column(db.DateTime)
    approved_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    documents = db.relationship('Document', backref='application', lazy=True)
    interviews = db.relationship('Interview', backref='application', lazy=True)
    compliance_records = db.relationship('ComplianceRecord', backref='application', lazy=True)
    workflow_history = db.relationship('WorkflowHistory', backref='application', lazy=True)
    
    reviewer = db.relationship('User', foreign_keys=[reviewed_by])
    admissions_reviewer = db.relationship('User', foreign_keys=[admissions_reviewer_id])
    registrar_reviewer = db.relationship('User', foreign_keys=[registrar_reviewer_id])
    campus_director = db.relationship('User', foreign_keys=[campus_director_id])
    coordinator = db.relationship('User', foreign_keys=[coordinator_id])
    cashier = db.relationship('User', foreign_keys=[cashier_id])
    
    @property
    def status_label(self):
        return APPLICATION_STAGES.get(self.status, {}).get('label', self.status)
    
    def generate_reference_number(self):
        """Generate unique reference number"""
        import uuid
        year = datetime.utcnow().strftime('%Y')
        unique = str(uuid.uuid4().hex)[:8].upper()
        self.reference_number = f"SAMS-{year}-{unique}"
        return self.reference_number


class WorkflowHistory(db.Model):
    """Track workflow stage changes"""
    __tablename__ = 'workflow_history'
    
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey('applications.id'), nullable=False)
    
    from_stage = db.Column(db.String(50))
    to_stage = db.Column(db.String(50), nullable=False)
    action = db.Column(db.String(100))
    notes = db.Column(db.Text)
    
    performed_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    performed_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    performer = db.relationship('User', foreign_keys=[performed_by])


class Document(db.Model):
    """Documents uploaded by students - tracks required documents per policy"""
    __tablename__ = 'documents'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    application_id = db.Column(db.Integer, db.ForeignKey('applications.id'))
    
    # Document type based on policy requirements
    document_type = db.Column(db.String(50), nullable=False)
    document_label = db.Column(db.String(200))  # Human-readable label
    
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255))
    file_path = db.Column(db.String(500), nullable=False)
    file_size = db.Column(db.Integer)
    mime_type = db.Column(db.String(100))
    
    # OCR extraction
    ocr_text = db.Column(db.Text)
    ocr_extracted_fields = db.Column(db.Text)
    ocr_processed = db.Column(db.Boolean, default=False)
    ocr_confidence = db.Column(db.Float)
    
    # Verification by Registrar (Stage 2)
    is_verified = db.Column(db.Boolean, default=False)
    is_authentic = db.Column(db.Boolean)  # Authenticity confirmation
    verified_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    verification_notes = db.Column(db.Text)
    verified_at = db.Column(db.DateTime)
    
    # Document completeness
    is_complete = db.Column(db.Boolean, default=False)
    completeness_notes = db.Column(db.Text)
    
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    verifier = db.relationship('User', foreign_keys=[verified_by])


class Interview(db.Model):
    """Interview schedules for Scholarship Assessment Interview Panel (Stage 3)"""
    __tablename__ = 'interviews'
    
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey('applications.id'), nullable=False)
    
    scheduled_date = db.Column(db.DateTime, nullable=False)
    scheduled_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    location = db.Column(db.String(200))
    meeting_link = db.Column(db.String(500))
    
    # Status
    status = db.Column(db.String(20), default='scheduled')
    student_confirmed = db.Column(db.Boolean, default=False)
    confirmed_at = db.Column(db.DateTime)
    
    # Interview Panel Assessment (based on policy Section 4.0 Step 11-12)
    # Validates information against submitted documents
    interview_score = db.Column(db.Float)
    interview_notes = db.Column(db.Text)
    
    # Assessment form fields (Scholarship Assessment Interview Form)
    document_validation_passed = db.Column(db.Boolean)
    information_consistent = db.Column(db.Boolean)  # Documents match applicant responses
    eligibility_confirmed = db.Column(db.Boolean)
    criteria_alignment_notes = db.Column(db.Text)  # Alignment with scholarship criteria
    
    # Panel recommendation
    panel_recommendation = db.Column(db.String(20))  # approve, reject
    recommendation_notes = db.Column(db.Text)
    
    interviewer_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    completed_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    scheduler = db.relationship('User', foreign_keys=[scheduled_by])
    interviewer = db.relationship('User', foreign_keys=[interviewer_id])


class ComplianceRecord(db.Model):
    """Compliance monitoring records - Scholar duties per policy Section 3.2"""
    __tablename__ = 'compliance_records'
    
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey('applications.id'), nullable=False)
    
    period = db.Column(db.String(50))  # e.g., "2024-2025 1st Semester"
    record_type = db.Column(db.String(30))  # grades, assistance_hours, conduct, clearance
    
    # Grades compliance (maintain specific grade requirements)
    current_gpa = db.Column(db.Float)
    required_gpa = db.Column(db.Float)
    gpa_met = db.Column(db.Boolean)
    has_failing_grades = db.Column(db.Boolean, default=False)
    lowest_grade = db.Column(db.Float)
    
    # Student Assistance Work compliance (50 hours per term)
    assistance_hours_required = db.Column(db.Integer, default=50)
    assistance_hours_completed = db.Column(db.Float, default=0)
    assistance_hours_met = db.Column(db.Boolean)
    assigned_tasks = db.Column(db.Text)  # JSON array of assigned tasks
    
    # Document submission compliance
    documents_submitted = db.Column(db.Boolean, default=False)
    submission_deadline = db.Column(db.DateTime)
    submitted_at = db.Column(db.DateTime)
    clearance_form_submitted = db.Column(db.Boolean, default=False)  # End of term clearance
    
    # Disciplinary/Behavioral compliance
    behavioral_clearance = db.Column(db.Boolean)
    behavioral_notes = db.Column(db.Text)
    
    # Status
    status = db.Column(db.String(20), default='pending')  # pending, compliant, warning, violation
    notes = db.Column(db.Text)
    
    # For scholarship committee review
    requires_committee_review = db.Column(db.Boolean, default=False)
    committee_review_reason = db.Column(db.String(50))  # non_compliant, contract_violation, status_change
    committee_decision = db.Column(db.String(50))  # renew, upgrade, cancel, continue
    committee_notes = db.Column(db.Text)
    
    reviewed_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    reviewed_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    reviewer = db.relationship('User', foreign_keys=[reviewed_by])


class StudentAssistanceLog(db.Model):
    """Track student assistance work hours"""
    __tablename__ = 'student_assistance_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey('applications.id'), nullable=False)
    
    date = db.Column(db.Date, nullable=False)
    hours_worked = db.Column(db.Float, nullable=False)
    task_description = db.Column(db.Text, nullable=False)
    supervisor_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    verified = db.Column(db.Boolean, default=False)
    verified_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    verified_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    application = db.relationship('Application', backref='assistance_logs')
    supervisor = db.relationship('User', foreign_keys=[supervisor_id])
    verifier = db.relationship('User', foreign_keys=[verified_by])


class EndorsementForm(db.Model):
    """Track Scholarship Endorsement Form signatures"""
    __tablename__ = 'endorsement_forms'
    
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey('applications.id'), nullable=False)
    
    # Registrar endorsement
    registrar_signed = db.Column(db.Boolean, default=False)
    registrar_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    registrar_signed_at = db.Column(db.DateTime)
    
    # Interview Panel endorsement
    panel_signed = db.Column(db.Boolean, default=False)
    panel_member_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    panel_signed_at = db.Column(db.DateTime)
    
    # Campus Director endorsement
    director_signed = db.Column(db.Boolean, default=False)
    director_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    director_signed_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    application = db.relationship('Application', backref='endorsement_form', uselist=False)
    registrar = db.relationship('User', foreign_keys=[registrar_id])
    panel_member = db.relationship('User', foreign_keys=[panel_member_id])
    director = db.relationship('User', foreign_keys=[director_id])


class ScholarshipContract(db.Model):
    """Scholarship Contract prepared by Coordinator"""
    __tablename__ = 'scholarship_contracts'
    
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey('applications.id'), nullable=False)
    
    contract_number = db.Column(db.String(50), unique=True)
    
    # Terms and conditions
    coverage_percentage = db.Column(db.Float, nullable=False)
    coverage_description = db.Column(db.Text)
    
    # Scholar duties
    assistance_hours_per_term = db.Column(db.Integer, default=50)
    grade_requirements = db.Column(db.Text)  # JSON with GPA requirements
    other_duties = db.Column(db.Text)
    
    # Residency
    max_residency_description = db.Column(db.Text)
    effective_date = db.Column(db.Date)
    expiry_date = db.Column(db.Date)
    
    # Signatures
    student_signature = db.Column(db.Text)  # Base64
    student_signed_at = db.Column(db.DateTime)
    
    coordinator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    coordinator_signature = db.Column(db.Text)
    coordinator_signed_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    application = db.relationship('Application', backref='contract', uselist=False)
    coordinator = db.relationship('User', foreign_keys=[coordinator_id])


class Notification(db.Model):
    """System notifications for users"""
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    notification_type = db.Column(db.String(30))  # info, success, warning, error
    link = db.Column(db.String(500))  # Optional link to related page
    
    is_read = db.Column(db.Boolean, default=False)
    read_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='notifications')


class ActivityLog(db.Model):
    """System activity logs for auditing"""
    __tablename__ = 'activity_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    action = db.Column(db.String(100), nullable=False)
    entity_type = db.Column(db.String(50))  # user, application, scholarship, etc.
    entity_id = db.Column(db.Integer)
    details = db.Column(db.Text)  # JSON with additional details
    
    ip_address = db.Column(db.String(50))
    user_agent = db.Column(db.String(500))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='activity_logs')


class SystemSetting(db.Model):
    """System configuration settings"""
    __tablename__ = 'system_settings'
    
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    value = db.Column(db.Text)
    description = db.Column(db.String(500))
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    updated_by = db.Column(db.Integer, db.ForeignKey('users.id'))
