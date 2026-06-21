
from app import create_app
from extensions import db, bcrypt
from models import User

def seed():
    app = create_app()
    with app.app_context():
        db.create_all()

        # Only create admin if not exists
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin',
                email='admin@threatguard.com',
                phone='+234-800-000-0001',
                password_hash=bcrypt.generate_password_hash('admin123').decode('utf-8'),
                role='admin',
                department='IT Security',
                position='Security Administrator',
                employee_id='EMP-001',
                is_active=True
            )
            db.session.add(admin)
            db.session.commit()
            print("✓ Admin user created")
        else:
            print("Admin already exists.")

        print("\n" + "=" * 55)
        print("  DATABASE SEEDED")
        print("=" * 55)
        print("  Admin  →  username: admin  |  password: admin123")
        print("=" * 55)

if __name__ == '__main__':
    seed()
