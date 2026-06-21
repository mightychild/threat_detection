from flask import Flask
from config import Config
from extensions import db, login_manager, bcrypt

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    bcrypt.init_app(app)

    # Login manager config
    login_manager.login_view = 'auth.login'
    login_manager.login_message_category = 'info'

    # Import models
    from models import User, ActivityLog, Alert, Project, ProjectFile, FileAccess

    # User loader
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Register blueprints
    from routes.auth import auth
    from routes.admin import admin
    from routes.staff import staff

    app.register_blueprint(auth)
    app.register_blueprint(admin)
    app.register_blueprint(staff)

    # Create tables
    with app.app_context():
        db.create_all()

    return app
