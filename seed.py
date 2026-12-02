"""Insert a demo account and sample assignments. Run: python seed.py"""
from datetime import date, timedelta
from app import app, db, User, Task
from werkzeug.security import generate_password_hash

with app.app_context():
    db.create_all()
    email = 'demo@deadlinemate.local'
    user = User.query.filter_by(email=email).first()
    if not user:
        user = User(name='Demo Student', email=email,
                    password_hash=generate_password_hash('DemoPass123!'))
        db.session.add(user)
        db.session.commit()
    if not Task.query.filter_by(user_id=user.id).first():
        samples = [
            Task(title='Database Management assignment', subject='DBMS', description='Complete SQL queries and normalization exercises.', due_date=date.today() + timedelta(days=2), status='pending', user_id=user.id),
            Task(title='Operating Systems lab record', subject='Operating Systems', description='Finish process scheduling experiments.', due_date=date.today() + timedelta(days=5), status='in_progress', user_id=user.id),
            Task(title='Discrete Mathematics worksheet', subject='Mathematics', description='Submit graph theory problems.', due_date=date.today() - timedelta(days=1), status='pending', user_id=user.id),
            Task(title='Python mini project', subject='Programming', description='Submit the completed mini project.', due_date=date.today() - timedelta(days=3), status='completed', user_id=user.id),
        ]
        db.session.add_all(samples)
        db.session.commit()
    print('Seed complete. Login: demo@deadlinemate.local / DemoPass123!')
