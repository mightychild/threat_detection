from datetime import datetime
from flask_login import UserMixin
from extensions import db

class User(db.Model, UserMixin):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='staff')
    department = db.Column(db.String(100), nullable=True)
    position = db.Column(db.String(100), nullable=True)
    employee_id = db.Column(db.String(20), unique=True, nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime, nullable=True)

    activity_logs = db.relationship('ActivityLog', backref='user', lazy=True)
    alerts = db.relationship('Alert', backref='user', lazy=True)
    uploaded_files = db.relationship('ProjectFile', foreign_keys='ProjectFile.uploaded_by', backref='uploader', lazy=True)
    created_projects = db.relationship('Project', foreign_keys='Project.created_by', backref='creator', lazy=True)
    file_accesses = db.relationship('FileAccess', foreign_keys='FileAccess.user_id', backref='user', lazy=True)

    def get_full_name(self):
        return self.username

    def get_initials(self):
        return self.username[0].upper() if self.username else '?'

    def __repr__(self):
        return f"User('{self.username}', '{self.role}', '{self.department}')"


class ActivityLog(db.Model):
    __tablename__ = 'activity_logs'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    activity_type = db.Column(db.String(50), nullable=False)
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    details = db.Column(db.Text, nullable=True)

    def __repr__(self):
        return f"ActivityLog(User:{self.user_id}, Type:{self.activity_type})"


class Alert(db.Model):
    __tablename__ = 'alerts'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    risk_score = db.Column(db.Float, nullable=False, default=0.0)
    status = db.Column(db.String(20), nullable=False, default='unread')
    detected_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    details = db.Column(db.Text, nullable=True)

    def __repr__(self):
        return f"Alert(User:{self.user_id}, Score:{self.risk_score}, Status:{self.status})"


class Project(db.Model):
    __tablename__ = 'projects'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    department = db.Column(db.String(100), nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    
    files = db.relationship('ProjectFile', backref='project', lazy=True)


class ProjectFile(db.Model):
    __tablename__ = 'project_files'
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    filename = db.Column(db.String(300), nullable=False)
    file_type = db.Column(db.String(50), nullable=False)
    file_size = db.Column(db.Integer, default=0)
    classification = db.Column(db.String(20), default='internal')
    uploaded_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    department = db.Column(db.String(100), nullable=False)
    file_path = db.Column(db.String(500), nullable=True)
    
    accesses = db.relationship('FileAccess', backref='file', lazy=True)


class FileAccess(db.Model):
    __tablename__ = 'file_accesses'
    id = db.Column(db.Integer, primary_key=True)
    file_id = db.Column(db.Integer, db.ForeignKey('project_files.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    action = db.Column(db.String(20), nullable=False)
    accessed_at = db.Column(db.DateTime, default=datetime.utcnow)
    ip_address = db.Column(db.String(50), nullable=True)
    is_after_hours = db.Column(db.Boolean, default=False)
    is_cross_department = db.Column(db.Boolean, default=False)
