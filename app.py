import os
from datetime import date, datetime, timedelta
from functools import wraps
from io import BytesIO

from apscheduler.schedulers.background import BackgroundScheduler
from cachetools import TTLCache
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_file
from flask_jwt_extended import JWTManager, create_access_token, get_jwt_identity, jwt_required
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

load_dotenv()
app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-only-change-me')
app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET_KEY', 'dev-jwt-only-change-me')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///deadlinemate.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
jwt = JWTManager(app)
dashboard_cache = TTLCache(maxsize=256, ttl=60)
scheduler = BackgroundScheduler(daemon=True)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    tasks = db.relationship('Task', backref='owner', lazy=True, cascade='all, delete-orphan')
    notifications = db.relationship('Notification', backref='owner', lazy=True, cascade='all, delete-orphan')


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    subject = db.Column(db.String(100), nullable=False, default='General')
    description = db.Column(db.Text, nullable=True)
    due_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default='pending')
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)

    def as_dict(self):
        return {'id': self.id, 'title': self.title, 'subject': self.subject,
                'description': self.description, 'due_date': self.due_date.isoformat(),
                'status': self.status, 'created_at': self.created_at.isoformat() + 'Z'}


class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    message = db.Column(db.String(255), nullable=False)
    task_id = db.Column(db.Integer, db.ForeignKey('task.id'), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)


def invalidate_dashboard(user_id):
    dashboard_cache.pop(user_id, None)


def parse_due_date(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def run_deadline_check():
    """Create one reminder per task when it is due within the next 24 hours."""
    with app.app_context():
        today = date.today()
        tomorrow = today + timedelta(days=1)
        tasks = Task.query.filter(Task.status != 'completed', Task.due_date >= today,
                                  Task.due_date <= tomorrow).all()
        created = 0
        for task in tasks:
            existing = Notification.query.filter_by(user_id=task.user_id, task_id=task.id).filter(
                Notification.message == f"Reminder: '{task.title}' is due on {task.due_date.isoformat()}."
            ).first()
            if not existing:
                db.session.add(Notification(
                    user_id=task.user_id, task_id=task.id,
                    message=f"Reminder: '{task.title}' is due on {task.due_date.isoformat()}."
                ))
                created += 1
        if created:
            db.session.commit()


@app.get('/api/health')
def health():
    return jsonify({'status': 'ok', 'service': 'DeadlineMate API'})


@app.post('/api/auth/register')
def register():
    data = request.get_json(silent=True) or {}
    name, email, password = data.get('name', '').strip(), data.get('email', '').strip().lower(), data.get('password', '')
    if not name or not email or len(password) < 8:
        return jsonify({'error': 'Name and email are required; password must be at least 8 characters.'}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'An account with this email already exists.'}), 409
    user = User(name=name, email=email, password_hash=generate_password_hash(password))
    db.session.add(user)
    db.session.commit()
    return jsonify({'message': 'Account created successfully.', 'user': {'id': user.id, 'name': user.name, 'email': user.email}}), 201


@app.post('/api/auth/login')
def login():
    data = request.get_json(silent=True) or {}
    email, password = data.get('email', '').strip().lower(), data.get('password', '')
    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({'error': 'Invalid email or password.'}), 401
    token = create_access_token(identity=str(user.id))
    return jsonify({'access_token': token, 'user': {'id': user.id, 'name': user.name, 'email': user.email}}), 200


def current_user_id():
    return int(get_jwt_identity())


@app.route('/api/tasks', methods=['GET', 'POST'])
@jwt_required()
def tasks_collection():
    uid = current_user_id()
    if request.method == 'GET':
        query = Task.query.filter_by(user_id=uid)
        status = request.args.get('status')
        if status:
            if status not in ('pending', 'in_progress', 'completed'):
                return jsonify({'error': 'Invalid status filter.'}), 400
            query = query.filter_by(status=status)
        return jsonify({'tasks': [task.as_dict() for task in query.order_by(Task.due_date.asc()).all()]}), 200

    data = request.get_json(silent=True) or {}
    title = data.get('title', '').strip()
    due_date = parse_due_date(data.get('due_date'))
    status = data.get('status', 'pending')
    if not title or not due_date:
        return jsonify({'error': 'A title and valid due_date (YYYY-MM-DD) are required.'}), 400
    if status not in ('pending', 'in_progress', 'completed'):
        return jsonify({'error': 'Status must be pending, in_progress, or completed.'}), 400
    task = Task(title=title, subject=data.get('subject', 'General').strip() or 'General',
                description=data.get('description', ''), due_date=due_date, status=status, user_id=uid)
    db.session.add(task)
    db.session.commit()
    invalidate_dashboard(uid)
    return jsonify({'message': 'Task created.', 'task': task.as_dict()}), 201


@app.route('/api/tasks/<int:task_id>', methods=['GET', 'PUT', 'DELETE'])
@jwt_required()
def task_detail(task_id):
    uid = current_user_id()
    task = Task.query.filter_by(id=task_id, user_id=uid).first()
    if not task:
        return jsonify({'error': 'Task not found.'}), 404
    if request.method == 'GET':
        return jsonify({'task': task.as_dict()}), 200
    if request.method == 'DELETE':
        db.session.delete(task)
        db.session.commit()
        invalidate_dashboard(uid)
        return jsonify({'message': 'Task deleted.'}), 200

    data = request.get_json(silent=True) or {}
    if 'title' in data:
        if not data['title'].strip():
            return jsonify({'error': 'Title cannot be empty.'}), 400
        task.title = data['title'].strip()
    if 'subject' in data:
        task.subject = data['subject'].strip() or 'General'
    if 'description' in data:
        task.description = data['description']
    if 'due_date' in data:
        parsed = parse_due_date(data['due_date'])
        if not parsed:
            return jsonify({'error': 'due_date must use YYYY-MM-DD.'}), 400
        task.due_date = parsed
    if 'status' in data:
        if data['status'] not in ('pending', 'in_progress', 'completed'):
            return jsonify({'error': 'Invalid status.'}), 400
        task.status = data['status']
    db.session.commit()
    invalidate_dashboard(uid)
    return jsonify({'message': 'Task updated.', 'task': task.as_dict()}), 200


@app.get('/api/dashboard')
@jwt_required()
def dashboard():
    uid = current_user_id()
    if uid in dashboard_cache:
        result = dict(dashboard_cache[uid])
        result['cached'] = True
        return jsonify(result), 200
    all_tasks = Task.query.filter_by(user_id=uid).all()
    today = date.today()
    result = {
        'total': len(all_tasks),
        'pending': sum(t.status == 'pending' for t in all_tasks),
        'in_progress': sum(t.status == 'in_progress' for t in all_tasks),
        'completed': sum(t.status == 'completed' for t in all_tasks),
        'overdue': sum(t.status != 'completed' and t.due_date < today for t in all_tasks),
        'upcoming': sum(t.status != 'completed' and today <= t.due_date <= today + timedelta(days=7) for t in all_tasks),
        'cached': False
    }
    dashboard_cache[uid] = dict(result)
    return jsonify(result), 200


@app.get('/api/reports/progress.pdf')
@jwt_required()
def progress_report():
    uid = current_user_id()
    user = db.session.get(User, uid)
    tasks = Task.query.filter_by(user_id=uid).order_by(Task.due_date.asc()).all()
    counts = {'Pending': 0, 'In progress': 0, 'Completed': 0}
    for task in tasks:
        counts[{'pending': 'Pending', 'in_progress': 'In progress', 'completed': 'Completed'}[task.status]] += 1
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    story = [Paragraph('DeadlineMate - Academic Progress Report', styles['Title']),
             Paragraph(f"Student: {user.name} ({user.email})", styles['Normal']),
             Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles['Normal']), Spacer(1, 16)]
    summary = [['Metric', 'Count'], ['Total tasks', str(len(tasks))]] + [[k, str(v)] for k, v in counts.items()]
    summary_table = Table(summary, colWidths=[250, 120])
    summary_table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#174c4c')),
                                       ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                                       ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                                       ('PADDING', (0, 0), (-1, -1), 7)]))
    story += [summary_table, Spacer(1, 18), Paragraph('Assignment details', styles['Heading2'])]
    rows = [['Title', 'Subject', 'Due date', 'Status']]
    rows += [[t.title[:35], t.subject[:22], t.due_date.isoformat(), t.status.replace('_', ' ')] for t in tasks]
    detail_table = Table(rows, repeatRows=1, colWidths=[160, 100, 90, 100])
    detail_table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#174c4c')),
                                      ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                                      ('GRID', (0, 0), (-1, -1), 0.4, colors.grey),
                                      ('FONTSIZE', (0, 0), (-1, -1), 8),
                                      ('PADDING', (0, 0), (-1, -1), 5)]))
    story.append(detail_table)
    doc.build(story)
    buffer.seek(0)
    return send_file(buffer, mimetype='application/pdf', as_attachment=True,
                     download_name='deadlinemate_progress_report.pdf')


@app.get('/api/notifications')
@jwt_required()
def notifications():
    uid = current_user_id()
    items = Notification.query.filter_by(user_id=uid).order_by(Notification.created_at.desc()).all()
    return jsonify({'notifications': [{'id': n.id, 'message': n.message, 'is_read': n.is_read,
                                       'created_at': n.created_at.isoformat() + 'Z'} for n in items]}), 200


@app.post('/api/notifications/<int:notification_id>/read')
@jwt_required()
def mark_notification_read(notification_id):
    item = Notification.query.filter_by(id=notification_id, user_id=current_user_id()).first()
    if not item:
        return jsonify({'error': 'Notification not found.'}), 404
    item.is_read = True
    db.session.commit()
    return jsonify({'message': 'Notification marked as read.'}), 200


@app.cli.command('init-db')
def init_db_command():
    db.create_all()
    print('Database tables created.')


@app.cli.command('check-deadlines')
def check_deadlines_command():
    run_deadline_check()
    print('Deadline check completed.')


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    if os.getenv('ENABLE_SCHEDULER', 'true').lower() == 'true' and not scheduler.running:
        scheduler.add_job(run_deadline_check, 'interval', hours=6, id='deadline-check', replace_existing=True)
        scheduler.start()
    app.run(host='127.0.0.1', port=int(os.getenv('PORT', '5000')), debug=os.getenv('FLASK_DEBUG', 'false').lower() == 'true')
