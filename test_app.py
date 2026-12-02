import pytest
from app import app, db, User, Task
from werkzeug.security import generate_password_hash
from datetime import date, timedelta

@pytest.fixture()
def client():
    app.config.update(TESTING=True, SQLALCHEMY_DATABASE_URI='sqlite://',
                      JWT_SECRET_KEY='test-secret', SECRET_KEY='test-secret')
    with app.app_context():
        db.drop_all(); db.create_all()
        user = User(name='Test Student', email='test@example.com', password_hash=generate_password_hash('Password123'))
        db.session.add(user); db.session.commit()
    with app.test_client() as client:
        yield client
    with app.app_context():
        db.session.remove(); db.drop_all()

def auth_header(client):
    response = client.post('/api/auth/login', json={'email': 'test@example.com', 'password': 'Password123'})
    return {'Authorization': f"Bearer {response.json['access_token']}"}

def test_health(client):
    response = client.get('/api/health')
    assert response.status_code == 200
    assert response.json['status'] == 'ok'

def test_register_validation(client):
    response = client.post('/api/auth/register', json={'name': 'A', 'email': 'a@example.com', 'password': 'short'})
    assert response.status_code == 400

def test_protected_route_rejects_anonymous_user(client):
    assert client.get('/api/tasks').status_code == 401

def test_create_and_list_task(client):
    headers = auth_header(client)
    response = client.post('/api/tasks', headers=headers, json={
        'title': 'Capstone report', 'subject': 'Internship',
        'due_date': (date.today() + timedelta(days=3)).isoformat()})
    assert response.status_code == 201
    assert client.get('/api/tasks', headers=headers).json['tasks'][0]['title'] == 'Capstone report'

def test_user_cannot_access_another_users_task(client):
    headers = auth_header(client)
    with app.app_context():
        other = User(name='Other Student', email='other@example.com', password_hash=generate_password_hash('Password123'))
        db.session.add(other); db.session.commit()
        task = Task(title='Private task', subject='Test', due_date=date.today(), user_id=other.id)
        db.session.add(task); db.session.commit()
        other_task_id = task.id
    response = client.get(f'/api/tasks/{other_task_id}', headers=headers)
    assert response.status_code == 404
