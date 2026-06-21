import os
from flask import Blueprint, render_template, redirect, url_for, flash, request, send_from_directory, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from extensions import db
from models import User, Project, ProjectFile, FileAccess, ActivityLog
from datetime import datetime
import json

staff = Blueprint('staff', __name__, url_prefix='/staff')

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']

def log_activity(activity_type, details_dict):
    now = datetime.utcnow()
    is_after_hours = now.hour >= 20 or now.hour < 6
    details_dict['timestamp'] = now.isoformat()
    details_dict['is_after_hours'] = is_after_hours
    details_dict['user'] = current_user.username
    details_dict['department'] = current_user.department
    log = ActivityLog(
        user_id=current_user.id,
        activity_type=activity_type,
        timestamp=now,
        details=json.dumps(details_dict)
    )
    db.session.add(log)
    db.session.commit()
    return log

@staff.route('/dashboard')
@login_required
def dashboard():
    log_activity('dashboard_view', {'action': 'viewed_dashboard'})
    my_projects = Project.query.filter_by(department=current_user.department, is_active=True).order_by(Project.created_at.desc()).all()
    my_files = ProjectFile.query.filter_by(uploaded_by=current_user.id).count()
    total_projects = len(my_projects)
    recent_activities = ActivityLog.query.filter_by(user_id=current_user.id).order_by(ActivityLog.timestamp.desc()).limit(10).all()
    today = datetime.utcnow().date()
    today_start = datetime.combine(today, datetime.min.time())
    today_activities = ActivityLog.query.filter(ActivityLog.user_id == current_user.id, ActivityLog.timestamp >= today_start).count()
    today_file_accesses = FileAccess.query.filter(FileAccess.user_id == current_user.id, FileAccess.accessed_at >= today_start).count()
    return render_template('staff/dashboard.html',
                           my_projects=my_projects,
                           my_files=my_files,
                           total_projects=total_projects,
                           recent_activities=recent_activities,
                           today_activities=today_activities,
                           today_file_accesses=today_file_accesses,
                           current_time=datetime.utcnow())

@staff.route('/projects')
@login_required
def projects():
    log_activity('project_list_view', {'action': 'viewed_project_list'})
    all_projects = Project.query.filter_by(is_active=True).order_by(Project.department, Project.name).all()
    departments = {}
    for proj in all_projects:
        dept = proj.department
        if dept not in departments:
            departments[dept] = []
        departments[dept].append(proj)
    return render_template('staff/projects.html', departments=departments)

@staff.route('/project/<int:project_id>')
@login_required
def view_project(project_id):
    project = Project.query.get_or_404(project_id)
    is_cross_dept = project.department != current_user.department
    is_after_hours = datetime.utcnow().hour >= 20 or datetime.utcnow().hour < 6
    log_activity('project_view', {
        'project_id': project_id,
        'project_name': project.name,
        'project_department': project.department,
        'is_cross_department': is_cross_dept
    })
    if is_cross_dept:
        flash(f'⚠️ You are viewing a {project.department} department project. Cross-department access is logged.', 'warning')
    if is_after_hours:
        flash('⚠️ After-hours access detected. This may trigger security review.', 'warning')
    files = ProjectFile.query.filter_by(project_id=project_id).order_by(ProjectFile.uploaded_at.desc()).all()
    return render_template('staff/project_detail.html',
                           project=project,
                           files=files,
                           is_cross_dept=is_cross_dept,
                           is_after_hours=is_after_hours)

@staff.route('/upload-file/<int:project_id>', methods=['POST'])
@login_required
def upload_file(project_id):
    project = Project.query.get_or_404(project_id)
    if 'file' not in request.files:
        flash('No file selected.', 'danger')
        return redirect(url_for('staff.view_project', project_id=project_id))
    
    file = request.files['file']
    if file.filename == '':
        flash('No file selected.', 'danger')
        return redirect(url_for('staff.view_project', project_id=project_id))
    
    if not allowed_file(file.filename):
        flash('File type not allowed. Allowed: pdf, doc, docx, xls, xlsx, csv, txt, images.', 'danger')
        return redirect(url_for('staff.view_project', project_id=project_id))
    
    classification = request.form.get('classification', 'internal')
    filename = secure_filename(file.filename)
    
    # Create department/project folder structure
    upload_folder = current_app.config['UPLOAD_FOLDER']
    dept_folder = os.path.join(upload_folder, project.department.lower().replace(' ', '_'))
    project_folder = os.path.join(dept_folder, project.name.lower().replace(' ', '_'))
    os.makedirs(project_folder, exist_ok=True)
    
    # Save file
    file_path = os.path.join(project_folder, filename)
    file.save(file_path)
    
    # Determine file type category
    ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
    type_map = {
        'pdf': 'document', 'doc': 'document', 'docx': 'document',
        'xls': 'spreadsheet', 'xlsx': 'spreadsheet',
        'csv': 'data', 'txt': 'data',
        'kdbx': 'secure', 'zip': 'archive',
        'png': 'image', 'jpg': 'image', 'jpeg': 'image'
    }
    file_type = type_map.get(ext, 'other')
    
    # Create database record
    new_file = ProjectFile(
        project_id=project_id,
        filename=filename,
        file_type=file_type,
        file_size=os.path.getsize(file_path),
        classification=classification,
        uploaded_by=current_user.id,
        department=current_user.department,
        file_path=file_path
    )
    db.session.add(new_file)
    db.session.commit()
    
    log_activity('file_upload', {
        'project_id': project_id,
        'filename': filename,
        'classification': classification,
        'project_name': project.name,
        'file_size': os.path.getsize(file_path)
    })
    
    flash(f'File "{filename}" uploaded successfully to {project.name}.', 'success')
    return redirect(url_for('staff.view_project', project_id=project_id))

@staff.route('/file/<int:file_id>/view')
@login_required
def view_file(file_id):
    file = ProjectFile.query.get_or_404(file_id)
    project = Project.query.get(file.project_id)
    now = datetime.utcnow()
    is_after_hours = now.hour >= 20 or now.hour < 6
    is_cross_dept = file.department != current_user.department
    is_sensitive = file.classification in ['confidential', 'restricted']
    
    # Log file access
    access = FileAccess(
        file_id=file_id,
        user_id=current_user.id,
        action='view',
        accessed_at=now,
        is_after_hours=is_after_hours,
        is_cross_department=is_cross_dept
    )
    db.session.add(access)
    db.session.commit()
    
    log_activity('file_access', {
        'file_id': file_id,
        'filename': file.filename,
        'file_classification': file.classification,
        'project_name': project.name if project else 'Unknown',
        'file_department': file.department,
        'is_sensitive': is_sensitive,
        'is_cross_department': is_cross_dept,
        'action': 'view'
    })
    
    if is_sensitive:
        flash(f'🔒 SENSITIVE FILE: {file.classification.upper()} - This access has been flagged.', 'danger')
    if is_cross_dept:
        flash(f'⚠️ CROSS-DEPARTMENT ACCESS: You are viewing {file.department} department files.', 'warning')
    if is_after_hours:
        flash('⚠️ AFTER-HOURS ACCESS: Current time is outside normal working hours.', 'warning')
    
    # If file exists on disk, serve it inline (view in browser)
    if file.file_path and os.path.exists(file.file_path):
        directory = os.path.dirname(file.file_path)
        filename = os.path.basename(file.file_path)
        return send_from_directory(directory, filename, as_attachment=False)
    else:
        flash('File not found on server.', 'danger')
        return redirect(url_for('staff.view_project', project_id=file.project_id))

@staff.route('/file/<int:file_id>/download')
@login_required
def download_file(file_id):
    file = ProjectFile.query.get_or_404(file_id)
    project = Project.query.get(file.project_id)
    now = datetime.utcnow()
    is_after_hours = now.hour >= 20 or now.hour < 6
    is_cross_dept = file.department != current_user.department
    is_sensitive = file.classification in ['confidential', 'restricted']
    
    # Log download
    access = FileAccess(
        file_id=file_id,
        user_id=current_user.id,
        action='download',
        accessed_at=now,
        is_after_hours=is_after_hours,
        is_cross_department=is_cross_dept
    )
    db.session.add(access)
    db.session.commit()
    
    log_activity('file_download', {
        'file_id': file_id,
        'filename': file.filename,
        'file_classification': file.classification,
        'file_department': file.department,
        'is_sensitive': is_sensitive,
        'is_cross_department': is_cross_dept,
        'action': 'download'
    })
    
    if is_sensitive:
        flash(f'HIGH RISK: Downloading {file.classification.upper()} file "{file.filename}". This has been escalated.', 'danger')
    elif is_cross_dept:
        flash(f'Downloaded file from {file.department} department. Logged.', 'warning')
    else:
        flash(f'File "{file.filename}" downloaded successfully.', 'success')
    
    if file.file_path and os.path.exists(file.file_path):
        directory = os.path.dirname(file.file_path)
        filename = os.path.basename(file.file_path)
        return send_from_directory(directory, filename, as_attachment=True)
    else:
        flash('File not found on server.', 'danger')
        return redirect(url_for('staff.view_project', project_id=file.project_id))

@staff.route('/send-email', methods=['GET', 'POST'])
@login_required
def send_email():
    if request.method == 'POST':
        recipient = request.form.get('recipient', '')
        subject = request.form.get('subject', '')
        has_attachment = 'attachment' in request.form
        is_external = '@' in recipient and 'company.com' not in recipient
        log_activity('email_sent', {
            'recipient': recipient,
            'subject': subject,
            'is_external': is_external,
            'has_attachment': has_attachment
        })
        if is_external:
            flash('⚠️ External email detected. This has been flagged for security review.', 'warning')
        else:
            flash('Email sent successfully.', 'success')
        return redirect(url_for('staff.dashboard'))
    return render_template('staff/send_email.html')

@staff.route('/my-activity')
@login_required
def my_activity():
    activities = ActivityLog.query.filter_by(user_id=current_user.id).order_by(ActivityLog.timestamp.desc()).limit(50).all()
    file_accesses = FileAccess.query.filter_by(user_id=current_user.id).order_by(FileAccess.accessed_at.desc()).limit(20).all()
    return render_template('staff/my_activity.html', activities=activities, file_accesses=file_accesses)

@staff.route('/my-files')
@login_required
def my_files():
    log_activity('page_view', {'page': 'my_files'})
    my_uploads = ProjectFile.query.filter_by(uploaded_by=current_user.id).order_by(ProjectFile.uploaded_at.desc()).all()
    my_accesses = FileAccess.query.filter_by(user_id=current_user.id).order_by(FileAccess.accessed_at.desc()).limit(20).all()
    return render_template('staff/my_files.html', uploads=my_uploads, accesses=my_accesses)

@staff.route('/my-profile')
@login_required
def my_profile():
    log_activity('page_view', {'page': 'my_profile'})
    total_activities = ActivityLog.query.filter_by(user_id=current_user.id).count()
    total_files = ProjectFile.query.filter_by(uploaded_by=current_user.id).count()
    total_downloads = FileAccess.query.filter_by(user_id=current_user.id, action='download').count()
    return render_template('staff/my_profile.html',
                           total_activities=total_activities,
                           total_files=total_files,
                           total_downloads=total_downloads)
