"""
Scholarship Application Management System (SAMS)
Roles: student, marketing, registrar, coordinator, admin (OIC), cashier
Workflow: Student → Marketing endorses → Registrar verifies docs (e-sig) →
          Coordinator schedules interview & approves discount (e-sig) →
          Admin/OIC confirms (e-sig) → Cashier prints assessment (e-sig)
"""
import os
import json
import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import (Flask, render_template, request, redirect, url_for,
                   flash, jsonify, send_from_directory)
from flask_login import (LoginManager, login_user, logout_user,
                         login_required, current_user)
from werkzeug.utils import secure_filename

from models import (
    db, User, Scholarship, Application, Document, Notification,
    ActivityLog, SystemSetting, WorkflowHistory, ScholarshipType,
    PasswordResetRequest,
    SCHOLARSHIP_TYPES, SCHOLARSHIP_RULES, REQUIRED_DOCUMENTS, 
    CONTINUING_STUDENT_DOCUMENTS, APPLICATION_STAGES
)

# ── Flask setup ─────────────────────────────────────────────────────────────
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///sams.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf', 'doc', 'docx'}

db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

# Philippine timezone (UTC+8)
PH_TIMEZONE = timezone(timedelta(hours=8))


@app.template_filter('ph_datetime')
def ph_datetime_filter(dt, fmt='%b %d, %Y %I:%M %p'):
    """Convert UTC datetime to Philippine time and format it."""
    if dt is None:
        return '-'
    # Assume stored datetime is UTC, convert to PH time
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    ph_dt = dt.astimezone(PH_TIMEZONE)
    return ph_dt.strftime(fmt)


@app.template_filter('ph_date')
def ph_date_filter(dt, fmt='%b %d, %Y'):
    """Convert UTC datetime to Philippine date."""
    if dt is None:
        return '-'
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    ph_dt = dt.astimezone(PH_TIMEZONE)
    return ph_dt.strftime(fmt)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ── Helpers ─────────────────────────────────────────────────────────────────

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def save_signature_file(file):
    """Save uploaded signature file and return the filename."""
    if not file or not file.filename:
        return None
    ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else 'png'
    if ext not in ['png', 'jpg', 'jpeg']:
        return None
    filename = f"sig_{uuid.uuid4()}.{ext}"
    fpath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    file.save(fpath)
    return filename


def role_required(*roles):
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
    log = ActivityLog(
        user_id=current_user.id if current_user.is_authenticated else None,
        action=action, entity_type=entity_type, entity_id=entity_id,
        details=json.dumps(details) if details else None,
        ip_address=request.remote_addr,
        user_agent=request.user_agent.string[:500] if request.user_agent.string else None
    )
    db.session.add(log)
    db.session.commit()


def create_notification(user_id, title, message, notification_type='info', link=None):
    n = Notification(user_id=user_id, title=title, message=message,
                     notification_type=notification_type, link=link)
    db.session.add(n)
    db.session.commit()


def log_workflow(application, from_stage, to_stage, action, notes=None):
    h = WorkflowHistory(
        application_id=application.id, from_stage=from_stage,
        to_stage=to_stage, action=action, notes=notes,
        performed_by=current_user.id if current_user.is_authenticated else None
    )
    db.session.add(h)


def get_required_documents(scholarship_type, applicant_type='new'):
    """Return required document list for a scholarship type.
    For continuing students, only gradeslip is required."""
    if applicant_type == 'continuing':
        return CONTINUING_STUDENT_DOCUMENTS
    if scholarship_type.startswith('partnership_'):
        return REQUIRED_DOCUMENTS.get('partnership', [])
    return REQUIRED_DOCUMENTS.get(scholarship_type, [])


def notify_role(role, title, message, ntype='info', link=None):
    """Send notification to all active users with a given role."""
    users = User.query.filter_by(role=role, is_active=True).all()
    for u in users:
        create_notification(u.id, title, message, ntype, link)


# ── PUBLIC ROUTES ───────────────────────────────────────────────────────────

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    scholarships = Scholarship.query.filter_by(is_active=True).limit(6).all()
    return render_template('index.html', scholarships=scholarships)


# ── AUTH ────────────────────────────────────────────────────────────────────

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        confirm = request.form.get('confirm_password')
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        phone = request.form.get('phone')

        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'error')
            return redirect(url_for('register'))
        if password != confirm:
            flash('Passwords do not match.', 'error')
            return redirect(url_for('register'))
        if len(password) < 8:
            flash('Password must be at least 8 characters.', 'error')
            return redirect(url_for('register'))

        user = User(email=email, first_name=first_name, last_name=last_name,
                     phone=phone, role='student', is_verified=True)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('auth/register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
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
            return redirect(request.args.get('next') or url_for('dashboard'))
        flash('Invalid email or password.', 'error')
    return render_template('auth/login.html')


@app.route('/forgot-password', methods=['POST'])
def forgot_password():
    """Handle forgot password request and notify admin."""
    email = request.form.get('email', '').strip()
    
    if not email:
        flash('Please enter your email address.', 'error')
        return redirect(url_for('login'))
    
    # Check if user exists
    user = User.query.filter_by(email=email).first()
    
    # Check for existing pending request
    existing = PasswordResetRequest.query.filter_by(
        email=email, status='pending'
    ).first()
    
    if existing:
        flash('A password reset request is already pending for this email. Please wait for the admin to process it.', 'info')
        return redirect(url_for('login'))
    
    # Create password reset request
    reset_request = PasswordResetRequest(
        email=email,
        user_id=user.id if user else None,
        status='pending'
    )
    db.session.add(reset_request)
    db.session.commit()
    
    # Notify all admins
    notify_role('admin', 'Password Reset Request',
                f'User with email "{email}" has requested a password reset.',
                'warning', url_for('admin_password_requests'))
    
    flash('Your password reset request has been submitted. An administrator will contact you shortly.', 'success')
    return redirect(url_for('login'))


@app.route('/logout')
@login_required
def logout():
    log_activity('user_logout', 'user', current_user.id)
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))


# ── DASHBOARD ROUTER ────────────────────────────────────────────────────────

@app.route('/dashboard')
@login_required
def dashboard():
    routes = {
        'admin': 'admin_dashboard',
        'oic': 'oic_dashboard',
        'coordinator': 'coordinator_dashboard',
        'marketing': 'marketing_dashboard',
        'registrar': 'registrar_dashboard',
        'cashier': 'cashier_dashboard',
        'student': 'student_dashboard',
    }
    return redirect(url_for(routes.get(current_user.role, 'student_dashboard')))


# ═══════════════════════════════════════════════════════════════════════════
# STUDENT ROUTES
# ═══════════════════════════════════════════════════════════════════════════

@app.route('/student/dashboard')
@login_required
@role_required('student')
def student_dashboard():
    applications = Application.query.filter_by(student_id=current_user.id).all()
    available = Scholarship.query.filter_by(is_active=True).all()
    notifications = Notification.query.filter_by(
        user_id=current_user.id, is_read=False
    ).order_by(Notification.created_at.desc()).limit(5).all()
    return render_template('student/dashboard.html',
                           applications=applications,
                           available_scholarships=available,
                           notifications=notifications)


@app.route('/student/scholarships')
@login_required
@role_required('student')
def student_scholarships():
    scholarships = Scholarship.query.filter_by(is_active=True).all()
    return render_template('student/scholarships.html',
                           scholarships=scholarships,
                           scholarship_types=SCHOLARSHIP_TYPES,
                           scholarship_rules=SCHOLARSHIP_RULES)


@app.route('/student/apply/<int:scholarship_id>', methods=['GET', 'POST'])
@login_required
@role_required('student')
def student_apply(scholarship_id):
    scholarship = Scholarship.query.get_or_404(scholarship_id)
    
    # Check if student already has an active/pending application (rejected applications don't count)
    rejected_statuses = ['registrar_rejected', 'coordinator_rejected', 'oic_rejected', 'terminated']
    existing_app = Application.query.filter(
        Application.student_id == current_user.id,
        ~Application.status.in_(rejected_statuses)
    ).first()
    if existing_app:
        flash('You already have an active application. You can apply for another scholarship once your current application is completed or rejected.', 'warning')
        return redirect(url_for('student_application_detail', application_id=existing_app.id))

    required_docs = get_required_documents(scholarship.scholarship_type)

    if request.method == 'POST':
        application = Application(
            student_id=current_user.id,
            scholarship_id=scholarship_id,
            applicant_type=request.form.get('applicant_type', 'new'),
            gpa=request.form.get('gpa', type=float),
            lowest_grade=request.form.get('lowest_grade', type=float),
            school_name=request.form.get('school_name'),
            course=request.form.get('course'),
            year_level=request.form.get('year_level'),
            monthly_income=request.form.get('monthly_income', type=float),
            family_income=request.form.get('family_income', type=float),
            job_title=request.form.get('job_title'),
            employer_name=request.form.get('employer_name'),
            essay=request.form.get('essay'),
            special_circumstances=request.form.get('special_circumstances'),
            status='draft', current_stage='draft'
        )
        application.generate_reference_number()
        db.session.add(application)
        db.session.commit()
        log_activity('application_created', 'application', application.id)
        flash('Application draft saved. Please upload required documents.', 'success')
        return redirect(url_for('student_upload_documents', application_id=application.id))

    return render_template('student/apply.html',
                           scholarship=scholarship,
                           required_documents=required_docs,
                           scholarship_rules=SCHOLARSHIP_RULES)


@app.route('/student/application/<int:application_id>/upload', methods=['GET', 'POST'])
@login_required
@role_required('student')
def student_upload_documents(application_id):
    application = Application.query.get_or_404(application_id)
    if application.student_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('student_dashboard'))

    required_docs = get_required_documents(application.scholarship.scholarship_type, application.applicant_type)

    if request.method == 'POST':
        document_type = request.form.get('document_type')
        document_label = request.form.get('document_label', '')
        file = request.files.get('document')
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            unique_fn = f"{uuid.uuid4()}_{filename}"
            fpath = os.path.join(app.config['UPLOAD_FOLDER'], unique_fn)
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            file.save(fpath)
            doc = Document(
                user_id=current_user.id, application_id=application_id,
                document_type=document_type, document_label=document_label,
                filename=unique_fn, original_filename=filename,
                file_path=fpath, file_size=os.path.getsize(fpath),
                mime_type=file.content_type
            )
            db.session.add(doc)
            db.session.commit()
            flash('Document uploaded successfully.', 'success')
            return redirect(url_for('student_upload_documents', application_id=application_id))
        else:
            flash('Invalid file type.', 'error')

    documents = Document.query.filter_by(application_id=application_id).all()
    uploaded_types = [d.document_type for d in documents]
    missing = [d for d in required_docs if d['type'] not in uploaded_types and d['required']]

    return render_template('student/upload_documents.html',
                           application=application, documents=documents,
                           required_documents=required_docs,
                           missing_documents=missing, uploaded_types=uploaded_types)


@app.route('/student/document/<int:document_id>/delete', methods=['POST'])
@login_required
@role_required('student')
def student_delete_document(document_id):
    document = Document.query.get_or_404(document_id)
    application = Application.query.get_or_404(document.application_id)
    
    # Verify ownership and draft status
    if application.student_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('student_dashboard'))
    
    if application.status != 'draft':
        flash('Cannot delete documents after application is submitted.', 'error')
        return redirect(url_for('student_application_detail', application_id=application.id))
    
    # Delete the file from disk
    try:
        if os.path.exists(document.file_path):
            os.remove(document.file_path)
    except Exception:
        pass  # File may not exist, continue anyway
    
    # Delete from database
    application_id = document.application_id
    db.session.delete(document)
    db.session.commit()
    
    flash('Document deleted successfully.', 'success')
    return redirect(url_for('student_upload_documents', application_id=application_id))


@app.route('/student/application/<int:application_id>')
@login_required
@role_required('student')
def student_application_detail(application_id):
    application = Application.query.get_or_404(application_id)
    if application.student_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('student_dashboard'))
    history = WorkflowHistory.query.filter_by(
        application_id=application_id).order_by(WorkflowHistory.performed_at).all()
    return render_template('student/application_detail.html',
                           application=application, workflow_history=history)


@app.route('/student/application/<int:application_id>/upload-signed-agreement', methods=['POST'])
@login_required
@role_required('student')
def student_upload_signed_agreement(application_id):
    application = Application.query.get_or_404(application_id)
    if application.student_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('student_dashboard'))
    if application.status != 'agreement_sent':
        flash('No agreement is pending your signature.', 'warning')
        return redirect(url_for('student_application_detail', application_id=application_id))

    signed_file = request.files.get('signed_agreement_file')
    if not signed_file or not signed_file.filename:
        flash('Please select a file to upload.', 'warning')
        return redirect(url_for('student_application_detail', application_id=application_id))

    filename = f"{uuid.uuid4()}_{secure_filename(signed_file.filename)}"
    fpath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    signed_file.save(fpath)
    application.signed_agreement_file = filename
    application.signed_agreement_uploaded_at = datetime.utcnow()
    log_workflow(application, 'agreement_sent', 'agreement_sent', 'Student uploaded signed agreement', '')
    notify_role(
        'coordinator', 'Signed Agreement Uploaded',
        f'{application.applicant.full_name} uploaded the signed agreement for {application.reference_number}. Please review and approve.',
        'info', url_for('coordinator_review', application_id=application.id)
    )
    db.session.commit()
    flash('Signed agreement uploaded successfully. The coordinator will review it shortly.', 'success')
    return redirect(url_for('student_application_detail', application_id=application_id))


@app.route('/student/application/<int:application_id>/submit', methods=['POST'])
@login_required
@role_required('student')
def student_submit_application(application_id):
    application = Application.query.get_or_404(application_id)
    if application.student_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('student_dashboard'))
    if application.status != 'draft':
        flash('Application already submitted.', 'warning')
        return redirect(url_for('student_application_detail', application_id=application_id))

    # Check required docs (pass applicant_type for continuing students)
    required_docs = get_required_documents(application.scholarship.scholarship_type, application.applicant_type)
    documents = Document.query.filter_by(application_id=application_id).all()
    uploaded_types = [d.document_type for d in documents]
    missing = [d for d in required_docs if d['required'] and d['type'] not in uploaded_types]
    if missing:
        flash(f'Please upload all required documents first.', 'error')
        return redirect(url_for('student_upload_documents', application_id=application_id))

    old = application.status
    application.status = 'submitted'
    application.current_stage = 'submitted'
    application.submitted_at = datetime.utcnow()
    log_workflow(application, old, 'submitted', 'Application submitted by student')
    db.session.commit()
    log_activity('application_submitted', 'application', application.id)

    # Notify marketing staff
    notify_role('marketing', 'New Application Submitted',
                f'{current_user.full_name} submitted an application for {application.scholarship.name} (Ref: {application.reference_number})',
                'info', url_for('marketing_review', application_id=application.id))

    flash('Application submitted! Marketing staff will review it.', 'success')
    return redirect(url_for('student_application_detail', application_id=application_id))


# ═══════════════════════════════════════════════════════════════════════════
# MARKETING STAFF ROUTES
# ═══════════════════════════════════════════════════════════════════════════

@app.route('/marketing/dashboard')
@login_required
@role_required('marketing')
def marketing_dashboard():
    pending = Application.query.filter_by(status='submitted').count()
    endorsed = Application.query.filter_by(status='marketing_endorsed').count()
    # Count all submitted applications (exclude drafts)
    total = Application.query.filter(Application.status != 'draft').count()
    recent = Application.query.filter(
        Application.status.in_(['submitted', 'marketing_endorsed'])
    ).order_by(Application.submitted_at.desc()).limit(10).all()
    return render_template('marketing/dashboard.html',
                           pending=pending, endorsed=endorsed,
                           total=total, recent=recent)


@app.route('/marketing/endorsees')
@login_required
@role_required('marketing')
def marketing_endorsees():
    status_filter = request.args.get('status', 'all')
    query = Application.query
    if status_filter == 'submitted':
        query = query.filter_by(status='submitted')
    elif status_filter == 'endorsed':
        query = query.filter_by(status='marketing_endorsed')
    elif status_filter != 'all':
        query = query.filter_by(status=status_filter)
    applications = query.order_by(Application.submitted_at.desc()).all()
    return render_template('marketing/endorsees.html',
                           applications=applications, status_filter=status_filter)


@app.route('/marketing/application/<int:application_id>', methods=['GET', 'POST'])
@login_required
@role_required('marketing')
def marketing_review(application_id):
    application = Application.query.get_or_404(application_id)
    documents = Document.query.filter_by(application_id=application_id).all()

    if request.method == 'POST':
        action = request.form.get('action')
        notes = request.form.get('notes', '')
        old = application.status

        if action == 'endorse':
            application.marketing_endorser_id = current_user.id
            application.marketing_endorsed_at = datetime.utcnow()
            application.marketing_notes = notes
            application.status = 'marketing_endorsed'
            application.current_stage = 'marketing_endorsed'
            log_workflow(application, old, 'marketing_endorsed',
                         'Endorsed by Marketing staff', notes)

            # Notify registrar
            notify_role('registrar', 'Application Endorsed for Verification',
                        f'Application {application.reference_number} endorsed by Marketing. Please verify documents.',
                        'info', url_for('registrar_review', application_id=application.id))

            create_notification(application.student_id, 'Application Endorsed',
                                'Your application has been endorsed by Marketing and forwarded for document verification.',
                                'success', url_for('student_application_detail', application_id=application.id))
            flash('Application endorsed and forwarded to Registrar.', 'success')

        elif action == 'return':
            application.status = 'draft'
            application.current_stage = 'draft'
            application.marketing_notes = notes
            log_workflow(application, old, 'draft', 'Returned to applicant by Marketing', notes)
            create_notification(application.student_id, 'Application Returned',
                                f'Your application needs revision: {notes}',
                                'warning', url_for('student_application_detail', application_id=application.id))
            flash('Application returned to applicant.', 'info')

        db.session.commit()
        return redirect(url_for('marketing_endorsees'))

    return render_template('marketing/review.html',
                           application=application, documents=documents)


# ═══════════════════════════════════════════════════════════════════════════
# REGISTRAR ROUTES
# ═══════════════════════════════════════════════════════════════════════════

@app.route('/registrar/dashboard')
@login_required
@role_required('registrar')
def registrar_dashboard():
    pending = Application.query.filter_by(current_stage='marketing_endorsed').count()
    verified_today = Application.query.filter(
        Application.registrar_verified_at >= datetime.utcnow().replace(hour=0, minute=0)
    ).count()
    pending_apps = Application.query.filter_by(
        current_stage='marketing_endorsed'
    ).order_by(Application.submitted_at.desc()).all()
    all_apps = Application.query.filter(
        Application.status != 'draft'
    ).order_by(Application.submitted_at.desc()).all()
    return render_template('registrar/dashboard.html',
                           pending=pending, verified_today=verified_today,
                           pending_applications=pending_apps, all_applications=all_apps)


@app.route('/registrar/applications')
@login_required
@role_required('registrar')
def registrar_applications():
    applications = Application.query.filter(
        Application.status != 'draft'
    ).order_by(Application.submitted_at.desc()).all()
    return render_template('registrar/applications.html', applications=applications)


@app.route('/registrar/application/<int:application_id>', methods=['GET', 'POST'])
@login_required
@role_required('registrar')
def registrar_review(application_id):
    application = Application.query.get_or_404(application_id)
    documents = Document.query.filter_by(application_id=application_id).all()
    
    # Check document verification status
    all_verified = all(doc.is_verified for doc in documents) if documents else False
    any_rejected = any(doc.is_rejected for doc in documents) if documents else False
    pending_count = sum(1 for doc in documents if not doc.is_verified and not doc.is_rejected)

    if request.method == 'POST':
        action = request.form.get('action')
        notes = request.form.get('notes', '')
        signature_file = request.files.get('signature_file')
        signature = save_signature_file(signature_file) if signature_file else ''
        old = application.status

        application.registrar_id = current_user.id
        application.registrar_verified_at = datetime.utcnow()
        application.registrar_notes = notes
        application.registrar_signature = signature

        if action == 'verify':
            # Check if all documents are verified before approving
            if not all_verified:
                flash('Please verify all documents before approving the application.', 'error')
                return redirect(url_for('registrar_review', application_id=application_id))
            
            application.registrar_approved = True
            # If scholarship requires interview → coordinator for interview
            # If no interview → coordinator skips interview, goes straight to approve
            if application.scholarship.requires_interview:
                application.status = 'registrar_verified'
                application.current_stage = 'registrar_verified'
                log_workflow(application, old, 'registrar_verified',
                             'Documents verified by Registrar (e-sig). Forwarded for interview.', notes)
                notify_role('coordinator', 'Application Ready for Interview',
                            f'Application {application.reference_number} documents verified. Please schedule interview.',
                            'info', url_for('coordinator_review', application_id=application.id))
            else:
                # No interview needed – go directly to coordinator for discount approval
                application.status = 'registrar_verified'
                application.current_stage = 'registrar_verified'
                log_workflow(application, old, 'registrar_verified',
                             'Documents verified by Registrar (e-sig). No interview required.', notes)
                notify_role('coordinator', 'Application Ready for Approval',
                            f'Application {application.reference_number} documents verified. No interview needed – please approve discount.',
                            'info', url_for('coordinator_review', application_id=application.id))

            create_notification(application.student_id, 'Documents Verified',
                                'Your documents have been verified by the Registrar.', 'success',
                                url_for('student_application_detail', application_id=application.id))
            flash('Documents verified (e-signed). Forwarded to Coordinator.', 'success')

        elif action == 'reject':
            application.registrar_approved = False
            application.status = 'registrar_rejected'
            application.current_stage = 'registrar_rejected'
            log_workflow(application, old, 'registrar_rejected',
                         'Documents rejected by Registrar', notes)
            create_notification(application.student_id, 'Documents Not Approved',
                                f'Your documents were not approved: {notes}', 'error',
                                url_for('student_application_detail', application_id=application.id))
            flash('Application rejected.', 'warning')

        db.session.commit()
        return redirect(url_for('registrar_applications'))

    history = WorkflowHistory.query.filter_by(
        application_id=application_id).order_by(WorkflowHistory.performed_at).all()
    return render_template('registrar/review_application.html',
                           application=application, documents=documents, history=history,
                           all_verified=all_verified, any_rejected=any_rejected, 
                           pending_count=pending_count)


@app.route('/registrar/document/<int:document_id>/verify', methods=['POST'])
@login_required
@role_required('registrar')
def registrar_verify_document(document_id):
    doc = Document.query.get_or_404(document_id)
    doc.is_verified = True
    doc.is_rejected = False
    doc.verified_by = current_user.id
    doc.verified_at = datetime.utcnow()
    doc.verification_notes = request.form.get('notes', '')
    db.session.commit()
    return jsonify({'success': True, 'status': 'verified'})


@app.route('/registrar/document/<int:document_id>/reject', methods=['POST'])
@login_required
@role_required('registrar')
def registrar_reject_document(document_id):
    doc = Document.query.get_or_404(document_id)
    doc.is_rejected = True
    doc.is_verified = False
    doc.verified_by = current_user.id
    doc.rejected_at = datetime.utcnow()
    doc.rejection_notes = request.form.get('notes', '')
    db.session.commit()
    return jsonify({'success': True, 'status': 'rejected'})


# ═══════════════════════════════════════════════════════════════════════════
# COORDINATOR ROUTES  (interview + discount approval)
# ═══════════════════════════════════════════════════════════════════════════

@app.route('/coordinator/dashboard')
@login_required
@role_required('coordinator')
def coordinator_dashboard():
    verified = Application.query.filter_by(current_stage='registrar_verified').count()
    for_interview = Application.query.filter_by(current_stage='for_interview').count()
    interview_done = Application.query.filter_by(current_stage='interview_done').count()
    # Count ALL approved by coordinator (including those that moved to OIC/Cashier/Active)
    approved = Application.query.filter_by(coordinator_approved=True).count()
    recent = Application.query.filter(
        Application.current_stage.in_([
            'registrar_verified', 'for_interview', 'interview_done', 'coordinator_approved'
        ])
    ).order_by(Application.submitted_at.desc()).limit(10).all()
    stats = {
        'pending': verified + for_interview + interview_done,
        'for_interview': for_interview,
        'approved': approved,
        'total': verified + for_interview + interview_done + approved
    }
    return render_template('coordinator/dashboard.html',
                           stats=stats, pending_apps=recent)


@app.route('/coordinator/applications')
@login_required
@role_required('coordinator')
def coordinator_applications():
    status_filter = request.args.get('status', 'all')
    query = Application.query.filter(Application.status != 'draft')
    if status_filter != 'all':
        query = query.filter_by(current_stage=status_filter)
    applications = query.order_by(Application.submitted_at.desc()).all()
    return render_template('coordinator/applications.html',
                           applications=applications, status_filter=status_filter)


@app.route('/coordinator/application/<int:application_id>', methods=['GET', 'POST'])
@login_required
@role_required('coordinator')
def coordinator_review(application_id):
    application = Application.query.get_or_404(application_id)
    documents = Document.query.filter_by(application_id=application_id).all()
    history = WorkflowHistory.query.filter_by(
        application_id=application_id).order_by(WorkflowHistory.performed_at).all()

    if request.method == 'POST':
        action = request.form.get('action')
        notes = request.form.get('notes', '')
        old = application.current_stage

        if action == 'schedule_interview':
            date_str = request.form.get('interview_date', '')
            try:
                application.interview_date = datetime.strptime(date_str, '%Y-%m-%dT%H:%M')
            except ValueError:
                application.interview_date = datetime.strptime(date_str, '%Y-%m-%d %H:%M')
            location = request.form.get('interview_location', '')
            meeting_link = request.form.get('meeting_link', '')
            application.interview_location = location
            application.interview_meeting_link = meeting_link
            application.current_stage = 'for_interview'
            application.status = 'for_interview'
            
            # Build notification message
            notif_msg = f'Your interview is scheduled for {application.interview_date.strftime("%b %d, %Y %I:%M %p")}.'
            if location:
                notif_msg += f' Location: {location}.'
            if meeting_link:
                notif_msg += f' Meeting Link: {meeting_link}'
            
            log_workflow(application, old, 'for_interview',
                         f'Interview scheduled for {application.interview_date.strftime("%b %d, %Y %I:%M %p")}', notes)
            create_notification(application.student_id, 'Interview Scheduled',
                                notif_msg,
                                'info', url_for('student_application_detail', application_id=application.id))
            flash('Interview scheduled. Student notified.', 'success')

        elif action == 'record_interview':
            application.interview_notes = request.form.get('interview_notes', '')
            application.current_stage = 'interview_done'
            application.status = 'interview_done'
            log_workflow(application, old, 'interview_done', 'Interview completed', notes)
            flash('Interview results recorded.', 'success')

        elif action == 'send_agreement':
            agreement_file = request.files.get('agreement_file')
            if not agreement_file or not agreement_file.filename:
                flash('Please upload a PDF agreement file.', 'warning')
                return redirect(url_for('coordinator_review', application_id=application_id))
            filename = f"{uuid.uuid4()}_{secure_filename(agreement_file.filename)}"
            fpath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            agreement_file.save(fpath)
            application.agreement_file = filename
            application.agreement_sent_at = datetime.utcnow()
            application.status = 'agreement_sent'
            application.current_stage = 'agreement_sent'
            log_workflow(application, old, 'agreement_sent', 'Scholarship agreement sent to student', notes)
            create_notification(
                application.student_id, 'Scholarship Agreement Ready',
                'Your scholarship agreement is available for download. Please sign and upload the signed copy.',
                'info', url_for('student_application_detail', application_id=application.id)
            )
            flash('Agreement sent to student successfully.', 'success')

        elif action == 'approve_discount':
            signature_file = request.files.get('signature_file')
            signature = save_signature_file(signature_file) if signature_file else ''
            pct = request.form.get('coverage_percentage', type=float)
            application.coordinator_id = current_user.id
            application.coordinator_approved_at = datetime.utcnow()
            application.coordinator_notes = notes
            application.coordinator_signature = signature
            application.coordinator_approved = True
            application.coverage_percentage = pct
            application.status = 'coordinator_approved'
            application.current_stage = 'coordinator_approved'
            log_workflow(application, old, 'coordinator_approved',
                         f'Discount {pct}% approved by Coordinator (e-sig)', notes)

            # Notify OIC
            notify_role('oic', 'Application Ready for Confirmation',
                        f'Application {application.reference_number} – {pct}% discount approved by Coordinator. Please confirm.',
                        'info', url_for('oic_review', application_id=application.id))
            create_notification(application.student_id, 'Discount Approved by Coordinator',
                                f'Your {pct}% discount has been approved. Awaiting OIC confirmation.',
                                'success', url_for('student_application_detail', application_id=application.id))
            flash(f'Discount {pct}% approved (e-signed). Forwarded to OIC.', 'success')

        elif action == 'reject':
            application.coordinator_id = current_user.id
            application.coordinator_notes = notes
            application.coordinator_approved = False
            application.status = 'coordinator_rejected'
            application.current_stage = 'coordinator_rejected'
            log_workflow(application, old, 'coordinator_rejected', 'Rejected by Coordinator', notes)
            create_notification(application.student_id, 'Application Rejected',
                                f'Your application was not approved by the Coordinator: {notes}', 'error',
                                url_for('student_application_detail', application_id=application.id))
            flash('Application rejected.', 'warning')

        db.session.commit()
        return redirect(url_for('coordinator_applications'))

    return render_template('coordinator/review_application.html',
                           application=application, documents=documents,
                           history=history,
                           scholarship_rules=SCHOLARSHIP_RULES)


# ═══════════════════════════════════════════════════════════════════════════
# ADMIN / OIC ROUTES
# ═══════════════════════════════════════════════════════════════════════════

@app.route('/admin/dashboard')
@login_required
@role_required('admin')
def admin_dashboard():
    total_users = User.query.count()
    total_students = User.query.filter_by(role='student').count()
    total_applications = Application.query.count()
    active_scholars = Application.query.filter_by(status='active').count()
    pending_confirm = Application.query.filter_by(current_stage='coordinator_approved').count()
    recent = Application.query.filter(
        Application.status != 'draft'
    ).order_by(Application.submitted_at.desc()).limit(10).all()
    recent_logs = ActivityLog.query.order_by(ActivityLog.created_at.desc()).limit(10).all()
    total_scholarships = Scholarship.query.count()
    pending_password_requests = PasswordResetRequest.query.filter_by(status='pending').count()
    stats = {
        'pending': pending_confirm,
        'confirmed': active_scholars,
        'total_users': total_users,
        'total_scholarships': total_scholarships,
        'pending_password_requests': pending_password_requests
    }
    return render_template('admin/dashboard.html',
                           stats=stats,
                           pending_apps=recent,
                           recent_logs=recent_logs)


@app.route('/admin/applications')
@login_required
@role_required('admin')
def admin_applications():
    status_filter = request.args.get('status', 'all')
    query = Application.query.filter(Application.status != 'draft')
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    applications = query.order_by(Application.submitted_at.desc()).all()
    return render_template('admin/applications.html',
                           applications=applications, status_filter=status_filter)


@app.route('/admin/application/<int:application_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_review(application_id):
    application = Application.query.get_or_404(application_id)
    documents = Document.query.filter_by(application_id=application_id).all()
    history = WorkflowHistory.query.filter_by(
        application_id=application_id).order_by(WorkflowHistory.performed_at).all()

    if request.method == 'POST':
        action = request.form.get('action')
        notes = request.form.get('notes', '')
        signature_file = request.files.get('signature_file')
        signature = save_signature_file(signature_file) if signature_file else ''
        old = application.status

        if action == 'confirm':
            application.oic_id = current_user.id
            application.oic_confirmed_at = datetime.utcnow()
            application.oic_notes = notes
            application.oic_signature = signature
            application.oic_approved = True
            application.status = 'oic_approved'
            application.current_stage = 'oic_approved'
            log_workflow(application, old, 'oic_approved',
                         'Scholarship confirmed by OIC/Admin (e-sig)', notes)

            # Notify Cashier
            notify_role('cashier', 'Assessment Ready',
                        f'Application {application.reference_number} confirmed by OIC. Please prepare assessment.',
                        'info', url_for('cashier_assess', application_id=application.id))
            create_notification(application.student_id, 'Scholarship Confirmed!',
                                'Your scholarship has been confirmed by the Admin/OIC!', 'success',
                                url_for('student_application_detail', application_id=application.id))
            flash('Scholarship confirmed (e-signed). Forwarded to Cashier.', 'success')

        elif action == 'reject':
            application.oic_id = current_user.id
            application.oic_notes = notes
            application.oic_signature = signature
            application.oic_approved = False
            application.status = 'oic_rejected'
            application.current_stage = 'oic_rejected'
            log_workflow(application, old, 'oic_rejected', 'Rejected by OIC/Admin', notes)
            create_notification(application.student_id, 'Application Not Confirmed',
                                f'Your scholarship was not confirmed: {notes}', 'error',
                                url_for('student_application_detail', application_id=application.id))
            flash('Application rejected.', 'warning')

        db.session.commit()
        return redirect(url_for('admin_applications'))

    return render_template('admin/review_application.html',
                           application=application, documents=documents,
                           history=history)


@app.route('/admin/application/<int:application_id>/cancel', methods=['POST'])
@login_required
@role_required('admin')
def admin_cancel_application(application_id):
    """Admin cancels/resets a student's application so they can reapply."""
    application = Application.query.get_or_404(application_id)
    old = application.status
    student_id = application.student_id
    student_name = application.applicant.full_name
    ref_num = application.reference_number
    
    # Log activity before deleting
    log_activity('cancel_application', 'Application', application.id,
                 {'reference': ref_num, 'student': student_name, 'old_status': old})
    
    # Delete associated documents
    Document.query.filter_by(application_id=application_id).delete()
    
    # Delete workflow history
    WorkflowHistory.query.filter_by(application_id=application_id).delete()
    
    # Delete the application
    db.session.delete(application)
    db.session.commit()
    
    # Notify student
    create_notification(student_id, 'Application Cancelled',
                        f'Your application {ref_num} has been cancelled by the Admin. You may submit a new application.',
                        'warning', url_for('student_scholarships'))
    
    flash(f'Application {ref_num} for {student_name} has been cancelled.', 'success')
    return redirect(url_for('admin_applications'))


# ── Admin: Scholarships CRUD ───────────────────────────────────────────────

@app.route('/admin/scholarships')
@login_required
@role_required('admin')
def admin_scholarships():
    scholarships = Scholarship.query.all()
    return render_template('admin/scholarships.html', scholarships=scholarships)


@app.route('/admin/scholarship/new', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_new_scholarship():
    scholarship_types = ScholarshipType.query.filter_by(is_active=True).order_by(ScholarshipType.name).all()
    if request.method == 'POST':
        type_id = request.form.get('type_id', type=int)
        st = ScholarshipType.query.get(type_id) if type_id else None
        s = Scholarship(
            name=request.form.get('name'),
            description=request.form.get('description'),
            scholarship_type=st.code if st else request.form.get('scholarship_type'),
            type_id=type_id,
            coverage_percentage=float(request.form.get('coverage_percentage', 100)),
            min_percentage=st.min_percentage if st else 0,
            max_percentage=st.max_percentage if st else 100,
            maintaining_grade=st.maintaining_grade if st else request.form.get('maintaining_grade', type=float),
            no_failing_grade=st.no_failing_grade if st else 'no_failing_grade' in request.form,
            requires_interview=st.requires_interview if st else 'requires_interview' in request.form,
            requirements=request.form.get('requirements'),
            slots=int(request.form.get('slots', 50) or 50),
            is_active='is_active' in request.form,
            created_by=current_user.id
        )
        db.session.add(s)
        db.session.commit()
        flash('Scholarship created.', 'success')
        return redirect(url_for('admin_scholarships'))
    return render_template('admin/scholarship_form.html',
                           scholarship=None, scholarship_types=scholarship_types)


@app.route('/admin/scholarship/<int:sid>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_edit_scholarship(sid):
    s = Scholarship.query.get_or_404(sid)
    scholarship_types = ScholarshipType.query.filter_by(is_active=True).order_by(ScholarshipType.name).all()
    if request.method == 'POST':
        type_id = request.form.get('type_id', type=int)
        st = ScholarshipType.query.get(type_id) if type_id else None
        s.name = request.form.get('name')
        s.description = request.form.get('description')
        s.scholarship_type = st.code if st else request.form.get('scholarship_type')
        s.type_id = type_id
        s.coverage_percentage = float(request.form.get('coverage_percentage', 100))
        s.min_percentage = st.min_percentage if st else 0
        s.max_percentage = st.max_percentage if st else 100
        s.maintaining_grade = st.maintaining_grade if st else request.form.get('maintaining_grade', type=float)
        s.no_failing_grade = st.no_failing_grade if st else 'no_failing_grade' in request.form
        s.requires_interview = st.requires_interview if st else 'requires_interview' in request.form
        s.requirements = request.form.get('requirements')
        s.slots = int(request.form.get('slots', 50) or 50)
        s.is_active = 'is_active' in request.form
        db.session.commit()
        flash('Scholarship updated.', 'success')
        return redirect(url_for('admin_scholarships'))
    return render_template('admin/scholarship_form.html',
                           scholarship=s, scholarship_types=scholarship_types)


@app.route('/admin/scholarship/<int:sid>/delete', methods=['POST'])
@login_required
@role_required('admin')
def admin_delete_scholarship(sid):
    s = Scholarship.query.get_or_404(sid)
    # Check if there are any applications for this scholarship
    app_count = Application.query.filter_by(scholarship_id=sid).count()
    if app_count > 0:
        flash(f'Cannot delete scholarship. There are {app_count} applications associated with it.', 'error')
    else:
        db.session.delete(s)
        db.session.commit()
        flash('Scholarship deleted.', 'success')
    return redirect(url_for('admin_scholarships'))


# ── Admin: Scholarship Types CRUD ──────────────────────────────────────────

@app.route('/admin/scholarship-types')
@login_required
@role_required('admin')
def admin_scholarship_types():
    types = ScholarshipType.query.order_by(ScholarshipType.name).all()
    return render_template('admin/scholarship_types.html', types=types)


@app.route('/admin/scholarship-type/new', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_new_scholarship_type():
    if request.method == 'POST':
        code = request.form.get('code', '').strip().lower().replace(' ', '_')
        if ScholarshipType.query.filter_by(code=code).first():
            flash('A scholarship type with this code already exists.', 'error')
            return redirect(url_for('admin_new_scholarship_type'))
        
        st = ScholarshipType(
            code=code,
            name=request.form.get('name'),
            description=request.form.get('description'),
            min_percentage=float(request.form.get('min_percentage', 0) or 0),
            max_percentage=float(request.form.get('max_percentage', 100) or 100),
            maintaining_grade=request.form.get('maintaining_grade', type=float),
            no_failing_grade='no_failing_grade' in request.form,
            requires_interview='requires_interview' in request.form,
            required_documents=request.form.get('required_documents'),
            is_active='is_active' in request.form
        )
        db.session.add(st)
        db.session.commit()
        flash('Scholarship type created.', 'success')
        return redirect(url_for('admin_scholarship_types'))
    return render_template('admin/scholarship_type_form.html', scholarship_type=None)


@app.route('/admin/scholarship-type/<int:tid>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_edit_scholarship_type(tid):
    st = ScholarshipType.query.get_or_404(tid)
    if request.method == 'POST':
        st.name = request.form.get('name')
        st.description = request.form.get('description')
        st.min_percentage = float(request.form.get('min_percentage', 0) or 0)
        st.max_percentage = float(request.form.get('max_percentage', 100) or 100)
        st.maintaining_grade = request.form.get('maintaining_grade', type=float)
        st.no_failing_grade = 'no_failing_grade' in request.form
        st.requires_interview = 'requires_interview' in request.form
        st.required_documents = request.form.get('required_documents')
        st.is_active = 'is_active' in request.form
        db.session.commit()
        flash('Scholarship type updated.', 'success')
        return redirect(url_for('admin_scholarship_types'))
    return render_template('admin/scholarship_type_form.html', scholarship_type=st)


@app.route('/admin/scholarship-type/<int:tid>/delete', methods=['POST'])
@login_required
@role_required('admin')
def admin_delete_scholarship_type(tid):
    st = ScholarshipType.query.get_or_404(tid)
    # Check if there are any scholarships using this type
    scholarship_count = Scholarship.query.filter_by(type_id=tid).count()
    if scholarship_count > 0:
        flash(f'Cannot delete type. There are {scholarship_count} scholarships using it.', 'error')
    else:
        db.session.delete(st)
        db.session.commit()
        flash('Scholarship type deleted.', 'success')
    return redirect(url_for('admin_scholarship_types'))


# ── Admin: Users CRUD ──────────────────────────────────────────────────────

@app.route('/admin/users')
@login_required
@role_required('admin')
def admin_users():
    role_filter = request.args.get('role', 'all')
    query = User.query
    if role_filter != 'all':
        query = query.filter_by(role=role_filter)
    users = query.order_by(User.created_at.desc()).all()
    return render_template('admin/users.html', users=users, role_filter=role_filter)


@app.route('/admin/user/new', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_new_user():
    if request.method == 'POST':
        email = request.form.get('email')
        if User.query.filter_by(email=email).first():
            flash('Email already exists.', 'error')
            return redirect(url_for('admin_new_user'))
        u = User(email=email, first_name=request.form.get('first_name'),
                 last_name=request.form.get('last_name'),
                 phone=request.form.get('phone'),
                 role=request.form.get('role'),
                 student_number=request.form.get('student_number'),
                 is_active=True, is_verified=True)
        u.set_password(request.form.get('password'))
        db.session.add(u)
        db.session.commit()
        flash('User created.', 'success')
        return redirect(url_for('admin_users'))
    return render_template('admin/user_form.html', user=None,
                           roles=['student', 'marketing', 'registrar', 'coordinator', 'oic', 'admin', 'cashier'])


@app.route('/admin/user/<int:uid>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_edit_user(uid):
    u = User.query.get_or_404(uid)
    
    # Protect system admin (id=1) from being edited
    if u.id == 1 and current_user.id != 1:
        flash('Cannot edit the System Admin account.', 'error')
        return redirect(url_for('admin_users'))
    
    if request.method == 'POST':
        # System admin (id=1) can only be edited by themselves
        if u.id == 1 and current_user.id == 1:
            # System admin can only change their own password, not role
            pwd = request.form.get('password')
            if pwd:
                u.set_password(pwd)
            db.session.commit()
            flash('Password updated.', 'success')
            return redirect(url_for('admin_users'))
        
        u.first_name = request.form.get('first_name')
        u.last_name = request.form.get('last_name')
        u.email = request.form.get('email')
        u.phone = request.form.get('phone')
        u.role = request.form.get('role')
        u.student_number = request.form.get('student_number')
        u.is_active = 'is_active' in request.form
        pwd = request.form.get('password')
        if pwd:
            u.set_password(pwd)
        db.session.commit()
        flash('User updated.', 'success')
        return redirect(url_for('admin_users'))
    return render_template('admin/user_form.html', user=u,
                           roles=['student', 'marketing', 'registrar', 'coordinator', 'oic', 'admin', 'cashier'])


# ── Admin: Password Reset Requests ─────────────────────────────────────────

@app.route('/admin/password-requests')
@login_required
@role_required('admin')
def admin_password_requests():
    """View all password reset requests."""
    status_filter = request.args.get('status', 'pending')
    query = PasswordResetRequest.query
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    requests = query.order_by(PasswordResetRequest.created_at.desc()).all()
    pending_count = PasswordResetRequest.query.filter_by(status='pending').count()
    return render_template('admin/password_requests.html', 
                           requests=requests, 
                           status_filter=status_filter,
                           pending_count=pending_count)


@app.route('/admin/password-request/<int:request_id>/resolve', methods=['POST'])
@login_required
@role_required('admin')
def admin_resolve_password_request(request_id):
    """Mark a password reset request as resolved."""
    reset_req = PasswordResetRequest.query.get_or_404(request_id)
    action = request.form.get('action')
    notes = request.form.get('notes', '')
    new_password = request.form.get('new_password', '')
    
    if action == 'resolve':
        if reset_req.user_id and new_password:
            # Update the user's password
            user = User.query.get(reset_req.user_id)
            if user:
                user.set_password(new_password)
                # Notify user that their password was reset
                create_notification(user.id, 'Password Reset',
                                    'Your password has been reset by the administrator. Please login with your new password.',
                                    'success', url_for('login'))
        reset_req.status = 'resolved'
        reset_req.resolved_by = current_user.id
        reset_req.resolved_at = datetime.utcnow()
        reset_req.notes = notes
        db.session.commit()
        log_activity('password_reset_resolved', 'password_reset_request', reset_req.id,
                     {'email': reset_req.email})
        flash(f'Password reset request for {reset_req.email} has been resolved.', 'success')
    elif action == 'reject':
        reset_req.status = 'rejected'
        reset_req.resolved_by = current_user.id
        reset_req.resolved_at = datetime.utcnow()
        reset_req.notes = notes
        db.session.commit()
        log_activity('password_reset_rejected', 'password_reset_request', reset_req.id,
                     {'email': reset_req.email})
        flash(f'Password reset request for {reset_req.email} has been rejected.', 'info')
    
    return redirect(url_for('admin_password_requests'))


# ── Admin: Reports & Logs ──────────────────────────────────────────────────

@app.route('/admin/reports')
@login_required
@role_required('admin')
def admin_reports():
    total_applications = Application.query.count()
    active_scholars = Application.query.filter_by(status='active').count()
    pending = Application.query.filter(
        Application.status.notin_(['draft', 'active', 'registrar_rejected',
                                    'coordinator_rejected', 'oic_rejected', 'terminated'])
    ).count()
    rejected = Application.query.filter(
        Application.status.in_(['registrar_rejected', 'coordinator_rejected', 'oic_rejected'])
    ).count()
    stats = {
        'total_applications': total_applications,
        'active_scholars': active_scholars,
        'pending': pending,
        'rejected': rejected
    }
    type_stats = []
    for sch in Scholarship.query.all():
        apps = Application.query.filter_by(scholarship_id=sch.id)
        type_stats.append({
            'name': sch.name,
            'type': sch.scholarship_type,
            'total': apps.count(),
            'active': apps.filter_by(status='active').count(),
            'pending': apps.filter(Application.status.notin_(
                ['draft', 'active', 'registrar_rejected', 'coordinator_rejected', 'oic_rejected', 'terminated']
            )).count(),
            'rejected': apps.filter(Application.status.in_(
                ['registrar_rejected', 'coordinator_rejected', 'oic_rejected']
            )).count(),
        })
    recent_apps = Application.query.filter(
        Application.status != 'draft'
    ).order_by(Application.created_at.desc()).limit(20).all()
    return render_template('admin/reports.html',
                           stats=stats, type_stats=type_stats, recent_apps=recent_apps)


@app.route('/admin/logs')
@login_required
@role_required('admin')
def admin_logs():
    page = request.args.get('page', 1, type=int)
    logs = ActivityLog.query.order_by(
        ActivityLog.created_at.desc()).limit(200).all()
    return render_template('admin/logs.html', logs=logs)


# ═══════════════════════════════════════════════════════════════════════════
# CASHIER ROUTES
# ═══════════════════════════════════════════════════════════════════════════

@app.route('/cashier/dashboard')
@login_required
@role_required('cashier')
def cashier_dashboard():
    pending = Application.query.filter_by(current_stage='oic_approved').count()
    assessed_today = Application.query.filter(
        Application.cashier_assessed_at >= datetime.utcnow().replace(hour=0, minute=0)
    ).count()
    active = Application.query.filter_by(status='active').count()
    pending_apps = Application.query.filter_by(
        current_stage='oic_approved'
    ).order_by(Application.oic_confirmed_at.desc()).all()
    all_apps = Application.query.filter(
        Application.status != 'draft'
    ).order_by(Application.submitted_at.desc()).all()
    stats = {
        'pending': pending,
        'assessed': active,
        'total': pending + active
    }
    return render_template('cashier/dashboard.html',
                           stats=stats, pending_apps=pending_apps)


@app.route('/cashier/applications')
@login_required
@role_required('cashier')
def cashier_applications():
    applications = Application.query.filter(
        Application.status != 'draft'
    ).order_by(Application.submitted_at.desc()).all()
    return render_template('cashier/applications.html', applications=applications)


@app.route('/cashier/application/<int:application_id>', methods=['GET', 'POST'])
@login_required
@role_required('cashier')
def cashier_assess(application_id):
    application = Application.query.get_or_404(application_id)

    if request.method == 'POST':
        notes = request.form.get('notes', '')
        signature_file = request.files.get('signature_file')
        signature = save_signature_file(signature_file) if signature_file else ''
        amount = request.form.get('fee_assessment_amount', type=float)
        old = application.status

        application.cashier_id = current_user.id
        application.cashier_assessed_at = datetime.utcnow()
        application.cashier_notes = notes
        application.cashier_signature = signature
        application.fee_assessment_amount = amount
        application.status = 'active'
        application.current_stage = 'active'
        application.scholarship.slots_filled += 1
        log_workflow(application, old, 'active',
                     f'Assessment printed and signed by Cashier. Fee: {amount}', notes)

        create_notification(application.student_id, 'You are now an Active Scholar!',
                            'Your fee assessment has been completed. You are now an active scholar!',
                            'success', url_for('student_application_detail', application_id=application.id))
        flash('Assessment completed. Scholar is now active.', 'success')
        db.session.commit()
        return redirect(url_for('cashier_dashboard'))

    history = WorkflowHistory.query.filter_by(
        application_id=application_id).order_by(WorkflowHistory.performed_at).all()
    return render_template('cashier/fee_assessment.html', application=application, history=history)


# ═══════════════════════════════════════════════════════════════════════════
# OIC ROUTES
# ═══════════════════════════════════════════════════════════════════════════

@app.route('/oic/dashboard')
@login_required
@role_required('oic')
def oic_dashboard():
    pending = Application.query.filter_by(current_stage='coordinator_approved').count()
    confirmed_today = Application.query.filter(
        Application.oic_approved == True,
        Application.oic_confirmed_at >= datetime.utcnow().replace(hour=0, minute=0)
    ).count()
    # Count ALL confirmed by OIC (including those that moved to Cashier/Active)
    total_confirmed = Application.query.filter_by(oic_approved=True).count()
    pending_apps = Application.query.filter_by(
        current_stage='coordinator_approved'
    ).order_by(Application.coordinator_approved_at.desc()).all()
    stats = {
        'pending': pending,
        'confirmed_today': confirmed_today,
        'total_confirmed': total_confirmed
    }
    return render_template('oic/dashboard.html', stats=stats, pending_apps=pending_apps)


@app.route('/oic/applications')
@login_required
@role_required('oic')
def oic_applications():
    status_filter = request.args.get('status', 'pending')
    if status_filter == 'pending':
        applications = Application.query.filter_by(
            current_stage='coordinator_approved'
        ).order_by(Application.coordinator_approved_at.desc()).all()
    elif status_filter == 'confirmed':
        applications = Application.query.filter_by(
            status='oic_approved'
        ).order_by(Application.oic_confirmed_at.desc()).all()
    elif status_filter == 'rejected':
        applications = Application.query.filter_by(
            status='oic_rejected'
        ).order_by(Application.updated_at.desc()).all()
    else:
        applications = Application.query.filter(
            Application.current_stage.in_(['coordinator_approved', 'oic_approved', 'oic_rejected'])
        ).order_by(Application.updated_at.desc()).all()
    return render_template('oic/applications.html',
                           applications=applications, status_filter=status_filter)


@app.route('/oic/application/<int:application_id>', methods=['GET', 'POST'])
@login_required
@role_required('oic')
def oic_review(application_id):
    application = Application.query.get_or_404(application_id)
    documents = Document.query.filter_by(application_id=application_id).all()
    history = WorkflowHistory.query.filter_by(
        application_id=application_id).order_by(WorkflowHistory.performed_at).all()

    if request.method == 'POST':
        action = request.form.get('action')
        notes = request.form.get('notes', '')
        signature_file = request.files.get('signature_file')
        signature = save_signature_file(signature_file) if signature_file else ''
        old = application.status

        if action == 'confirm':
            application.oic_id = current_user.id
            application.oic_confirmed_at = datetime.utcnow()
            application.oic_notes = notes
            application.oic_signature = signature
            application.oic_approved = True
            application.status = 'oic_approved'
            application.current_stage = 'oic_approved'
            log_workflow(application, old, 'oic_approved',
                         'Scholarship confirmed by OIC (e-sig)', notes)

            # Notify Cashier
            notify_role('cashier', 'Assessment Ready',
                        f'Application {application.reference_number} confirmed by OIC. Please prepare assessment.',
                        'info', url_for('cashier_assess', application_id=application.id))
            create_notification(application.student_id, 'Scholarship Confirmed!',
                                'Your scholarship has been confirmed by the OIC!', 'success',
                                url_for('student_application_detail', application_id=application.id))
            flash('Scholarship confirmed (e-signed). Forwarded to Cashier.', 'success')

        elif action == 'reject':
            application.oic_id = current_user.id
            application.oic_notes = notes
            application.oic_signature = signature
            application.oic_approved = False
            application.status = 'oic_rejected'
            application.current_stage = 'oic_rejected'
            log_workflow(application, old, 'oic_rejected', 'Rejected by OIC', notes)
            create_notification(application.student_id, 'Application Not Confirmed',
                                f'Your scholarship was not confirmed: {notes}', 'error',
                                url_for('student_application_detail', application_id=application.id))
            flash('Application rejected.', 'warning')

        db.session.commit()
        return redirect(url_for('oic_applications'))

    return render_template('oic/review_application.html',
                           application=application, documents=documents,
                           history=history)


# ═══════════════════════════════════════════════════════════════════════════
# API ROUTES
# ═══════════════════════════════════════════════════════════════════════════

@app.route('/api/notifications')
@login_required
def api_notifications():
    ns = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(Notification.created_at.desc()).limit(10).all()
    return jsonify([{
        'id': n.id, 'title': n.title, 'message': n.message,
        'type': n.notification_type, 'link': n.link,
        'is_read': n.is_read, 'created_at': n.created_at.isoformat()
    } for n in ns])


@app.route('/api/notification/<int:nid>/read', methods=['POST'])
@login_required
def api_mark_read(nid):
    n = Notification.query.get_or_404(nid)
    if n.user_id != current_user.id:
        return jsonify({'error': 'Forbidden'}), 403
    n.is_read = True
    n.read_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'success': True})


# ── File serving ────────────────────────────────────────────────────────────

@app.route('/uploads/<filename>')
@login_required
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


# ── Error handlers ──────────────────────────────────────────────────────────

@app.errorhandler(404)
def not_found_error(error):
    return render_template('errors/404.html'), 404


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('errors/500.html'), 500


# ═══════════════════════════════════════════════════════════════════════════
# CLI COMMANDS
# ═══════════════════════════════════════════════════════════════════════════

@app.cli.command('init-db')
def init_db():
    db.create_all()
    print('Database initialized.')


@app.cli.command('create-admin')
def create_admin():
    if User.query.filter_by(email='admin@sams.edu.ph').first():
        print('Admin already exists.')
        return
    admin = User(email='admin@sams.edu.ph', first_name='System',
                 last_name='Administrator', role='admin',
                 is_active=True, is_verified=True)
    admin.set_password('admin123')
    db.session.add(admin)
    db.session.commit()
    print('Admin created: admin@sams.edu.ph / admin123')


@app.cli.command('create-sample-data')
def create_sample_data():
    """Create sample users, scholarship types, and scholarships."""
    roles = [
        ('marketing@sams.edu.ph', 'Ana', 'Cruz', 'marketing'),
        ('registrar@sams.edu.ph', 'Jose', 'Reyes', 'registrar'),
        ('coordinator@sams.edu.ph', 'Maria', 'Santos', 'coordinator'),
        ('oic@sams.edu.ph', 'Juan', 'Dela Cruz', 'oic'),
        ('cashier@sams.edu.ph', 'Rosa', 'Mendoza', 'cashier'),
    ]
    for email, fn, ln, role in roles:
        if not User.query.filter_by(email=email).first():
            u = User(email=email, first_name=fn, last_name=ln,
                     role=role, is_active=True, is_verified=True)
            u.set_password('password123')
            db.session.add(u)

    # Create Scholarship Types from constants
    types_data = [
        ('academic', 'Academic Scholarship', '20-100% discount for students with strong grades. Maintaining grade required. Interview with Scholarship Coordinator.', REQUIRED_DOCUMENTS.get('academic', [])),
        ('financial_indigent', 'Financial Assistance – Indigent', '50% discount for indigent students. No maintaining grade but no failing subjects. Interview required.', REQUIRED_DOCUMENTS.get('financial_indigent', [])),
        ('financial_working', 'Financial Assistance – Working Student', '30-50% discount for working students. No maintaining grade but no failing subjects. Interview required.', REQUIRED_DOCUMENTS.get('financial_working', [])),
        ('partnership_hizon', 'Partnership – Hizon', '60% discount from Hizon Foundation. No maintaining grade but no failing subjects.', REQUIRED_DOCUMENTS.get('partnership', [])),
        ('partnership_calalag', 'Partnership – Calalag', '50% discount from Calalag Foundation. No maintaining grade but no failing subjects.', REQUIRED_DOCUMENTS.get('partnership', [])),
        ('partnership_nbi', 'Partnership – NBI', '50% discount for NBI dependents/staff. No maintaining grade but no failing subjects.', REQUIRED_DOCUMENTS.get('partnership', [])),
        ('partnership_pnp', 'Partnership – PNP', '50% discount for PNP dependents/staff. No maintaining grade but no failing subjects.', REQUIRED_DOCUMENTS.get('partnership', [])),
    ]

    type_map = {}
    for code, name, desc, docs in types_data:
        st = ScholarshipType.query.filter_by(code=code).first()
        if not st:
            rules = SCHOLARSHIP_RULES.get(code, {})
            st = ScholarshipType(
                code=code,
                name=name,
                description=desc,
                min_percentage=rules.get('min_percentage', 50),
                max_percentage=rules.get('max_percentage', 100),
                maintaining_grade=rules.get('maintaining_grade'),
                no_failing_grade=rules.get('no_failing', True),
                requires_interview=rules.get('requires_interview', False),
                required_documents=json.dumps(docs),
                is_active=True
            )
            db.session.add(st)
            db.session.flush()
        type_map[code] = st.id

    # Create sample scholarships linked to types
    scholarships_data = [
        ('Academic Scholarship', 'academic'),
        ('Financial Assistance – Indigent', 'financial_indigent'),
        ('Financial Assistance – Working Student', 'financial_working'),
        ('Partnership – Hizon', 'partnership_hizon'),
        ('Partnership – Calalag', 'partnership_calalag'),
        ('Partnership – NBI', 'partnership_nbi'),
        ('Partnership – PNP', 'partnership_pnp'),
    ]

    for name, code in scholarships_data:
        if not Scholarship.query.filter_by(name=name).first():
            rules = SCHOLARSHIP_RULES.get(code, {})
            s = Scholarship(
                name=name,
                description=rules.get('description', ''),
                scholarship_type=code,
                type_id=type_map.get(code),
                coverage_percentage=rules.get('max_percentage', 100),
                min_percentage=rules.get('min_percentage', 0),
                max_percentage=rules.get('max_percentage', 100),
                maintaining_grade=rules.get('maintaining_grade'),
                no_failing_grade=rules.get('no_failing', True),
                requires_interview=rules.get('requires_interview', False),
                slots=50,
                is_active=True
            )
            db.session.add(s)

    db.session.commit()
    print('Sample data created with all 7 scholarship types.')


# ═══════════════════════════════════════════════════════════════════════════

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        from sqlalchemy import inspect as sa_inspect, text as sa_text
        inspector = sa_inspect(db.engine)
        existing_cols = {c['name'] for c in inspector.get_columns('applications')}
        new_cols = [
            ('agreement_file', 'VARCHAR(500)'),
            ('agreement_sent_at', 'DATETIME'),
            ('signed_agreement_file', 'VARCHAR(500)'),
            ('signed_agreement_uploaded_at', 'DATETIME'),
        ]
        with db.engine.begin() as conn:
            for col, col_type in new_cols:
                if col not in existing_cols:
                    conn.execute(sa_text(f'ALTER TABLE applications ADD COLUMN {col} {col_type}'))
    app.run(debug=True)
