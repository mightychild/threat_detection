from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from functools import wraps
from extensions import db, bcrypt
from models import User, ActivityLog, Alert, ProjectFile, FileAccess, Project
from datetime import datetime, timedelta
import pandas as pd
import json
import os

admin = Blueprint('admin', __name__, url_prefix='/admin')


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Access denied. Admin privileges required.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function


@admin.route('/dashboard')
@login_required
@admin_required
def dashboard():
    total_users = User.query.filter(User.role == 'staff').count()
    total_alerts = Alert.query.count()
    unread_alerts = Alert.query.filter_by(status='unread').count()
    high_risk = Alert.query.filter(Alert.risk_score >= 70).count()
    medium_risk = Alert.query.filter(Alert.risk_score >= 40, Alert.risk_score < 70).count()
    recent_alerts = Alert.query.order_by(Alert.detected_at.desc()).limit(5).all()
    recent_activities = ActivityLog.query.order_by(ActivityLog.timestamp.desc()).limit(10).all()
    total_file_accesses = FileAccess.query.count()
    cross_dept_accesses = FileAccess.query.filter_by(is_cross_department=True).count()
    after_hours_accesses = FileAccess.query.filter_by(is_after_hours=True).count()
    model_exists = os.path.exists('models/isolation_forest.pkl')

    return render_template('admin/dashboard.html',
                           total_users=total_users,
                           total_alerts=total_alerts,
                           unread_alerts=unread_alerts,
                           high_risk=high_risk,
                           medium_risk=medium_risk,
                           recent_alerts=recent_alerts,
                           recent_activities=recent_activities,
                           total_file_accesses=total_file_accesses,
                           cross_dept_accesses=cross_dept_accesses,
                           after_hours_accesses=after_hours_accesses,
                           model_exists=model_exists)


@admin.route('/users')
@login_required
@admin_required
def users():
    all_users = User.query.filter(User.role == 'staff').order_by(User.created_at.desc()).all()
    return render_template('admin/users.html', users=all_users)


@admin.route('/users/<int:user_id>')
@login_required
@admin_required
def user_detail(user_id):
    user = User.query.get_or_404(user_id)
    total_activities = ActivityLog.query.filter_by(user_id=user.id).count()
    total_file_accesses = FileAccess.query.filter_by(user_id=user.id).count()
    total_downloads = FileAccess.query.filter_by(user_id=user.id, action='download').count()
    cross_dept = FileAccess.query.filter_by(user_id=user.id, is_cross_department=True).count()
    after_hours = FileAccess.query.filter_by(user_id=user.id, is_after_hours=True).count()
    alerts = Alert.query.filter_by(user_id=user.id).order_by(Alert.detected_at.desc()).all()
    uploaded_files = ProjectFile.query.filter_by(uploaded_by=user.id).count()
    recent_activities = ActivityLog.query.filter_by(user_id=user.id)\
                        .order_by(ActivityLog.timestamp.desc()).limit(20).all()
    recent_accesses = FileAccess.query.filter_by(user_id=user.id)\
                      .order_by(FileAccess.accessed_at.desc()).limit(20).all()
    return render_template('admin/user_detail.html',
                           user=user,
                           total_activities=total_activities,
                           total_file_accesses=total_file_accesses,
                           total_downloads=total_downloads,
                           cross_dept=cross_dept,
                           after_hours=after_hours,
                           alerts=alerts,
                           uploaded_files=uploaded_files,
                           recent_activities=recent_activities,
                           recent_accesses=recent_accesses)


@admin.route('/users/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_user():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        phone = request.form.get('phone', '')
        password = request.form.get('password')
        department = request.form.get('department')
        position = request.form.get('position', '')
        employee_id = request.form.get('employee_id', '')

        if User.query.filter_by(username=username).first():
            flash('Username already exists!', 'danger')
            return redirect(url_for('admin.add_user'))
        if User.query.filter_by(email=email).first():
            flash('Email already exists!', 'danger')
            return redirect(url_for('admin.add_user'))

        hashed = bcrypt.generate_password_hash(password).decode('utf-8')
        new_user = User(
            username=username,
            email=email,
            phone=phone,
            password_hash=hashed,
            role='staff',
            department=department,
            position=position,
            employee_id=employee_id,
            created_by=current_user.id
        )
        db.session.add(new_user)
        db.session.commit()
        flash(f'Staff user "{username}" added successfully!', 'success')
        return redirect(url_for('admin.users'))

    return render_template('admin/add_user.html')


@admin.route('/users/<int:user_id>/toggle', methods=['POST'])
@login_required
@admin_required
def toggle_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.role == 'admin':
        flash('Cannot deactivate admin accounts.', 'danger')
        return redirect(url_for('admin.users'))
    user.is_active = not user.is_active
    db.session.commit()
    status = 'activated' if user.is_active else 'deactivated'
    flash(f'User "{user.username}" has been {status}.', 'info')
    return redirect(url_for('admin.users'))


@admin.route('/upload', methods=['GET', 'POST'])
@login_required
@admin_required
def upload_logs():
    if request.method == 'POST':
        if 'log_file' not in request.files:
            flash('No file selected.', 'danger')
            return redirect(url_for('admin.upload_logs'))
        file = request.files['log_file']
        if file.filename == '':
            flash('No file selected.', 'danger')
            return redirect(url_for('admin.upload_logs'))
        try:
            df = pd.read_csv(file)
            count = 0
            for _, row in df.iterrows():
                log = ActivityLog(
                    user_id=int(row['user_id']),
                    activity_type=row['activity_type'],
                    timestamp=pd.to_datetime(row['timestamp']),
                    details=str(row.get('details', ''))
                )
                db.session.add(log)
                count += 1
            db.session.commit()
            result = run_detection()
            flash(f'Uploaded {count} activity logs!', 'success')
            if result and result['alerts_generated'] > 0:
                flash(f'AI Detection: {result["alerts_generated"]} new threat(s) detected!', 'warning')
        except Exception as e:
            flash(f'Error: {str(e)}', 'danger')
        return redirect(url_for('admin.dashboard'))
    return render_template('admin/upload.html')


@admin.route('/run-detection', methods=['POST'])
@login_required
@admin_required
def run_detection_route():
    result = run_detection()
    if result:
        if result['alerts_generated'] > 0:
            flash(f'{result["alerts_generated"]} new threat(s) found.', 'warning')
        else:
            flash('No threats detected.', 'success')
    else:
        flash('Not enough data for analysis.', 'info')
    return redirect(url_for('admin.alerts'))


def run_detection():
    try:
        from utils.detector import detector
        from utils.feature_engineering import extract_features
        logs = ActivityLog.query.all()
        if len(logs) < 10:
            return None
        data = []
        for log in logs:
            data.append({
                'user_id': log.user_id,
                'activity_type': log.activity_type,
                'timestamp': log.timestamp,
                'details': log.details
            })
        df = pd.DataFrame(data)
        features_df = extract_features(df)
        if features_df.empty:
            return None
        if detector.model is None:
            detector.train(features_df)
        results = detector.predict(features_df)
        alerts_generated = 0
        for i, result in enumerate(results):
            if result['is_anomaly'] or result['risk_score'] >= 50:
                user_id = int(features_df.iloc[i]['user_id'])
                feature_date = features_df.iloc[i]['date']
                if isinstance(feature_date, str):
                    check_date = datetime.strptime(feature_date, '%Y-%m-%d').date()
                else:
                    check_date = feature_date
                start_date = datetime.combine(check_date, datetime.min.time())
                end_date = start_date + timedelta(days=1)
                existing = Alert.query.filter(
                    Alert.user_id == user_id,
                    Alert.detected_at >= start_date,
                    Alert.detected_at < end_date
                ).first()
                if not existing:
                    reasons = result['explanation'].get('reasons', [])
                    risk_level = result['explanation'].get('risk_level', 'MEDIUM')
                    explanation_text = f"RISK LEVEL: {risk_level}\n\nSuspicious behaviors:\n"
                    for r in reasons:
                        explanation_text += f"• {r}\n"
                    user = User.query.get(user_id)
                    if user:
                        explanation_text += f"\nUser: {user.username}\nDepartment: {user.department or 'N/A'}"
                    alert = Alert(
                        user_id=user_id,
                        risk_score=round(result['risk_score'], 2),
                        status='unread',
                        details=explanation_text
                    )
                    db.session.add(alert)
                    alerts_generated += 1
        db.session.commit()
        return {'alerts_generated': alerts_generated, 'activities_analyzed': len(df)}
    except Exception as e:
        print(f"Detection error: {e}")
        return None


@admin.route('/alerts')
@login_required
@admin_required
def alerts():
    all_alerts = Alert.query.order_by(Alert.detected_at.desc()).all()
    return render_template('admin/alerts.html', alerts=all_alerts)


@admin.route('/alerts/<int:alert_id>')
@login_required
@admin_required
def alert_detail(alert_id):
    alert = Alert.query.get_or_404(alert_id)
    details_text = alert.details if alert.details else 'No explanation available.'
    # Determine severity label based on risk score
    if alert.risk_score >= 70:
        severity_label = 'HIGH'
        severity_color = '#ef4444'
    elif alert.risk_score >= 40:
        severity_label = 'MEDIUM'
        severity_color = '#f59e0b'
    else:
        severity_label = 'LOW'
        severity_color = '#22c55e'

    # Recent activity of that user
    recent_activity = ActivityLog.query.filter_by(user_id=alert.user_id)\
                        .order_by(ActivityLog.timestamp.desc()).limit(20).all()
    
    # Count of user's alerts
    total_user_alerts = Alert.query.filter_by(user_id=alert.user_id).count()

    return render_template('admin/alert_detail.html',
                           alert=alert,
                           details_text=details_text,
                           severity_label=severity_label,
                           severity_color=severity_color,
                           recent_activity=recent_activity,
                           total_user_alerts=total_user_alerts)


@admin.route('/alerts/<int:alert_id>/mark-reviewed', methods=['POST'])
@login_required
@admin_required
def mark_alert_reviewed(alert_id):
    alert = Alert.query.get_or_404(alert_id)
    alert.status = 'reviewed'
    db.session.commit()
    flash(f'Alert #{alert.id} marked as reviewed.', 'success')
    return redirect(url_for('admin.alerts'))


@admin.route('/alerts/<int:alert_id>/dismiss', methods=['POST'])
@login_required
@admin_required
def dismiss_alert(alert_id):
    alert = Alert.query.get_or_404(alert_id)
    alert.status = 'dismissed'
    db.session.commit()
    flash(f'Alert #{alert.id} dismissed.', 'info')
    return redirect(url_for('admin.alerts'))


@admin.route('/clear-alerts', methods=['POST'])
@login_required
@admin_required
def clear_alerts():
    Alert.query.delete()
    db.session.commit()
    flash('All alerts cleared.', 'info')
    return redirect(url_for('admin.alerts'))