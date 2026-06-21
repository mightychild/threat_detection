from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from functools import wraps
from extensions import db, bcrypt
from models import User, ActivityLog, Alert

# Create blueprints
main_routes = Blueprint('main', __name__)
auth_routes = Blueprint('auth', __name__)
admin_routes = Blueprint('admin', __name__)
staff_routes = Blueprint('staff', __name__)


# ---------- DECORATORS ----------
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Access denied. Admin privileges required.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function


# ---------- MAIN ROUTES ----------
@main_routes.route('/')
def index():
    return redirect(url_for('auth.login'))


# ---------- AUTH ROUTES ----------
@auth_routes.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('admin.dashboard'))
        else:
            return redirect(url_for('staff.dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and bcrypt.check_password_hash(user.password_hash, password):
            login_user(user)
            flash(f'Welcome back, {user.username}!', 'success')
            
            if user.role == 'admin':
                return redirect(url_for('admin.dashboard'))
            else:
                return redirect(url_for('staff.dashboard'))
        else:
            flash('Login failed. Check username and password.', 'danger')
    
    return render_template('login.html')


@auth_routes.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))


# ---------- ADMIN ROUTES ----------
@admin_routes.route('/dashboard')
@login_required
@admin_required
def dashboard():
    total_users = User.query.filter(User.role == 'staff').count()
    total_alerts = Alert.query.count()
    unread_alerts = Alert.query.filter_by(status='unread').count()
    recent_alerts = Alert.query.order_by(Alert.detected_at.desc()).limit(5).all()
    
    return render_template('admin/dashboard.html',
                           total_users=total_users,
                           total_alerts=total_alerts,
                           unread_alerts=unread_alerts,
                           recent_alerts=recent_alerts)


@admin_routes.route('/users')
@login_required
@admin_required
def users():
    all_users = User.query.filter(User.role == 'staff').order_by(User.created_at.desc()).all()
    return render_template('admin/users.html', users=all_users)


@admin_routes.route('/users/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_user():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        department = request.form.get('department')
        
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            flash('Username already exists!', 'danger')
            return redirect(url_for('admin.add_user'))
        
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        new_user = User(
            username=username,
            email=email,
            password_hash=hashed_password,
            role='staff',
            department=department,
            created_by=current_user.id
        )
        
        db.session.add(new_user)
        db.session.commit()
        
        flash(f'Staff user {username} added successfully!', 'success')
        return redirect(url_for('admin.users'))
    
    return render_template('admin/add_user.html')


@admin_routes.route('/alerts')
@login_required
@admin_required
def alerts():
    all_alerts = Alert.query.order_by(Alert.detected_at.desc()).all()
    return render_template('admin/alerts.html', alerts=all_alerts)


# ---------- STAFF ROUTES ----------
@staff_routes.route('/dashboard')
@login_required
def dashboard():
    return render_template('staff/dashboard.html')