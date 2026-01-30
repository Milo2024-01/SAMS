"""
Scholarship Application Management System (SAMS)
Main Flask Application
Based on Section 3.2 Scholarship Types, Eligibility, Coverage and Requirements
and Section 4.0 Procedure and Responsibilities
"""
import os
import json
import uuid
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_from_directory
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename

from models import (
    db, User, Scholarship, Application, Document, Interview, 
    ComplianceRecord, Notification, ActivityLog, SystemSetting,
    WorkflowHistory, StudentAssistanceLog, EndorsementForm, ScholarshipContract,
    SCHOLARSHIP_TYPES, COVERAGE_LEVELS, REQUIRED_DOCUMENTS, APPLICATION_STAGES
)

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///sams.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf', 'doc', 'docx'}

# Initialize extensions
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Helper functions
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def role_required(*roles):
    """Decorator to restrict access based on user role"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            if current_user.role not in roles:
                flash('You do not have permission to access this page.', 'error')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def log_activity(action, entity_type=None, entity_id=None, details=None):
    """Log user activity"""
    log = ActivityLog(
        user_id=current_user.id if current_user.is_authenticated else None,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=json.dumps(details) if details else None,
        ip_address=request.remote_addr,
        user_agent=request.user_agent.string[:500] if request.user_agent.string else None
    )
    db.session.add(log)
    db.session.commit()

def create_notification(user_id, title, message, notification_type='info', link=None):
    """Create a notification for a user"""
    notification = Notification(
        user_id=user_id,
        title=title,
        message=message,
        notification_type=notification_type,
        link=link
    )
    db.session.add(notification)
    db.session.commit()

def log_workflow_change(application, from_stage, to_stage, action, notes=None):
    """Log workflow stage changes"""
    history = WorkflowHistory(
        application_id=application.id,
        from_stage=from_stage,
        to_stage=to_stage,
        action=action,
        notes=notes,
        performed_by=current_user.id if current_user.is_authenticated else None
    )
    db.session.add(history)

def get_required_documents(scholarship_type, applicant_type='new'):
    """Get required documents based on scholarship type and applicant status"""
    # Handle partnership types
    base_type = scholarship_type
    if scholarship_type.startswith('partnership_'):
        base_type = 'partnership'
    
    docs = REQUIRED_DOCUMENTS.get(base_type, [])
    
    # Filter based on applicant type (new/continuing)
    filtered_docs = []
    for doc in docs:
        condition = doc.get('condition')
        if condition is None:
            filtered_docs.append(doc)
        elif condition == applicant_type:
            filtered_docs.append(doc)
    
    return filtered_docs

def determine_coverage_level(scholarship, application):
    """Determine coverage level based on scholarship type and applicant data"""
    scholarship_type = scholarship.scholarship_type
    levels = COVERAGE_LEVELS.get(scholarship_type, {})
    
    if scholarship_type == 'merit':
        if application.honors_status == 'highest_honors':
            return 'highest_honors', 100
        elif application.honors_status == 'high_honors':
            return 'high_honors', 50
    
    elif scholarship_type == 'academic':
        if application.gpa and application.lowest_grade:
            if application.gpa <= 1.25 and application.lowest_grade <= 1.50:
                return 'level_1', 100
            elif application.gpa <= 1.50 and application.lowest_grade <= 1.75:
                return 'level_2', 50
            elif application.gpa <= 1.75 and application.lowest_grade <= 2.00:
                return 'level_3', 20
    
    elif scholarship_type == 'financial_assistance_indigent':
        return 'standard', 50
    
    elif scholarship_type == 'financial_assistance_working':
        if application.monthly_income:
            if application.monthly_income <= 17500:
                return 'level_1', 50
            elif 20000 <= application.monthly_income <= 22499:
                return 'level_2', 40
            elif 22500 <= application.monthly_income <= 25000:
                return 'level_3', 30
    
    elif scholarship_type == 'partnership_lgu':
        return 'standard', 50
    
    elif scholarship_type in ['partnership_afp', 'partnership_nbi', 'partnership_pnp']:
        # MOU/MOA based - return custom percentage if set
        if scholarship.custom_percentage:
            return 'mou_based', scholarship.custom_percentage
        return 'mou_based', None
    
    elif scholarship_type == 'promotional':
        if scholarship.custom_percentage:
            return 'campaign_based', scholarship.custom_percentage
        return 'campaign_based', None
    
    return None, None

def simulate_ocr(document_type):
    """Simulate OCR extraction based on document type"""
    ocr_data = {
        'id': {
            'full_name': 'Juan Dela Cruz',
            'date_of_birth': '2000-01-15',
            'address': '123 Main St, Manila, Philippines'
        },
        'grades': {
            'student_name': 'Juan Dela Cruz',
            'school_name': 'University of the Philippines',
            'gpa': '1.50',
            'semester': '1st Semester 2024-2025',
            'course': 'BS Computer Science',
            'year_level': '3rd Year'
        },
        'income_cert': {
            'family_name': 'Dela Cruz',
            'annual_income': '250000',
            'household_size': '5'
        }
    }
    return ocr_data.get(document_type, {})

# ==================== PUBLIC ROUTES ====================

@app.route('/')
def index():
    """Landing page"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    # Get active scholarships for display
    scholarships = Scholarship.query.filter_by(is_active=True).limit(6).all()
    return render_template('index.html', scholarships=scholarships)

# ==================== AUTHENTICATION ROUTES ====================

@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        phone = request.form.get('phone')
        
        # Validation
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'error')
            return redirect(url_for('register'))
        
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return redirect(url_for('register'))
        
        if len(password) < 8:
            flash('Password must be at least 8 characters.', 'error')
            return redirect(url_for('register'))
        
        # Create user
        user = User(
            email=email,
            first_name=first_name,
            last_name=last_name,
            phone=phone,
            role='student',
            is_verified=True  # Auto-verify for demo; implement email verification in production
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        log_activity('user_registered', 'user', user.id, {'email': email})
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('auth/register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        remember = request.form.get('remember') == 'on'
        
        user = User.query.filter_by(email=email).first()
        
        if user and user.check_password(password):
            if not user.is_active:
                flash('Your account has been deactivated.', 'error')
                return redirect(url_for('login'))
            
            login_user(user, remember=remember)
            log_activity('user_login', 'user', user.id)
            
            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            return redirect(url_for('dashboard'))
        
        flash('Invalid email or password.', 'error')
    
    return render_template('auth/login.html')

@app.route('/logout')
@login_required
def logout():
    """User logout"""
    log_activity('user_logout', 'user', current_user.id)
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

# ==================== DASHBOARD ROUTES ====================

@app.route('/dashboard')
@login_required
def dashboard():
    """Main dashboard - redirects based on role"""
    role_routes = {
        'admin': 'admin_dashboard',
        'coordinator': 'coordinator_dashboard',
        'admissions': 'admissions_dashboard',
        'registrar': 'registrar_dashboard',
        'campus_director': 'campus_director_dashboard',
        'cashier': 'cashier_dashboard',
        'student': 'student_dashboard'
    }
    route = role_routes.get(current_user.role, 'student_dashboard')
    return redirect(url_for(route))

# ==================== STUDENT ROUTES ====================

@app.route('/student/dashboard')
@login_required
@role_required('student')
def student_dashboard():
    """Student dashboard"""
    applications = Application.query.filter_by(student_id=current_user.id).all()
    available_scholarships = Scholarship.query.filter_by(is_active=True).all()
    notifications = Notification.query.filter_by(user_id=current_user.id, is_read=False).order_by(Notification.created_at.desc()).limit(5).all()
    
    # Get upcoming interviews
    upcoming_interviews = Interview.query.join(Application).filter(
        Application.student_id == current_user.id,
        Interview.status.in_(['scheduled', 'confirmed']),
        Interview.scheduled_date >= datetime.utcnow()
    ).all()
    
    return render_template('student/dashboard.html',
        applications=applications,
        available_scholarships=available_scholarships,
        notifications=notifications,
        upcoming_interviews=upcoming_interviews
    )

@app.route('/student/scholarships')
@login_required
@role_required('student')
def student_scholarships():
    """Browse available scholarships"""
    scholarships = Scholarship.query.filter_by(is_active=True).all()
    return render_template('student/scholarships.html', 
        scholarships=scholarships,
        scholarship_types=SCHOLARSHIP_TYPES,
        coverage_levels=COVERAGE_LEVELS
    )

@app.route('/student/apply/<int:scholarship_id>', methods=['GET', 'POST'])
@login_required
@role_required('student')
def student_apply(scholarship_id):
    """Apply for a scholarship - Step 1-4 of Section 4.0 Procedure"""
    scholarship = Scholarship.query.get_or_404(scholarship_id)
    
    # Check if already applied
    existing = Application.query.filter_by(
        student_id=current_user.id, 
        scholarship_id=scholarship_id
    ).first()
    
    if existing:
        flash('You have already applied for this scholarship.', 'warning')
        return redirect(url_for('student_application_detail', application_id=existing.id))
    
    # Get required documents for this scholarship type
    applicant_type = request.form.get('applicant_type', 'new')
    required_docs = get_required_documents(scholarship.scholarship_type, applicant_type)
    
    if request.method == 'POST':
        # Create application with reference number
        application = Application(
            student_id=current_user.id,
            scholarship_id=scholarship_id,
            applicant_type=request.form.get('applicant_type', 'new'),
            gpa=request.form.get('gpa', type=float),
            lowest_grade=request.form.get('lowest_grade', type=float),
            school_name=request.form.get('school_name'),
            course=request.form.get('course'),
            year_level=request.form.get('year_level'),
            honors_status=request.form.get('honors_status'),
            monthly_income=request.form.get('monthly_income', type=float),
            family_income=request.form.get('family_income', type=float),
            is_indigent=request.form.get('is_indigent') == 'on',
            is_working_student=request.form.get('is_working_student') == 'on',
            job_title=request.form.get('job_title'),
            employer_name=request.form.get('employer_name'),
            agency_affiliation=request.form.get('agency_affiliation'),
            is_dependent=request.form.get('is_dependent') == 'on',
            essay=request.form.get('essay'),
            special_circumstances=request.form.get('special_circumstances'),
            status='draft',
            current_stage='draft'
        )
        
        application.generate_reference_number()
        
        # Determine coverage level
        coverage_level, coverage_percentage = determine_coverage_level(scholarship, application)
        application.coverage_level = coverage_level
        application.coverage_percentage = coverage_percentage
        
        db.session.add(application)
        db.session.commit()
        
        log_activity('application_created', 'application', application.id)
        
        flash('Application draft saved. Please upload required documents.', 'success')
        return redirect(url_for('student_upload_documents', application_id=application.id))
    
    return render_template('student/apply.html', 
        scholarship=scholarship,
        scholarship_types=SCHOLARSHIP_TYPES,
        coverage_levels=COVERAGE_LEVELS.get(scholarship.scholarship_type, {}),
        required_documents=required_docs
    )

@app.route('/student/application/<int:application_id>/upload', methods=['GET', 'POST'])
@login_required
@role_required('student')
def student_upload_documents(application_id):
    """Upload documents for an application - based on policy required documents"""
    application = Application.query.get_or_404(application_id)
    
    if application.student_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('student_dashboard'))
    
    # Get required documents for this scholarship type
    required_docs = get_required_documents(
        application.scholarship.scholarship_type, 
        application.applicant_type
    )
    
    if request.method == 'POST':
        document_type = request.form.get('document_type')
        document_label = request.form.get('document_label', '')
        file = request.files.get('document')
        
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            unique_filename = f"{uuid.uuid4()}_{filename}"
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
            file.save(file_path)
            
            # Simulate OCR extraction
            ocr_data = simulate_ocr(document_type)
            
            document = Document(
                user_id=current_user.id,
                application_id=application_id,
                document_type=document_type,
                document_label=document_label,
                filename=unique_filename,
                original_filename=filename,
                file_path=file_path,
                file_size=os.path.getsize(file_path),
                mime_type=file.content_type,
                ocr_processed=True,
                ocr_extracted_fields=json.dumps(ocr_data),
                ocr_confidence=0.95
            )
            
            db.session.add(document)
            db.session.commit()
            
            log_activity('document_uploaded', 'document', document.id)
            
            flash(f'Document uploaded successfully. OCR data extracted.', 'success')
            return redirect(url_for('student_upload_documents', application_id=application_id))
        else:
            flash('Invalid file type.', 'error')
    
    documents = Document.query.filter_by(application_id=application_id).all()
    uploaded_types = [d.document_type for d in documents]
    
    # Check which required documents are still missing
    missing_docs = [d for d in required_docs if d['type'] not in uploaded_types and d['required']]
    
    return render_template('student/upload_documents.html', 
        application=application, 
        documents=documents,
        required_documents=required_docs,
        missing_documents=missing_docs,
        uploaded_types=uploaded_types
    )

@app.route('/student/application/<int:application_id>/review-ocr', methods=['GET', 'POST'])
@login_required
@role_required('student')
def student_review_ocr(application_id):
    """Review and confirm OCR-extracted data"""
    application = Application.query.get_or_404(application_id)
    
    if application.student_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('student_dashboard'))
    
    documents = Document.query.filter_by(application_id=application_id).all()
    
    # Collect all OCR data
    ocr_data = {}
    for doc in documents:
        if doc.ocr_extracted_fields:
            ocr_data[doc.document_type] = json.loads(doc.ocr_extracted_fields)
    
    if request.method == 'POST':
        # Update application with confirmed OCR data
        if request.form.get('gpa'):
            application.gpa = float(request.form.get('gpa'))
        if request.form.get('school_name'):
            application.school_name = request.form.get('school_name')
        if request.form.get('course'):
            application.course = request.form.get('course')
        if request.form.get('year_level'):
            application.year_level = request.form.get('year_level')
        if request.form.get('family_income'):
            application.family_income = float(request.form.get('family_income'))
        
        application.ocr_verified = True
        application.ocr_extracted_data = json.dumps(ocr_data)
        
        db.session.commit()
        
        flash('OCR data confirmed.', 'success')
        return redirect(url_for('student_application_detail', application_id=application_id))
    
    return render_template('student/review_ocr.html', 
        application=application, 
        ocr_data=ocr_data,
        documents=documents
    )

@app.route('/student/application/<int:application_id>')
@login_required
@role_required('student')
def student_application_detail(application_id):
    """View application details"""
    application = Application.query.get_or_404(application_id)
    
    if application.student_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('student_dashboard'))
    
    return render_template('student/application_detail.html', application=application)

@app.route('/student/application/<int:application_id>/submit', methods=['POST'])
@login_required
@role_required('student')
def student_submit_application(application_id):
    """Submit application for review - Step 3 of Section 4.0 Procedure"""
    application = Application.query.get_or_404(application_id)
    
    if application.student_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('student_dashboard'))
    
    if application.status not in ['draft']:
        flash('Application has already been submitted.', 'warning')
        return redirect(url_for('student_application_detail', application_id=application_id))
    
    # Check if all required documents are uploaded
    required_docs = get_required_documents(
        application.scholarship.scholarship_type,
        application.applicant_type
    )
    documents = Document.query.filter_by(application_id=application_id).all()
    uploaded_types = [d.document_type for d in documents]
    
    missing_required = [d for d in required_docs if d['required'] and d['type'] not in uploaded_types]
    
    if missing_required:
        missing_labels = [d['label'] for d in missing_required]
        flash(f'Please upload all required documents: {", ".join(missing_labels)}', 'error')
        return redirect(url_for('student_upload_documents', application_id=application_id))
    
    # Update status - submitted to Admissions (Step 3)
    old_status = application.status
    application.status = 'submitted'
    application.current_stage = 'submitted'
    application.submitted_at = datetime.utcnow()
    
    # Log workflow change
    log_workflow_change(application, old_status, 'submitted', 'Application submitted by student')
    
    db.session.commit()
    
    log_activity('application_submitted', 'application', application.id)
    
    # Notify Admissions staff (Step 5-7)
    admissions_staff = User.query.filter_by(role='admissions', is_active=True).all()
    for staff in admissions_staff:
        create_notification(
            staff.id,
            'New Application Submitted',
            f'{current_user.full_name} submitted an application for {application.scholarship.name} (Ref: {application.reference_number})',
            'info',
            url_for('admissions_review_application', application_id=application.id)
        )
    
    flash('Application submitted successfully! It will be reviewed by Admissions.', 'success')
    return redirect(url_for('student_application_detail', application_id=application_id))

@app.route('/student/interview/<int:interview_id>/confirm', methods=['POST'])
@login_required
@role_required('student')
def student_confirm_interview(interview_id):
    """Confirm interview attendance"""
    interview = Interview.query.get_or_404(interview_id)
    
    if interview.application.student_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('student_dashboard'))
    
    interview.student_confirmed = True
    interview.confirmed_at = datetime.utcnow()
    interview.status = 'confirmed'
    
    db.session.commit()
    
    log_activity('interview_confirmed', 'interview', interview.id)
    
    flash('Interview confirmed!', 'success')
    return redirect(url_for('student_dashboard'))

@app.route('/student/application/<int:application_id>/sign', methods=['GET', 'POST'])
@login_required
@role_required('student')
def student_sign_agreement(application_id):
    """Sign scholarship agreement"""
    application = Application.query.get_or_404(application_id)
    
    if application.student_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('student_dashboard'))
    
    if application.status != 'approved':
        flash('Application must be approved before signing.', 'warning')
        return redirect(url_for('student_application_detail', application_id=application_id))
    
    if request.method == 'POST':
        signature_data = request.form.get('signature_data')
        
        if not signature_data:
            flash('Please provide your signature.', 'error')
            return redirect(url_for('student_sign_agreement', application_id=application_id))
        
        application.signature_data = signature_data
        application.signed_at = datetime.utcnow()
        application.agreement_accepted = True
        application.status = 'active'
        
        # Update scholarship slots
        application.scholarship.slots_filled += 1
        
        db.session.commit()
        
        log_activity('agreement_signed', 'application', application.id)
        
        flash('Agreement signed! You are now an active scholar.', 'success')
        return redirect(url_for('student_application_detail', application_id=application_id))
    
    return render_template('student/sign_agreement.html', application=application)

@app.route('/student/compliance')
@login_required
@role_required('student')
def student_compliance():
    """View compliance requirements"""
    active_applications = Application.query.filter_by(
        student_id=current_user.id,
        status='active'
    ).all()
    
    compliance_records = ComplianceRecord.query.join(Application).filter(
        Application.student_id == current_user.id
    ).order_by(ComplianceRecord.created_at.desc()).all()
    
    return render_template('student/compliance.html',
        active_applications=active_applications,
        compliance_records=compliance_records
    )

# ==================== COORDINATOR ROUTES ====================

@app.route('/coordinator/dashboard')
@login_required
@role_required('coordinator')
def coordinator_dashboard():
    """Coordinator dashboard"""
    pending_applications = Application.query.filter_by(status='submitted').count()
    for_interview = Application.query.filter_by(status='for_interview').count()
    approved_this_month = Application.query.filter(
        Application.status == 'approved',
        Application.approved_at >= datetime.utcnow().replace(day=1)
    ).count()
    
    recent_applications = Application.query.filter(
        Application.status.in_(['submitted', 'under_review'])
    ).order_by(Application.submitted_at.desc()).limit(10).all()
    
    upcoming_interviews = Interview.query.filter(
        Interview.status.in_(['scheduled', 'confirmed']),
        Interview.scheduled_date >= datetime.utcnow()
    ).order_by(Interview.scheduled_date).limit(5).all()
    
    return render_template('coordinator/dashboard.html',
        pending_applications=pending_applications,
        for_interview=for_interview,
        approved_this_month=approved_this_month,
        recent_applications=recent_applications,
        upcoming_interviews=upcoming_interviews
    )

@app.route('/coordinator/applications')
@login_required
@role_required('coordinator')
def coordinator_applications():
    """List all applications"""
    status_filter = request.args.get('status', 'all')
    
    query = Application.query
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    applications = query.order_by(Application.submitted_at.desc()).all()
    
    return render_template('coordinator/applications.html', 
        applications=applications,
        status_filter=status_filter
    )

@app.route('/coordinator/application/<int:application_id>')
@login_required
@role_required('coordinator')
def coordinator_review_application(application_id):
    """Review application details"""
    application = Application.query.get_or_404(application_id)
    documents = Document.query.filter_by(application_id=application_id).all()
    
    return render_template('coordinator/review_application.html',
        application=application,
        documents=documents
    )

@app.route('/coordinator/application/<int:application_id>/verify-document/<int:document_id>', methods=['POST'])
@login_required
@role_required('coordinator')
def coordinator_verify_document(application_id, document_id):
    """Verify a document"""
    document = Document.query.get_or_404(document_id)
    
    document.is_verified = True
    document.verified_by = current_user.id
    document.verified_at = datetime.utcnow()
    document.verification_notes = request.form.get('notes')
    
    db.session.commit()
    
    log_activity('document_verified', 'document', document.id)
    
    flash('Document verified.', 'success')
    return redirect(url_for('coordinator_review_application', application_id=application_id))

@app.route('/coordinator/application/<int:application_id>/decision', methods=['POST'])
@login_required
@role_required('coordinator')
def coordinator_application_decision(application_id):
    """Make decision on application"""
    application = Application.query.get_or_404(application_id)
    decision = request.form.get('decision')
    notes = request.form.get('notes')
    
    application.reviewed_by = current_user.id
    application.review_notes = notes
    application.review_date = datetime.utcnow()
    
    if decision == 'approve':
        application.status = 'approved'
        application.approved_at = datetime.utcnow()
        notification_msg = f'Congratulations! Your application for {application.scholarship.name} has been approved.'
        notification_type = 'success'
    elif decision == 'reject':
        application.status = 'rejected'
        notification_msg = f'Your application for {application.scholarship.name} has been rejected.'
        notification_type = 'error'
    elif decision == 'interview':
        application.status = 'for_interview'
        notification_msg = f'You have been scheduled for an interview for {application.scholarship.name}.'
        notification_type = 'info'
    else:
        application.status = 'under_review'
        notification_msg = f'Your application for {application.scholarship.name} is under review.'
        notification_type = 'info'
    
    db.session.commit()
    
    # Notify student
    create_notification(
        application.student_id,
        'Application Status Update',
        notification_msg,
        notification_type,
        url_for('student_application_detail', application_id=application.id)
    )
    
    log_activity('application_decision', 'application', application.id, {'decision': decision})
    
    flash(f'Application {decision}d successfully.', 'success')
    return redirect(url_for('coordinator_applications'))

@app.route('/coordinator/application/<int:application_id>/schedule-interview', methods=['GET', 'POST'])
@login_required
@role_required('coordinator')
def coordinator_schedule_interview(application_id):
    """Schedule interview for applicant"""
    application = Application.query.get_or_404(application_id)
    
    if request.method == 'POST':
        scheduled_date = datetime.strptime(
            f"{request.form.get('date')} {request.form.get('time')}", 
            '%Y-%m-%d %H:%M'
        )
        
        interview = Interview(
            application_id=application_id,
            scheduled_date=scheduled_date,
            scheduled_by=current_user.id,
            location=request.form.get('location'),
            meeting_link=request.form.get('meeting_link'),
            status='scheduled'
        )
        
        db.session.add(interview)
        db.session.commit()
        
        # Notify student
        create_notification(
            application.student_id,
            'Interview Scheduled',
            f'Your interview for {application.scholarship.name} is scheduled for {scheduled_date.strftime("%B %d, %Y at %I:%M %p")}',
            'info',
            url_for('student_dashboard')
        )
        
        log_activity('interview_scheduled', 'interview', interview.id)
        
        flash('Interview scheduled successfully.', 'success')
        return redirect(url_for('coordinator_review_application', application_id=application_id))
    
    return render_template('coordinator/schedule_interview.html', application=application)

@app.route('/coordinator/interview/<int:interview_id>/complete', methods=['POST'])
@login_required
@role_required('coordinator')
def coordinator_complete_interview(interview_id):
    """Record interview results"""
    interview = Interview.query.get_or_404(interview_id)
    
    interview.status = 'completed'
    interview.interview_score = request.form.get('score', type=float)
    interview.interview_notes = request.form.get('notes')
    interview.interviewer_id = current_user.id
    interview.completed_at = datetime.utcnow()
    
    db.session.commit()
    
    log_activity('interview_completed', 'interview', interview.id)
    
    flash('Interview results recorded.', 'success')
    return redirect(url_for('coordinator_review_application', application_id=interview.application_id))

@app.route('/coordinator/scholars')
@login_required
@role_required('coordinator')
def coordinator_scholars():
    """View active scholars"""
    scholars = Application.query.filter_by(status='active').all()
    return render_template('coordinator/scholars.html', scholars=scholars)

@app.route('/coordinator/contracts')
@login_required
@role_required('coordinator', 'admin')
def coordinator_contracts():
    """View applications pending contract preparation"""
    pending_contracts = Application.query.filter(
        Application.current_stage.in_(['approved', 'contract_pending', 'for_contract'])
    ).order_by(Application.submitted_at.desc()).all()
    return render_template('coordinator/contracts.html', applications=pending_contracts)

@app.route('/coordinator/orientation')
@login_required
@role_required('coordinator', 'admin')
def coordinator_orientation():
    """Manage scholar orientation sessions"""
    # Get scholars pending orientation
    pending_orientation = Application.query.filter(
        Application.current_stage.in_(['contract_signed', 'for_orientation'])
    ).all()
    
    # Get recent orientations (scholars who completed orientation)
    completed_orientation = Application.query.filter(
        Application.orientation_completed == True
    ).order_by(Application.orientation_date.desc()).limit(20).all()
    
    return render_template('coordinator/orientation.html',
        pending_orientation=pending_orientation,
        completed_orientation=completed_orientation
    )

# ==================== COORDINATOR CONTRACT & ORIENTATION ROUTES (Step 17-18, 24-28) ====================

@app.route('/coordinator/application/<int:application_id>/prepare-contract', methods=['GET', 'POST'])
@login_required
@role_required('coordinator', 'admin')
def coordinator_prepare_contract(application_id):
    """Prepare Scholarship Contract (Step 17)"""
    application = Application.query.get_or_404(application_id)
    
    if request.method == 'POST':
        # Create contract
        contract = ScholarshipContract.query.filter_by(application_id=application_id).first()
        if not contract:
            contract = ScholarshipContract(application_id=application_id)
        
        contract.contract_number = f"SC-{datetime.utcnow().strftime('%Y%m%d')}-{application.id:04d}"
        contract.coverage_percentage = application.coverage_percentage or request.form.get('coverage_percentage', type=float)
        contract.coverage_description = request.form.get('coverage_description')
        contract.assistance_hours_per_term = application.scholarship.student_assistance_hours or 50
        contract.grade_requirements = request.form.get('grade_requirements')
        contract.other_duties = request.form.get('other_duties')
        contract.max_residency_description = request.form.get('max_residency')
        contract.effective_date = datetime.strptime(request.form.get('effective_date'), '%Y-%m-%d').date() if request.form.get('effective_date') else None
        contract.coordinator_id = current_user.id
        
        db.session.add(contract)
        
        application.coordinator_id = current_user.id
        application.contract_prepared_date = datetime.utcnow()
        application.current_stage = 'awaiting_signature'
        
        log_workflow_change(application, 'contract_preparation', 'awaiting_signature',
            'Scholarship contract prepared by Coordinator')
        
        create_notification(
            application.student_id,
            'Scholarship Contract Ready',
            'Your scholarship contract is ready. Please review and sign.',
            'info',
            url_for('student_sign_agreement', application_id=application.id)
        )
        
        db.session.commit()
        flash('Contract prepared. Student notified to review and sign.', 'success')
        return redirect(url_for('coordinator_dashboard'))
    
    return render_template('coordinator/prepare_contract.html', 
        application=application,
        coverage_levels=COVERAGE_LEVELS.get(application.scholarship.scholarship_type, {})
    )

@app.route('/coordinator/scholar/<int:application_id>/orientation', methods=['GET', 'POST'])
@login_required
@role_required('coordinator', 'admin')
def coordinator_scholar_orientation(application_id):
    """Conduct scholar orientation and assign tasks (Step 25-26)"""
    application = Application.query.get_or_404(application_id)
    contract = ScholarshipContract.query.filter_by(application_id=application_id).first()
    
    if request.method == 'POST':
        # Record orientation
        compliance_record = ComplianceRecord(
            application_id=application_id,
            period=request.form.get('period'),
            record_type='orientation',
            assistance_hours_required=application.scholarship.student_assistance_hours or 50,
            assigned_tasks=request.form.get('assigned_tasks'),
            status='pending',
            notes=f'Orientation conducted on {datetime.utcnow().strftime("%Y-%m-%d")}',
            reviewed_by=current_user.id,
            reviewed_at=datetime.utcnow()
        )
        
        db.session.add(compliance_record)
        db.session.commit()
        
        create_notification(
            application.student_id,
            'Scholar Orientation Complete',
            'Your orientation has been completed. Please review your assigned tasks and compliance requirements.',
            'info',
            url_for('student_compliance')
        )
        
        flash('Orientation recorded. Tasks assigned to scholar.', 'success')
        return redirect(url_for('coordinator_scholars'))
    
    return render_template('coordinator/scholar_orientation.html',
        application=application,
        contract=contract
    )

@app.route('/coordinator/scholar/<int:application_id>/log-hours', methods=['POST'])
@login_required
@role_required('coordinator', 'admin')
def coordinator_log_assistance_hours(application_id):
    """Log student assistance work hours"""
    application = Application.query.get_or_404(application_id)
    
    log = StudentAssistanceLog(
        application_id=application_id,
        date=datetime.strptime(request.form.get('date'), '%Y-%m-%d').date(),
        hours_worked=request.form.get('hours', type=float),
        task_description=request.form.get('task_description'),
        supervisor_id=current_user.id,
        verified=True,
        verified_by=current_user.id,
        verified_at=datetime.utcnow()
    )
    
    db.session.add(log)
    db.session.commit()
    
    flash('Assistance hours logged.', 'success')
    return redirect(url_for('coordinator_scholar_compliance', application_id=application_id))

@app.route('/coordinator/scholar/<int:application_id>/compliance', methods=['GET', 'POST'])
@login_required
@role_required('coordinator')
def coordinator_scholar_compliance(application_id):
    """Monitor scholar compliance (Step 27-28)"""
    application = Application.query.get_or_404(application_id)
    
    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'add_compliance_record':
            record = ComplianceRecord(
                application_id=application_id,
                period=request.form.get('period'),
                record_type=request.form.get('record_type'),
                current_gpa=request.form.get('current_gpa', type=float),
                required_gpa=application.scholarship.renewal_min_gpa,
                has_failing_grades=request.form.get('has_failing_grades') == 'on',
                lowest_grade=request.form.get('lowest_grade', type=float),
                assistance_hours_required=application.scholarship.student_assistance_hours or 50,
                assistance_hours_completed=request.form.get('hours_completed', type=float) or 0,
                clearance_form_submitted=request.form.get('clearance_submitted') == 'on',
                behavioral_clearance=request.form.get('behavioral_clearance') == 'on',
                status=request.form.get('status'),
                notes=request.form.get('notes'),
                reviewed_by=current_user.id,
                reviewed_at=datetime.utcnow()
            )
            
            # Check GPA compliance
            if record.current_gpa and record.required_gpa:
                record.gpa_met = record.current_gpa <= record.required_gpa
            
            # Check hours compliance
            if record.assistance_hours_completed >= record.assistance_hours_required:
                record.assistance_hours_met = True
            else:
                record.assistance_hours_met = False
            
            # Check if needs committee review (Step 28)
            if record.status == 'violation' or record.has_failing_grades or not record.gpa_met:
                record.requires_committee_review = True
                record.committee_review_reason = 'non_compliant'
            
            db.session.add(record)
            db.session.commit()
            
            # Notify student of compliance status
            if record.status == 'violation':
                create_notification(
                    application.student_id,
                    'Compliance Warning',
                    'You have a compliance violation. Please review your scholarship status.',
                    'warning',
                    url_for('student_compliance')
                )
            
            flash('Compliance record added.', 'success')
        
        elif action == 'report_to_committee':
            # Report violation to Scholarship Committee (Step 28)
            record_id = request.form.get('record_id', type=int)
            record = ComplianceRecord.query.get_or_404(record_id)
            record.requires_committee_review = True
            record.committee_review_reason = request.form.get('reason')
            db.session.commit()
            
            # Notify admins (acting as Scholarship Committee)
            admins = User.query.filter_by(role='admin', is_active=True).all()
            for admin in admins:
                create_notification(
                    admin.id,
                    'Compliance Issue Reported',
                    f'Application {application.reference_number} has a compliance issue requiring committee review.',
                    'warning',
                    url_for('admin_scholarship_committee_review', record_id=record.id)
                )
            
            flash('Reported to Scholarship Committee for review.', 'info')
        
        return redirect(url_for('coordinator_scholar_compliance', application_id=application_id))
    
    compliance_records = ComplianceRecord.query.filter_by(
        application_id=application_id
    ).order_by(ComplianceRecord.created_at.desc()).all()
    
    assistance_logs = StudentAssistanceLog.query.filter_by(
        application_id=application_id
    ).order_by(StudentAssistanceLog.date.desc()).all()
    
    total_hours = sum(log.hours_worked for log in assistance_logs)
    
    return render_template('coordinator/scholar_compliance.html',
        application=application,
        compliance_records=compliance_records,
        assistance_logs=assistance_logs,
        total_hours=total_hours,
        required_hours=application.scholarship.student_assistance_hours or 50
    )

@app.route('/coordinator/scholar/<int:application_id>/terminate', methods=['POST'])
@login_required
@role_required('coordinator')
def coordinator_terminate_scholar(application_id):
    """Terminate scholarship"""
    application = Application.query.get_or_404(application_id)
    
    application.status = 'terminated'
    application.review_notes = request.form.get('reason')
    
    db.session.commit()
    
    create_notification(
        application.student_id,
        'Scholarship Terminated',
        f'Your scholarship for {application.scholarship.name} has been terminated.',
        'error',
        url_for('student_application_detail', application_id=application_id)
    )
    
    log_activity('scholarship_terminated', 'application', application.id)
    
    flash('Scholarship terminated.', 'warning')
    return redirect(url_for('coordinator_scholars'))

# ==================== ADMISSIONS ROUTES (Step 5-7) ====================

@app.route('/admissions/dashboard')
@login_required
@role_required('admissions', 'admin')
def admissions_dashboard():
    """Admissions dashboard - serves as primary contact for scholarship applicants"""
    pending = Application.query.filter_by(status='submitted').count()
    reviewed_today = Application.query.filter(
        Application.admissions_review_date >= datetime.utcnow().replace(hour=0, minute=0)
    ).count()
    
    recent_applications = Application.query.filter_by(
        status='submitted'
    ).order_by(Application.submitted_at.desc()).limit(10).all()
    
    return render_template('admissions/dashboard.html',
        pending=pending,
        reviewed_today=reviewed_today,
        recent_applications=recent_applications,
        scholarship_types=SCHOLARSHIP_TYPES
    )

@app.route('/admissions/applications')
@login_required
@role_required('admissions', 'admin')
def admissions_applications():
    """List applications for admissions review"""
    status_filter = request.args.get('status', 'submitted')
    
    query = Application.query
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    applications = query.order_by(Application.submitted_at.desc()).all()
    
    return render_template('admissions/applications.html',
        applications=applications,
        status_filter=status_filter,
        scholarship_types=SCHOLARSHIP_TYPES
    )

@app.route('/admissions/application/<int:application_id>', methods=['GET', 'POST'])
@login_required
@role_required('admissions', 'admin')
def admissions_review_application(application_id):
    """Review application and ensure document completeness (Step 6)"""
    application = Application.query.get_or_404(application_id)
    documents = Document.query.filter_by(application_id=application_id).all()
    
    required_docs = get_required_documents(
        application.scholarship.scholarship_type,
        application.applicant_type
    )
    
    if request.method == 'POST':
        action = request.form.get('action')
        notes = request.form.get('notes', '')
        
        old_status = application.status
        application.admissions_reviewer_id = current_user.id
        application.admissions_review_date = datetime.utcnow()
        application.admissions_notes = notes
        
        if action == 'forward_to_registrar':
            # Documents complete - forward to School Registrar (Step 7)
            application.admissions_complete = True
            application.status = 'admissions_review'
            application.current_stage = 'registrar_verification'
            
            log_workflow_change(application, old_status, 'registrar_verification', 
                'Forwarded to Registrar for document verification', notes)
            
            # Notify Registrar
            registrars = User.query.filter_by(role='registrar', is_active=True).all()
            for reg in registrars:
                create_notification(
                    reg.id,
                    'Application for Document Verification',
                    f'Application {application.reference_number} needs document verification',
                    'info',
                    url_for('registrar_review_application', application_id=application.id)
                )
            
            flash('Application forwarded to Registrar for document verification.', 'success')
        
        elif action == 'return_to_applicant':
            # Documents incomplete - return to applicant
            application.status = 'draft'
            application.current_stage = 'draft'
            
            log_workflow_change(application, old_status, 'draft',
                'Returned to applicant for document completion', notes)
            
            create_notification(
                application.student_id,
                'Application Returned',
                f'Your application needs additional documents. Please check your application.',
                'warning',
                url_for('student_application_detail', application_id=application.id)
            )
            
            flash('Application returned to applicant.', 'info')
        
        db.session.commit()
        return redirect(url_for('admissions_applications'))
    
    return render_template('admissions/review_application.html',
        application=application,
        documents=documents,
        required_documents=required_docs,
        scholarship_types=SCHOLARSHIP_TYPES
    )

# ==================== REGISTRAR ROUTES (Step 8-9) ====================

@app.route('/registrar/dashboard')
@login_required
@role_required('registrar', 'admin')
def registrar_dashboard():
    """School Registrar dashboard - document verification"""
    pending = Application.query.filter_by(current_stage='registrar_verification').count()
    verified_today = Application.query.filter(
        Application.registrar_review_date >= datetime.utcnow().replace(hour=0, minute=0)
    ).count()
    
    pending_applications = Application.query.filter_by(
        current_stage='registrar_verification'
    ).order_by(Application.submitted_at.desc()).all()
    
    return render_template('registrar/dashboard.html',
        pending=pending,
        verified_today=verified_today,
        pending_applications=pending_applications
    )

@app.route('/registrar/applications')
@login_required
@role_required('registrar', 'admin')
def registrar_applications():
    """List applications for registrar verification"""
    applications = Application.query.filter(
        Application.current_stage.in_(['registrar_verification', 'registrar_approved', 'registrar_rejected'])
    ).order_by(Application.submitted_at.desc()).all()
    
    return render_template('registrar/applications.html', applications=applications)

@app.route('/registrar/application/<int:application_id>', methods=['GET', 'POST'])
@login_required
@role_required('registrar', 'admin')
def registrar_review_application(application_id):
    """Review and verify document completeness and authenticity (Step 8-9)"""
    application = Application.query.get_or_404(application_id)
    documents = Document.query.filter_by(application_id=application_id).all()
    
    if request.method == 'POST':
        action = request.form.get('action')
        notes = request.form.get('notes', '')
        
        old_status = application.status
        application.registrar_reviewer_id = current_user.id
        application.registrar_review_date = datetime.utcnow()
        application.registrar_notes = notes
        
        if action == 'approve':
            # Documents verified - Sign endorsement form and forward to Interview Panel (Step 9)
            application.registrar_approved = True
            application.endorsement_form_signed_registrar = True
            application.status = 'registrar_approved'
            application.current_stage = 'for_interview'
            
            # Create or update endorsement form
            endorsement = EndorsementForm.query.filter_by(application_id=application.id).first()
            if not endorsement:
                endorsement = EndorsementForm(application_id=application.id)
            endorsement.registrar_signed = True
            endorsement.registrar_id = current_user.id
            endorsement.registrar_signed_at = datetime.utcnow()
            db.session.add(endorsement)
            
            log_workflow_change(application, old_status, 'for_interview',
                'Documents verified by Registrar, forwarded to Coordinator for Interview', notes)
            
            # Notify Coordinator for interview scheduling
            coordinators = User.query.filter_by(role='coordinator', is_active=True).all()
            for coordinator in coordinators:
                create_notification(
                    coordinator.id,
                    'Application Ready for Interview',
                    f'Application {application.reference_number} is ready for assessment interview',
                    'info',
                    url_for('interview_panel_review', application_id=application.id)
                )
            
            # Notify applicant
            create_notification(
                application.student_id,
                'Documents Verified',
                'Your documents have been verified. You will be scheduled for an interview.',
                'success',
                url_for('student_application_detail', application_id=application.id)
            )
            
            flash('Documents verified. Application forwarded to Interview Panel.', 'success')
        
        elif action == 'reject':
            # Documents not approved
            application.registrar_approved = False
            application.status = 'registrar_rejected'
            application.current_stage = 'registrar_rejected'
            
            log_workflow_change(application, old_status, 'registrar_rejected',
                'Documents rejected by Registrar', notes)
            
            create_notification(
                application.student_id,
                'Application Not Approved',
                f'Your application documents were not approved. Reason: {notes}',
                'error',
                url_for('student_application_detail', application_id=application.id)
            )
            
            flash('Application rejected. Applicant has been notified.', 'warning')
        
        db.session.commit()
        return redirect(url_for('registrar_applications'))
    
    return render_template('registrar/review_application.html',
        application=application,
        documents=documents
    )

@app.route('/registrar/document/<int:document_id>/verify', methods=['POST'])
@login_required
@role_required('registrar', 'admin')
def registrar_verify_document(document_id):
    """Verify individual document authenticity"""
    document = Document.query.get_or_404(document_id)
    
    document.is_verified = True
    document.is_authentic = request.form.get('is_authentic') == 'true'
    document.is_complete = request.form.get('is_complete') == 'true'
    document.verified_by = current_user.id
    document.verified_at = datetime.utcnow()
    document.verification_notes = request.form.get('notes', '')
    
    db.session.commit()
    
    return jsonify({'success': True})

# ==================== INTERVIEW ROUTES (Step 10-13) ====================
# Note: Interview functions are handled by the Coordinator role

@app.route('/interview-panel/dashboard')
@login_required
@role_required('coordinator', 'admin')
def interview_panel_dashboard():
    """Interview Panel dashboard"""
    pending = Application.query.filter_by(current_stage='for_interview').count()
    scheduled = Interview.query.filter(
        Interview.status == 'scheduled',
        Interview.scheduled_date >= datetime.utcnow()
    ).count()
    
    # Calculate completed interviews this week
    week_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = week_start - timedelta(days=week_start.weekday())
    completed_this_week = Interview.query.filter(
        Interview.status == 'completed',
        Interview.completed_at >= week_start
    ).count()
    
    # Calculate recommendation rate
    total_completed = Interview.query.filter_by(status='completed').count()
    recommended = Interview.query.filter(
        Interview.status == 'completed',
        Interview.panel_recommendation == 'approve'
    ).count()
    recommendation_rate = int((recommended / total_completed * 100) if total_completed > 0 else 0)
    
    # Build stats object for template
    stats = {
        'pending_interviews': pending,
        'scheduled': scheduled,
        'completed_interviews': completed_this_week,
        'recommended': recommendation_rate
    }
    
    upcoming_interviews = Interview.query.filter(
        Interview.status.in_(['scheduled', 'confirmed']),
        Interview.scheduled_date >= datetime.utcnow()
    ).order_by(Interview.scheduled_date).limit(10).all()
    
    pending_applications = Application.query.filter_by(
        current_stage='for_interview'
    ).order_by(Application.submitted_at.desc()).all()
    
    return render_template('interview_panel/dashboard.html',
        stats=stats,
        pending=pending,
        scheduled=scheduled,
        upcoming_interviews=upcoming_interviews,
        pending_applications=pending_applications
    )

@app.route('/interview-panel/applications')
@login_required
@role_required('coordinator', 'admin')
def interview_panel_applications():
    """View all applications pending interview"""
    applications = Application.query.filter(
        Application.current_stage.in_(['for_interview', 'interview_scheduled', 'interview_completed'])
    ).order_by(Application.submitted_at.desc()).all()
    return render_template('interview_panel/applications.html', applications=applications)

@app.route('/interview-panel/application/<int:application_id>/schedule', methods=['GET', 'POST'])
@login_required
@role_required('coordinator', 'admin')
def interview_panel_schedule(application_id):
    """Schedule interview for an application"""
    application = Application.query.get_or_404(application_id)
    
    if request.method == 'POST':
        scheduled_date = datetime.strptime(
            f"{request.form.get('date')} {request.form.get('time')}",
            '%Y-%m-%d %H:%M'
        )
        
        interview = Interview(
            application_id=application_id,
            scheduled_date=scheduled_date,
            scheduled_by=current_user.id,
            location=request.form.get('location'),
            meeting_link=request.form.get('meeting_link'),
            status='scheduled'
        )
        
        db.session.add(interview)
        application.current_stage = 'interview_scheduled'
        db.session.commit()
        
        flash('Interview scheduled successfully.', 'success')
        return redirect(url_for('interview_panel_applications'))
    
    return render_template('interview_panel/schedule_interview.html', application=application)

@app.route('/interview-panel/application/<int:application_id>', methods=['GET', 'POST'])
@login_required
@role_required('coordinator', 'admin')
def interview_panel_review(application_id):
    """Review application and schedule interview (Step 10)"""
    application = Application.query.get_or_404(application_id)
    documents = Document.query.filter_by(application_id=application_id).all()
    interviews = Interview.query.filter_by(application_id=application_id).all()
    
    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'schedule_interview':
            scheduled_date = datetime.strptime(
                f"{request.form.get('date')} {request.form.get('time')}",
                '%Y-%m-%d %H:%M'
            )
            
            interview = Interview(
                application_id=application_id,
                scheduled_date=scheduled_date,
                scheduled_by=current_user.id,
                location=request.form.get('location'),
                meeting_link=request.form.get('meeting_link'),
                status='scheduled'
            )
            
            db.session.add(interview)
            application.current_stage = 'interview_scheduled'
            
            log_workflow_change(application, application.status, 'interview_scheduled',
                f'Interview scheduled for {scheduled_date.strftime("%B %d, %Y at %I:%M %p")}')
            
            create_notification(
                application.student_id,
                'Interview Scheduled',
                f'Your scholarship interview is scheduled for {scheduled_date.strftime("%B %d, %Y at %I:%M %p")}',
                'info',
                url_for('student_dashboard')
            )
            
            db.session.commit()
            flash('Interview scheduled successfully.', 'success')
    
    return render_template('interview_panel/review_application.html',
        application=application,
        documents=documents,
        interviews=interviews
    )

@app.route('/interview-panel/interview/<int:interview_id>/complete', methods=['POST'])
@login_required
@role_required('coordinator', 'admin')
def interview_panel_complete(interview_id):
    """Complete interview and record assessment (Step 11-13)"""
    interview = Interview.query.get_or_404(interview_id)
    application = interview.application
    
    decision = request.form.get('decision')
    notes = request.form.get('notes', '')
    
    # Record assessment form data
    interview.status = 'completed'
    interview.interview_score = request.form.get('score', type=float)
    interview.interview_notes = notes
    interview.document_validation_passed = request.form.get('doc_validation') == 'true'
    interview.information_consistent = request.form.get('info_consistent') == 'true'
    interview.eligibility_confirmed = request.form.get('eligibility_confirmed') == 'true'
    interview.criteria_alignment_notes = request.form.get('alignment_notes')
    interview.panel_recommendation = decision
    interview.recommendation_notes = notes
    interview.interviewer_id = current_user.id
    interview.completed_at = datetime.utcnow()
    
    old_status = application.current_stage
    
    if decision == 'approve':
        # Sign endorsement form and forward to Campus Director (Step 13)
        application.interview_panel_approved = True
        application.interview_panel_notes = notes
        application.endorsement_form_signed_panel = True
        application.status = 'interview_approved'
        application.current_stage = 'campus_director_review'
        
        # Update endorsement form
        endorsement = EndorsementForm.query.filter_by(application_id=application.id).first()
        if endorsement:
            endorsement.panel_signed = True
            endorsement.panel_member_id = current_user.id
            endorsement.panel_signed_at = datetime.utcnow()
        
        log_workflow_change(application, old_status, 'campus_director_review',
            'Interview approved, forwarded to Campus Director', notes)
        
        # Notify Campus Director
        directors = User.query.filter_by(role='campus_director', is_active=True).all()
        for director in directors:
            create_notification(
                director.id,
                'Application for Final Approval',
                f'Application {application.reference_number} needs final approval',
                'info',
                url_for('campus_director_review', application_id=application.id)
            )
        
        flash('Interview approved. Application forwarded to Campus Director.', 'success')
    
    elif decision == 'reject':
        application.interview_panel_approved = False
        application.interview_panel_notes = notes
        application.status = 'interview_rejected'
        application.current_stage = 'interview_rejected'
        
        log_workflow_change(application, old_status, 'interview_rejected',
            'Application rejected after interview assessment', notes)
        
        create_notification(
            application.student_id,
            'Application Not Approved',
            f'Your scholarship application was not approved after the interview assessment.',
            'error',
            url_for('student_application_detail', application_id=application.id)
        )
        
        flash('Application rejected. Applicant has been notified.', 'warning')
    
    db.session.commit()
    return redirect(url_for('interview_panel_dashboard'))

# ==================== CAMPUS DIRECTOR ROUTES (Step 14-16) ====================

@app.route('/campus-director/dashboard')
@login_required
@role_required('campus_director', 'admin')
def campus_director_dashboard():
    """Campus Director dashboard - final approval"""
    pending = Application.query.filter_by(current_stage='campus_director_review').count()
    approved_today = Application.query.filter(
        Application.campus_director_review_date >= datetime.utcnow().replace(hour=0, minute=0),
        Application.campus_director_approved == True
    ).count()
    
    pending_applications = Application.query.filter_by(
        current_stage='campus_director_review'
    ).order_by(Application.submitted_at.desc()).all()
    
    return render_template('campus_director/dashboard.html',
        pending=pending,
        approved_today=approved_today,
        pending_applications=pending_applications
    )

@app.route('/campus-director/applications')
@login_required
@role_required('campus_director', 'admin')
def campus_director_applications():
    """View all applications for campus director"""
    applications = Application.query.filter(
        Application.current_stage.in_(['campus_director_review', 'approved', 'rejected'])
    ).order_by(Application.submitted_at.desc()).all()
    return render_template('campus_director/applications.html', applications=applications)

@app.route('/campus-director/application/<int:application_id>', methods=['GET', 'POST'])
@login_required
@role_required('campus_director', 'admin')
def campus_director_review(application_id):
    """Review and give final approval (Step 14-16)"""
    application = Application.query.get_or_404(application_id)
    documents = Document.query.filter_by(application_id=application_id).all()
    interviews = Interview.query.filter_by(application_id=application_id).all()
    endorsement = EndorsementForm.query.filter_by(application_id=application_id).first()
    workflow_history = WorkflowHistory.query.filter_by(application_id=application_id).order_by(WorkflowHistory.performed_at).all()
    
    if request.method == 'POST':
        action = request.form.get('action')
        notes = request.form.get('notes', '')
        
        old_status = application.current_stage
        application.campus_director_id = current_user.id
        application.campus_director_review_date = datetime.utcnow()
        application.campus_director_notes = notes
        
        if action == 'approve':
            # Final approval - sign endorsement and forward to Coordinator (Step 16)
            application.campus_director_approved = True
            application.endorsement_form_signed_director = True
            application.status = 'campus_director_approved'
            application.current_stage = 'contract_preparation'
            application.approved_at = datetime.utcnow()
            
            # Update endorsement form
            if endorsement:
                endorsement.director_signed = True
                endorsement.director_id = current_user.id
                endorsement.director_signed_at = datetime.utcnow()
            
            log_workflow_change(application, old_status, 'contract_preparation',
                'Final approval granted by Campus Director', notes)
            
            # Notify Coordinator (Step 15)
            coordinators = User.query.filter_by(role='coordinator', is_active=True).all()
            for coord in coordinators:
                create_notification(
                    coord.id,
                    'Scholarship Approved - Prepare Contract',
                    f'Application {application.reference_number} approved. Please prepare the scholarship contract.',
                    'success',
                    url_for('coordinator_prepare_contract', application_id=application.id)
                )
            
            # Notify Cashier for fee assessment
            cashiers = User.query.filter_by(role='cashier', is_active=True).all()
            for cashier in cashiers:
                create_notification(
                    cashier.id,
                    'Fee Assessment Required',
                    f'Application {application.reference_number} approved. Please prepare fee assessment.',
                    'info',
                    url_for('cashier_fee_assessment', application_id=application.id)
                )
            
            create_notification(
                application.student_id,
                'Scholarship Approved!',
                f'Congratulations! Your application for {application.scholarship.name} has been approved!',
                'success',
                url_for('student_application_detail', application_id=application.id)
            )
            
            flash('Application approved! Coordinator notified to prepare contract.', 'success')
        
        elif action == 'reject':
            application.campus_director_approved = False
            application.status = 'campus_director_rejected'
            application.current_stage = 'campus_director_rejected'
            
            log_workflow_change(application, old_status, 'campus_director_rejected',
                'Application rejected by Campus Director', notes)
            
            create_notification(
                application.student_id,
                'Application Not Approved',
                f'Your scholarship application was not approved. Reason: {notes}',
                'error',
                url_for('student_application_detail', application_id=application.id)
            )
            
            flash('Application rejected. Applicant has been notified.', 'warning')
        
        db.session.commit()
        return redirect(url_for('campus_director_dashboard'))
    
    return render_template('campus_director/review_application.html',
        application=application,
        documents=documents,
        interviews=interviews,
        endorsement=endorsement,
        workflow_history=workflow_history
    )

# ==================== CASHIER ROUTES (Step 20-21) ====================

@app.route('/cashier/dashboard')
@login_required
@role_required('cashier', 'admin')
def cashier_dashboard():
    """School Cashier dashboard - fee assessment and collection"""
    pending = Application.query.filter(
        Application.current_stage.in_(['contract_signed', 'fee_assessment']),
        Application.fee_assessment_date == None
    ).count()
    
    # Get processed today count
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    processed_today = Application.query.filter(
        Application.fee_assessment_date >= today_start
    ).count()
    
    # Get active scholars count
    active_scholars = Application.query.filter_by(status='active').count()
    
    # Calculate total discounts this term (simplified - would need actual fee data)
    total_discounts = 0  # Placeholder - would calculate from actual fee assessments
    
    # Build stats object for template
    stats = {
        'pending_assessment': pending,
        'processed_today': processed_today,
        'total_discounts': total_discounts,
        'active_scholars': active_scholars
    }
    
    pending_assessments = Application.query.filter(
        Application.campus_director_approved == True,
        Application.cor_issued == False
    ).order_by(Application.approved_at.desc()).all()
    
    # Get recent transactions (applications that have been processed by cashier)
    recent_transactions = Application.query.filter(
        Application.fee_assessment_date != None
    ).order_by(Application.fee_assessment_date.desc()).limit(10).all()
    
    return render_template('cashier/dashboard.html',
        stats=stats,
        pending=pending,
        pending_assessments=pending_assessments,
        recent_transactions=recent_transactions
    )

@app.route('/cashier/applications')
@login_required
@role_required('cashier', 'admin')
def cashier_applications():
    """View all applications for fee assessment"""
    applications = Application.query.filter(
        Application.campus_director_approved == True
    ).order_by(Application.approved_at.desc()).all()
    return render_template('cashier/applications.html', applications=applications)

@app.route('/cashier/application/<int:application_id>/assessment', methods=['GET', 'POST'])
@login_required
@role_required('cashier', 'admin')
def cashier_fee_assessment(application_id):
    """Prepare fee assessment and COR (Step 20-21)"""
    application = Application.query.get_or_404(application_id)
    
    if request.method == 'POST':
        application.cashier_id = current_user.id
        application.fee_assessment_date = datetime.utcnow()
        application.fee_assessment_amount = request.form.get('amount', type=float)
        
        if request.form.get('issue_cor') == 'true':
            application.cor_issued = True
            application.current_stage = 'active'
            application.status = 'active'
            
            # Update scholarship slots
            application.scholarship.slots_filled += 1
            
            log_workflow_change(application, 'fee_assessment', 'active',
                'Fee assessment completed, COR issued - Scholar now active')
            
            create_notification(
                application.student_id,
                'Enrollment Complete',
                'Your fee assessment is complete and Certificate of Registration has been issued. You are now an active scholar!',
                'success',
                url_for('student_compliance')
            )
            
            flash('Fee assessment completed. COR issued. Scholar is now active.', 'success')
        else:
            flash('Fee assessment saved.', 'info')
        
        db.session.commit()
        return redirect(url_for('cashier_dashboard'))
    
    return render_template('cashier/fee_assessment.html', application=application)

# ==================== ADMIN ROUTES ====================

@app.route('/admin/dashboard')
@login_required
@role_required('admin')
def admin_dashboard():
    """Admin dashboard"""
    total_users = User.query.count()
    total_students = User.query.filter_by(role='student').count()
    total_scholarships = Scholarship.query.count()
    total_applications = Application.query.count()
    active_scholars = Application.query.filter_by(status='active').count()
    
    recent_logs = ActivityLog.query.order_by(ActivityLog.created_at.desc()).limit(10).all()
    
    # Monthly stats
    monthly_applications = Application.query.filter(
        Application.submitted_at >= datetime.utcnow().replace(day=1)
    ).count()
    
    return render_template('admin/dashboard.html',
        total_users=total_users,
        total_students=total_students,
        total_scholarships=total_scholarships,
        total_applications=total_applications,
        active_scholars=active_scholars,
        recent_logs=recent_logs,
        monthly_applications=monthly_applications
    )

@app.route('/admin/scholarships')
@login_required
@role_required('admin')
def admin_scholarships():
    """Manage scholarships"""
    scholarships = Scholarship.query.all()
    return render_template('admin/scholarships.html', scholarships=scholarships)

@app.route('/admin/scholarship/new', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_new_scholarship():
    """Create new scholarship based on Section 3.2 types"""
    if request.method == 'POST':
        scholarship_type = request.form.get('scholarship_type')
        
        scholarship = Scholarship(
            name=request.form.get('name'),
            description=request.form.get('description'),
            scholarship_type=scholarship_type,
            custom_percentage=float(request.form.get('custom_percentage')) if request.form.get('custom_percentage') else None,
            currency=request.form.get('currency', 'PHP'),
            slots=int(request.form.get('slots', 10)),
            min_gpa=float(request.form.get('min_gpa', 0)),
            max_gpa=float(request.form.get('max_gpa')) if request.form.get('max_gpa') else None,
            no_failing_grades=request.form.get('no_failing_grades') == 'on',
            max_monthly_income=float(request.form.get('max_monthly_income')) if request.form.get('max_monthly_income') else None,
            min_monthly_income=float(request.form.get('min_monthly_income')) if request.form.get('min_monthly_income') else None,
            student_assistance_hours=int(request.form.get('assistance_hours', 50)),
            duties_description=request.form.get('duties_description'),
            max_residency_years=int(request.form.get('max_residency_years')) if request.form.get('max_residency_years') else None,
            max_residency_terms=int(request.form.get('max_residency_terms')) if request.form.get('max_residency_terms') else None,
            application_start=datetime.strptime(request.form.get('application_start'), '%Y-%m-%d') if request.form.get('application_start') else None,
            application_end=datetime.strptime(request.form.get('application_end'), '%Y-%m-%d') if request.form.get('application_end') else None,
            academic_year=request.form.get('academic_year'),
            semester=request.form.get('semester'),
            renewable=request.form.get('renewable') == 'on',
            renewal_min_gpa=float(request.form.get('renewal_min_gpa', 0)),
            renewal_conditions=request.form.get('renewal_conditions'),
            requires_term_revalidation=request.form.get('requires_revalidation') == 'on',
            requires_interview=request.form.get('requires_interview') == 'on',
            partner_agency=request.form.get('partner_agency'),
            mou_moa_reference=request.form.get('mou_reference'),
            requires_finance_approval=request.form.get('requires_finance_approval') == 'on',
            is_active=request.form.get('is_active') == 'on',
            created_by=current_user.id
        )
        
        # Set required documents based on type
        docs = REQUIRED_DOCUMENTS.get(scholarship_type if not scholarship_type.startswith('partnership_') else 'partnership', [])
        scholarship.required_documents = json.dumps(docs)
        
        # Set coverage levels based on type
        levels = COVERAGE_LEVELS.get(scholarship_type, {})
        scholarship.coverage_levels = json.dumps(levels)
        
        db.session.add(scholarship)
        db.session.commit()
        
        log_activity('scholarship_created', 'scholarship', scholarship.id)
        
        flash('Scholarship created successfully.', 'success')
        return redirect(url_for('admin_scholarships'))
    
    return render_template('admin/scholarship_form.html', 
        scholarship=None,
        scholarship_types=SCHOLARSHIP_TYPES,
        coverage_levels=COVERAGE_LEVELS,
        required_documents=REQUIRED_DOCUMENTS
    )

@app.route('/admin/scholarship/<int:scholarship_id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_edit_scholarship(scholarship_id):
    """Edit scholarship"""
    scholarship = Scholarship.query.get_or_404(scholarship_id)
    
    if request.method == 'POST':
        scholarship.name = request.form.get('name')
        scholarship.description = request.form.get('description')
        scholarship.scholarship_type = request.form.get('scholarship_type')
        scholarship.custom_percentage = float(request.form.get('custom_percentage')) if request.form.get('custom_percentage') else None
        scholarship.currency = request.form.get('currency', 'PHP')
        scholarship.slots = int(request.form.get('slots', 10))
        scholarship.min_gpa = float(request.form.get('min_gpa', 0))
        scholarship.max_gpa = float(request.form.get('max_gpa')) if request.form.get('max_gpa') else None
        scholarship.no_failing_grades = request.form.get('no_failing_grades') == 'on'
        scholarship.max_monthly_income = float(request.form.get('max_monthly_income')) if request.form.get('max_monthly_income') else None
        scholarship.min_monthly_income = float(request.form.get('min_monthly_income')) if request.form.get('min_monthly_income') else None
        scholarship.student_assistance_hours = int(request.form.get('assistance_hours', 50))
        scholarship.duties_description = request.form.get('duties_description')
        scholarship.max_residency_years = int(request.form.get('max_residency_years')) if request.form.get('max_residency_years') else None
        scholarship.max_residency_terms = int(request.form.get('max_residency_terms')) if request.form.get('max_residency_terms') else None
        scholarship.application_start = datetime.strptime(request.form.get('application_start'), '%Y-%m-%d') if request.form.get('application_start') else None
        scholarship.application_end = datetime.strptime(request.form.get('application_end'), '%Y-%m-%d') if request.form.get('application_end') else None
        scholarship.academic_year = request.form.get('academic_year')
        scholarship.semester = request.form.get('semester')
        scholarship.renewable = request.form.get('renewable') == 'on'
        scholarship.renewal_min_gpa = float(request.form.get('renewal_min_gpa', 0))
        scholarship.renewal_conditions = request.form.get('renewal_conditions')
        scholarship.requires_term_revalidation = request.form.get('requires_revalidation') == 'on'
        scholarship.requires_interview = request.form.get('requires_interview') == 'on'
        scholarship.partner_agency = request.form.get('partner_agency')
        scholarship.mou_moa_reference = request.form.get('mou_reference')
        scholarship.requires_finance_approval = request.form.get('requires_finance_approval') == 'on'
        scholarship.is_active = request.form.get('is_active') == 'on'
        
        db.session.commit()
        
        log_activity('scholarship_updated', 'scholarship', scholarship.id)
        
        flash('Scholarship updated successfully.', 'success')
        return redirect(url_for('admin_scholarships'))
    
    return render_template('admin/scholarship_form.html', 
        scholarship=scholarship,
        scholarship_types=SCHOLARSHIP_TYPES,
        coverage_levels=COVERAGE_LEVELS,
        required_documents=REQUIRED_DOCUMENTS
    )

@app.route('/admin/users')
@login_required
@role_required('admin')
def admin_users():
    """Manage users"""
    role_filter = request.args.get('role', 'all')
    
    query = User.query
    if role_filter != 'all':
        query = query.filter_by(role=role_filter)
    
    users = query.order_by(User.created_at.desc()).all()
    
    return render_template('admin/users.html', users=users, role_filter=role_filter)

@app.route('/admin/user/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_edit_user(user_id):
    """Edit user"""
    user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        user.first_name = request.form.get('first_name')
        user.last_name = request.form.get('last_name')
        user.email = request.form.get('email')
        user.phone = request.form.get('phone')
        user.role = request.form.get('role')
        user.is_active = request.form.get('is_active') == 'on'
        user.is_verified = request.form.get('is_verified') == 'on'
        
        db.session.commit()
        
        log_activity('user_updated', 'user', user.id)
        
        flash('User updated successfully.', 'success')
        return redirect(url_for('admin_users'))
    
    return render_template('admin/user_form.html', user=user)

@app.route('/admin/user/new', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_new_user():
    """Create new user (coordinator/admin)"""
    if request.method == 'POST':
        email = request.form.get('email')
        
        if User.query.filter_by(email=email).first():
            flash('Email already exists.', 'error')
            return redirect(url_for('admin_new_user'))
        
        user = User(
            email=email,
            first_name=request.form.get('first_name'),
            last_name=request.form.get('last_name'),
            phone=request.form.get('phone'),
            role=request.form.get('role'),
            is_active=True,
            is_verified=True
        )
        user.set_password(request.form.get('password'))
        
        db.session.add(user)
        db.session.commit()
        
        log_activity('user_created', 'user', user.id)
        
        flash('User created successfully.', 'success')
        return redirect(url_for('admin_users'))
    
    return render_template('admin/user_form.html', user=None)

@app.route('/admin/reports')
@login_required
@role_required('admin')
def admin_reports():
    """Generate reports"""
    # Application statistics
    app_stats = {
        'total': Application.query.count(),
        'submitted': Application.query.filter_by(status='submitted').count(),
        'approved': Application.query.filter_by(status='approved').count(),
        'rejected': Application.query.filter_by(status='rejected').count(),
        'active': Application.query.filter_by(status='active').count(),
    }
    
    # Scholarship statistics
    scholarship_stats = []
    for scholarship in Scholarship.query.all():
        stats = {
            'name': scholarship.name,
            'total_applications': Application.query.filter_by(scholarship_id=scholarship.id).count(),
            'approved': Application.query.filter_by(scholarship_id=scholarship.id, status='approved').count(),
            'active_scholars': Application.query.filter_by(scholarship_id=scholarship.id, status='active').count(),
            'slots': scholarship.slots,
            'slots_filled': scholarship.slots_filled
        }
        scholarship_stats.append(stats)
    
    return render_template('admin/reports.html',
        app_stats=app_stats,
        scholarship_stats=scholarship_stats
    )

@app.route('/admin/logs')
@login_required
@role_required('admin')
def admin_logs():
    """View activity logs"""
    page = request.args.get('page', 1, type=int)
    logs = ActivityLog.query.order_by(ActivityLog.created_at.desc()).paginate(
        page=page, per_page=50, error_out=False
    )
    return render_template('admin/logs.html', logs=logs)

# ==================== SCHOLARSHIP COMMITTEE ROUTES (Step 29-32) ====================

@app.route('/admin/scholarship-committee')
@login_required
@role_required('admin')
def admin_scholarship_committee():
    """Scholarship Committee dashboard - review all approved scholarships"""
    # Step 29: Review all approved scholarships
    pending_reviews = ComplianceRecord.query.filter_by(
        requires_committee_review=True,
        committee_decision=None
    ).all()
    
    # All active scholars
    active_scholars = Application.query.filter_by(status='active').all()
    
    # Violations and warnings
    violations = ComplianceRecord.query.filter_by(status='violation').all()
    
    return render_template('admin/scholarship_committee.html',
        pending_reviews=pending_reviews,
        active_scholars=active_scholars,
        violations=violations
    )

@app.route('/admin/scholarship-committee/review/<int:record_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_scholarship_committee_review(record_id):
    """Review compliance issues and take action (Step 30-31)"""
    record = ComplianceRecord.query.get_or_404(record_id)
    application = record.application
    
    if request.method == 'POST':
        decision = request.form.get('decision')
        notes = request.form.get('notes', '')
        
        record.committee_decision = decision
        record.committee_notes = notes
        record.reviewed_by = current_user.id
        record.reviewed_at = datetime.utcnow()
        
        old_status = application.status
        
        if decision == 'continue':
            # Scholar continues with warning
            create_notification(
                application.student_id,
                'Scholarship Status: Continued with Warning',
                'The Scholarship Committee has reviewed your status. Your scholarship continues with a warning.',
                'warning',
                url_for('student_compliance')
            )
        
        elif decision == 'renew':
            # Approve renewal for next term
            application.status = 'renewed'
            log_workflow_change(application, old_status, 'renewed',
                'Scholarship renewed by Scholarship Committee', notes)
            
            create_notification(
                application.student_id,
                'Scholarship Renewed',
                'Congratulations! Your scholarship has been renewed for the next term.',
                'success',
                url_for('student_application_detail', application_id=application.id)
            )
        
        elif decision == 'upgrade':
            # Upgrade coverage level
            new_level = request.form.get('new_level')
            new_percentage = request.form.get('new_percentage', type=float)
            application.coverage_level = new_level
            application.coverage_percentage = new_percentage
            
            create_notification(
                application.student_id,
                'Scholarship Upgraded',
                f'Your scholarship coverage has been upgraded to {new_percentage}%!',
                'success',
                url_for('student_application_detail', application_id=application.id)
            )
        
        elif decision == 'cancel':
            # Cancel scholarship (Step 30b)
            application.status = 'terminated'
            application.current_stage = 'terminated'
            application.scholarship.slots_filled = max(0, application.scholarship.slots_filled - 1)
            
            log_workflow_change(application, old_status, 'terminated',
                'Scholarship terminated by Scholarship Committee', notes)
            
            create_notification(
                application.student_id,
                'Scholarship Terminated',
                f'Your scholarship has been terminated. Reason: {notes}',
                'error',
                url_for('student_application_detail', application_id=application.id)
            )
        
        db.session.commit()
        flash(f'Committee decision recorded: {decision}', 'success')
        return redirect(url_for('admin_scholarship_committee'))
    
    # Get full history
    compliance_history = ComplianceRecord.query.filter_by(
        application_id=application.id
    ).order_by(ComplianceRecord.created_at.desc()).all()
    
    workflow_history = WorkflowHistory.query.filter_by(
        application_id=application.id
    ).order_by(WorkflowHistory.performed_at.desc()).all()
    
    return render_template('admin/committee_review.html',
        record=record,
        application=application,
        compliance_history=compliance_history,
        workflow_history=workflow_history
    )

@app.route('/admin/scholarship-committee/exception-review', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_exception_review():
    """Review exceptions to standard scholarship process (Step 31)"""
    if request.method == 'POST':
        application_id = request.form.get('application_id', type=int)
        exception_type = request.form.get('exception_type')
        justification = request.form.get('justification')
        decision = request.form.get('decision')
        
        application = Application.query.get_or_404(application_id)
        
        # Log the exception review
        log_activity('exception_reviewed', 'application', application_id, {
            'exception_type': exception_type,
            'justification': justification,
            'decision': decision
        })
        
        if decision == 'approve':
            flash('Exception approved. Please proceed with the modified process.', 'success')
        else:
            flash('Exception denied. Standard process must be followed.', 'warning')
        
        return redirect(url_for('admin_scholarship_committee'))
    
    # Get applications that might need exception review
    applications = Application.query.filter(
        Application.status.notin_(['draft', 'active', 'terminated', 'graduated'])
    ).all()
    
    return render_template('admin/exception_review.html', applications=applications)

@app.route('/admin/enrollment-report')
@login_required
@role_required('admin')
def admin_enrollment_report():
    """Generate scholarship report for end of enrollment (Step 24)"""
    academic_year = request.args.get('academic_year', '')
    semester = request.args.get('semester', '')
    
    query = Application.query.filter(Application.status.in_(['active', 'approved']))
    
    if academic_year:
        query = query.join(Scholarship).filter(Scholarship.academic_year == academic_year)
    if semester:
        query = query.join(Scholarship).filter(Scholarship.semester == semester)
    
    approved_applications = query.all()
    
    # Group by scholarship type
    by_type = {}
    for app in approved_applications:
        stype = app.scholarship.scholarship_type
        if stype not in by_type:
            by_type[stype] = []
        by_type[stype].append(app)
    
    return render_template('admin/enrollment_report.html',
        applications=approved_applications,
        by_type=by_type,
        scholarship_types=SCHOLARSHIP_TYPES,
        academic_year=academic_year,
        semester=semester
    )

# ==================== API ROUTES ====================

@app.route('/api/notifications')
@login_required
def api_notifications():
    """Get user notifications"""
    notifications = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(Notification.created_at.desc()).limit(10).all()
    
    return jsonify([{
        'id': n.id,
        'title': n.title,
        'message': n.message,
        'type': n.notification_type,
        'link': n.link,
        'is_read': n.is_read,
        'created_at': n.created_at.isoformat()
    } for n in notifications])

@app.route('/api/notification/<int:notification_id>/read', methods=['POST'])
@login_required
def api_mark_notification_read(notification_id):
    """Mark notification as read"""
    notification = Notification.query.get_or_404(notification_id)
    
    if notification.user_id != current_user.id:
        return jsonify({'error': 'Access denied'}), 403
    
    notification.is_read = True
    notification.read_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/api/ocr/extract', methods=['POST'])
@login_required
def api_ocr_extract():
    """Simulate OCR extraction from uploaded document"""
    document_type = request.json.get('document_type')
    ocr_data = simulate_ocr(document_type)
    return jsonify(ocr_data)

# ==================== FILE SERVING ====================

@app.route('/uploads/<filename>')
@login_required
def uploaded_file(filename):
    """Serve uploaded files"""
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def not_found_error(error):
    return render_template('errors/404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('errors/500.html'), 500

# ==================== CLI COMMANDS ====================

@app.cli.command('init-db')
def init_db():
    """Initialize the database"""
    db.create_all()
    print('Database initialized.')

@app.cli.command('create-admin')
def create_admin():
    """Create admin user"""
    admin = User(
        email='admin@sams.edu.ph',
        first_name='System',
        last_name='Administrator',
        role='admin',
        is_active=True,
        is_verified=True
    )
    admin.set_password('admin123')
    
    db.session.add(admin)
    db.session.commit()
    print('Admin user created: admin@sams.edu.ph / admin123')

@app.cli.command('create-sample-data')
def create_sample_data():
    """Create sample data based on Section 3.2 scholarship types"""
    # Create coordinator
    coord = User(
        email='coordinator@sams.edu.ph',
        first_name='Maria',
        last_name='Santos',
        role='coordinator',
        is_active=True,
        is_verified=True
    )
    coord.set_password('coord123')
    db.session.add(coord)
    
    # Create additional role users (interview_panel merged into coordinator)
    roles_to_create = [
        ('admissions@sams.edu.ph', 'Anna', 'Cruz', 'admissions'),
        ('registrar@sams.edu.ph', 'Jose', 'Reyes', 'registrar'),
        ('director@sams.edu.ph', 'Elena', 'Torres', 'campus_director'),
        ('cashier@sams.edu.ph', 'Rosa', 'Mendoza', 'cashier')
    ]
    
    for email, fname, lname, role in roles_to_create:
        user = User(
            email=email,
            first_name=fname,
            last_name=lname,
            role=role,
            is_active=True,
            is_verified=True
        )
        user.set_password('password123')
        db.session.add(user)
    
    # Create sample scholarships based on Section 3.2
    scholarships = [
        Scholarship(
            name='Merit Scholarship - Highest Honors',
            description='For Senior High School graduates with highest honors, without college credits. Subject to per-term revalidation of grades.',
            scholarship_type='merit',
            custom_percentage=100,
            slots=20,
            no_failing_grades=True,
            student_assistance_hours=50,
            duties_description='Complete 50 hours of Student Assistance Work per term. Maintain specific grade requirements.',
            academic_year='2025-2026',
            semester='1st Semester',
            renewable=True,
            requires_term_revalidation=True,
            requires_interview=True,
            is_active=True,
            required_documents=json.dumps(REQUIRED_DOCUMENTS['merit']),
            coverage_levels=json.dumps(COVERAGE_LEVELS['merit'])
        ),
        Scholarship(
            name='Academic Scholarship',
            description='For existing students with strong academic track records from the previous school year. Renewal per term; subject to per-term revalidation of grades.',
            scholarship_type='academic',
            slots=30,
            min_gpa=1.75,
            max_gpa=2.00,
            no_failing_grades=True,
            student_assistance_hours=50,
            duties_description='Complete 50 hours of Student Assistance Work per term. Maintain specific grade requirements depending on scholarship level.',
            academic_year='2025-2026',
            semester='1st Semester',
            renewable=True,
            requires_term_revalidation=True,
            requires_interview=False,
            is_active=True,
            required_documents=json.dumps(REQUIRED_DOCUMENTS['academic']),
            coverage_levels=json.dumps(COVERAGE_LEVELS['academic'])
        ),
        Scholarship(
            name='Financial Assistance - Indigent',
            description='For indigent Senior High School graduates. 50% scholarship coverage.',
            scholarship_type='financial_assistance_indigent',
            custom_percentage=50,
            slots=50,
            no_failing_grades=True,
            student_assistance_hours=50,
            duties_description='No failing grades. Complete 50 hours of Student Assistance Work per term.',
            academic_year='2025-2026',
            semester='1st Semester',
            renewable=True,
            requires_interview=False,
            is_active=True,
            required_documents=json.dumps(REQUIRED_DOCUMENTS['financial_assistance_indigent']),
            coverage_levels=json.dumps(COVERAGE_LEVELS['financial_assistance_indigent'])
        ),
        Scholarship(
            name='Financial Assistance - Working Student',
            description='For working students with specified monthly income. Subject to per-term revalidation of grades and financial need.',
            scholarship_type='financial_assistance_working',
            slots=40,
            max_monthly_income=25000,
            no_failing_grades=True,
            student_assistance_hours=50,
            duties_description='No failing grades. Complete 50 hours of Student Assistance Work per term.',
            max_residency_years=7,
            max_residency_terms=1,
            academic_year='2025-2026',
            semester='1st Semester',
            renewable=True,
            requires_term_revalidation=True,
            requires_interview=False,
            is_active=True,
            required_documents=json.dumps(REQUIRED_DOCUMENTS['financial_assistance_working']),
            coverage_levels=json.dumps(COVERAGE_LEVELS['financial_assistance_working'])
        ),
        Scholarship(
            name='Partnership Scholarship - LGU',
            description='For constituents endorsed by Local Government Units with existing MOU/MOA partnership.',
            scholarship_type='partnership_lgu',
            custom_percentage=50,
            slots=25,
            no_failing_grades=True,
            partner_agency='LGU',
            duties_description='No failing grades. Complete the program within the allotted time.',
            academic_year='2025-2026',
            semester='1st Semester',
            renewable=True,
            requires_interview=True,
            is_active=True,
            required_documents=json.dumps(REQUIRED_DOCUMENTS['partnership']),
            coverage_levels=json.dumps(COVERAGE_LEVELS['partnership_lgu'])
        ),
        Scholarship(
            name='Promotional Scholarship Grant',
            description='For eligible students as defined by approved campaign terms. Offered within a specific promotional period.',
            scholarship_type='promotional',
            slots=15,
            requires_finance_approval=True,
            duties_description='Duties depend on the terms and conditions of the approved campaign or grant.',
            academic_year='2025-2026',
            semester='1st Semester',
            renewable=False,
            requires_interview=False,
            is_active=True,
            required_documents=json.dumps(REQUIRED_DOCUMENTS['promotional']),
            coverage_levels=json.dumps(COVERAGE_LEVELS['promotional'])
        )
    ]
    
    for s in scholarships:
        db.session.add(s)
    
    db.session.commit()
    print('Sample data created with all scholarship types from Section 3.2.')

# ==================== MAIN ====================

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
