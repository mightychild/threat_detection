
from app import create_app
from extensions import db
from models import User, Project

def seed_organization():
    app = create_app()
    with app.app_context():
        db.create_all()

        # Only create if no projects exist
        if Project.query.count() == 0:
            projects = [
                # HR
                {'name': 'Employee Records', 'description': 'Employee personal info and records', 'department': 'Human Resources'},
                {'name': 'Recruitment', 'description': 'Job postings and candidate applications', 'department': 'Human Resources'},
                {'name': 'HR Policies', 'description': 'Company policies and handbooks', 'department': 'Human Resources'},
                # Finance
                {'name': 'Financial Reports', 'description': 'Quarterly reports, P&L, balance sheets', 'department': 'Finance'},
                {'name': 'Banking & Accounts', 'description': 'Bank details and transaction logs', 'department': 'Finance'},
                {'name': 'Budget Planning', 'description': 'Annual budget and expense tracking', 'department': 'Finance'},
                # IT
                {'name': 'Network Infrastructure', 'description': 'Network diagrams and server configs', 'department': 'IT'},
                {'name': 'Security', 'description': 'Security policies and audit logs', 'department': 'IT'},
                # Marketing
                {'name': 'Campaigns', 'description': 'Marketing campaigns and strategies', 'department': 'Marketing'},
                {'name': 'Social Media', 'description': 'Social media content calendar', 'department': 'Marketing'},
                # Operations
                {'name': 'Inventory', 'description': 'Inventory and supply chain reports', 'department': 'Operations'},
                {'name': 'Vendor Contracts', 'description': 'Vendor agreements and contracts', 'department': 'Operations'},
                # Legal
                {'name': 'Legal Documents', 'description': 'Contracts and legal case files', 'department': 'Legal'},
                {'name': 'Compliance', 'description': 'Regulatory compliance documents', 'department': 'Legal'},
                # Management
                {'name': 'Strategy', 'description': 'Company strategy and executive decisions', 'department': 'Management'},
            ]

            for p in projects:
                # assign creator as admin (id=1)
                project = Project(
                    name=p['name'],
                    description=p['description'],
                    department=p['department'],
                    created_by=1,
                    is_active=True
                )
                db.session.add(project)

            db.session.commit()
            print(f"✓ {len(projects)} empty project folders created.")
        else:
            print("Projects already exist.")

if __name__ == '__main__':
    seed_organization()
