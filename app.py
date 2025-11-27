import os
import sqlite3
import json
import time
from datetime import datetime
from flask import Flask, render_template, request, jsonify, current_app, send_from_directory, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_socketio import SocketIO, emit, join_room, leave_room
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from sqlalchemy import text
from PIL import Image

# --- Configuration ---
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'default_dev_key_nekoashira')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///catlan.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB

# Ensure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Use threading mode for better compatibility in dev/windows environments
# (Eventlet can be tricky with some configurations)
async_mode = 'threading'

socketio = SocketIO(app, async_mode=async_mode, cors_allowed_origins="*")

# --- Helpers ---
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def save_image(file_storage, subfolder=''):
    if not file_storage or not allowed_file(file_storage.filename):
        return None

    filename = secure_filename(f"{int(time.time())}_{file_storage.filename}")
    path = os.path.join(app.config['UPLOAD_FOLDER'], subfolder, filename)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    file_storage.save(path)

    # Return web-accessible path
    return f"/static/uploads/{subfolder}/{filename}" if subfolder else f"/static/uploads/{filename}"

# --- Models ---
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), default='user')  # 'admin', 'super_admin'
    avatar_url = db.Column(db.String(200))

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self):
        return self.role in ['admin', 'super_admin']

    @property
    def is_super_admin(self):
        return self.role == 'super_admin'

class Staff(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(50)) # Photographer, Makeup Artist
    bio = db.Column(db.Text)
    avatar_url = db.Column(db.String(200))

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'role': self.role,
            'bio': self.bio,
            'avatar_url': self.avatar_url or '/static/placeholder.png'
        }

class Portfolio(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    image_url = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'image_url': self.image_url,
            'category': self.category
        }

class ScheduleEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime)
    description = db.Column(db.Text)
    photographer_id = db.Column(db.Integer, db.ForeignKey('staff.id'), nullable=True)
    model_name = db.Column(db.String(100))
    role_play_name = db.Column(db.String(100))
    qq_contact = db.Column(db.String(50))
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))

    photographer = db.relationship('Staff', backref='schedules')

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'start': self.start_time.isoformat(),
            'end': self.end_time.isoformat() if self.end_time else None,
            'description': self.description,
            'photographer_name': self.photographer.name if self.photographer else 'Unknown',
            'model_name': self.model_name,
            'role_play_name': self.role_play_name,
            'qq_contact': self.qq_contact
        }

class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender = db.Column(db.String(50))
    content = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    is_admin = db.Column(db.Boolean, default=False)

    def to_dict(self):
        return {
            'sender': self.sender,
            'content': self.content,
            'timestamp': self.timestamp.strftime('%H:%M'),
            'is_admin': self.is_admin
        }

class SiteConfig(db.Model):
    key = db.Column(db.String(50), primary_key=True)
    value = db.Column(db.Text)

# --- Migration ---
def check_and_migrate_db():
    with app.app_context():
        db.create_all()
        inspector = db.inspect(db.engine)

        # User table migration
        user_columns = [col['name'] for col in inspector.get_columns('user')]
        if 'avatar_url' not in user_columns:
            with db.engine.connect() as conn:
                conn.execute(text("ALTER TABLE user ADD COLUMN avatar_url VARCHAR(200)"))
                conn.commit()

        # Schedule table migration
        schedule_columns = [col['name'] for col in inspector.get_columns('schedule_event')]
        new_fields = {
            'photographer_id': 'INTEGER REFERENCES staff(id)',
            'model_name': 'VARCHAR(100)',
            'role_play_name': 'VARCHAR(100)',
            'qq_contact': 'VARCHAR(50)'
        }
        with db.engine.connect() as conn:
            for col, type_ in new_fields.items():
                if col not in schedule_columns:
                    conn.execute(text(f"ALTER TABLE schedule_event ADD COLUMN {col} {type_}"))
                    conn.commit()

        # Create default Super Admin if not exists
        if not User.query.filter_by(role='super_admin').first():
            print("Creating default super_admin...")
            admin = User(username='admin', role='super_admin')
            admin.set_password('admin123') # Change this in production!
            db.session.add(admin)
            db.session.commit()

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

check_and_migrate_db()

# --- Routes: Public ---

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/services')
def services():
    return render_template('services.html')

@app.route('/gallery')
def gallery():
    portfolio_items = Portfolio.query.order_by(Portfolio.created_at.desc()).all()
    return render_template('gallery.html', items=portfolio_items)

@app.route('/about')
def about():
    about_text = SiteConfig.query.get('about_us_text')
    about_qr = SiteConfig.query.get('about_us_qr')
    return render_template('about.html',
                           text=about_text.value if about_text else "Welcome to NekoAshira Studio.",
                           qr=about_qr.value if about_qr else None)

# --- Routes: Auth ---

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('admin_dashboard'))
        flash('Invalid username or password')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

# --- Routes: Admin ---

@app.route('/admin')
@login_required
def admin_dashboard():
    if not current_user.is_admin:
        return redirect(url_for('index'))
    return render_template('admin_dashboard.html')

# --- API: Staff ---
@app.route('/api/staff', methods=['GET', 'POST'])
@login_required
def api_staff():
    if request.method == 'GET':
        staff = Staff.query.all()
        return jsonify([s.to_dict() for s in staff])

    if request.method == 'POST':
        if not current_user.is_admin:
            return jsonify({'error': 'Unauthorized'}), 401

        name = request.form.get('name')
        role = request.form.get('role')
        bio = request.form.get('bio')
        avatar = request.files.get('avatar')

        avatar_url = save_image(avatar, 'avatars')

        new_staff = Staff(name=name, role=role, bio=bio, avatar_url=avatar_url)
        db.session.add(new_staff)
        db.session.commit()
        return jsonify(new_staff.to_dict())

@app.route('/api/staff/<int:id>', methods=['DELETE'])
@login_required
def delete_staff(id):
    if not current_user.is_admin:
        return jsonify({'error': 'Unauthorized'}), 401

    staff = Staff.query.get_or_404(id)
    db.session.delete(staff)
    db.session.commit()
    return jsonify({'success': True})

# --- API: Portfolio ---
@app.route('/api/portfolio', methods=['POST'])
@login_required
def upload_portfolio():
    if not current_user.is_admin:
        return jsonify({'error': 'Unauthorized'}), 401

    if 'file' not in request.files:
        return jsonify({'error': 'No file'}), 400
    file = request.files['file']
    category = request.form.get('category', 'general')

    url = save_image(file, 'portfolio')
    if url:
        item = Portfolio(image_url=url, category=category)
        db.session.add(item)
        db.session.commit()
        return jsonify(item.to_dict())
    return jsonify({'error': 'Upload failed'}), 500

@app.route('/api/portfolio/<int:id>', methods=['DELETE'])
@login_required
def delete_portfolio(id):
    if not current_user.is_admin:
        return jsonify({'error': 'Unauthorized'}), 401

    item = Portfolio.query.get_or_404(id)
    # Optional: Delete file from disk
    db.session.delete(item)
    db.session.commit()
    return jsonify({'success': True})

# --- API: Schedule ---
@app.route('/api/schedule', methods=['GET', 'POST'])
def api_schedule():
    if request.method == 'GET':
        start = request.args.get('start')
        end = request.args.get('end')
        # Filter by date range if provided (iso strings)
        query = ScheduleEvent.query
        if start: query = query.filter(ScheduleEvent.start_time >= datetime.fromisoformat(start))
        if end: query = query.filter(ScheduleEvent.end_time <= datetime.fromisoformat(end))
        events = query.all()
        return jsonify([e.to_dict() for e in events])

    if request.method == 'POST':
        if not current_user.is_authenticated or not current_user.is_admin:
             return jsonify({'error': 'Unauthorized'}), 401

        data = request.json
        event = ScheduleEvent(
            title=data.get('title'),
            start_time=datetime.fromisoformat(data.get('start')),
            end_time=datetime.fromisoformat(data.get('end')) if data.get('end') else None,
            description=data.get('description'),
            photographer_id=data.get('photographer_id'),
            model_name=data.get('model_name'),
            role_play_name=data.get('role_play_name'),
            qq_contact=data.get('qq_contact'),
            created_by=current_user.id
        )
        db.session.add(event)
        db.session.commit()
        return jsonify(event.to_dict())

# --- API: CMS ---
@app.route('/api/cms/about', methods=['GET', 'POST'])
def api_cms_about():
    if request.method == 'GET':
        text_conf = SiteConfig.query.get('about_us_text')
        qr_conf = SiteConfig.query.get('about_us_qr')
        return jsonify({
            'text': text_conf.value if text_conf else '',
            'qr': qr_conf.value if qr_conf else ''
        })

    if request.method == 'POST':
        if not current_user.is_authenticated or not current_user.is_super_admin:
            return jsonify({'error': 'Unauthorized'}), 401

        text_val = request.form.get('text')
        qr_file = request.files.get('qr')

        # Update Text
        t_conf = SiteConfig.query.get('about_us_text') or SiteConfig(key='about_us_text')
        t_conf.value = text_val
        db.session.add(t_conf)

        # Update QR if provided
        if qr_file:
            url = save_image(qr_file, 'cms')
            q_conf = SiteConfig.query.get('about_us_qr') or SiteConfig(key='about_us_qr')
            q_conf.value = url
            db.session.add(q_conf)

        db.session.commit()
        return jsonify({'success': True})

# --- SocketIO Chat ---
@socketio.on('connect')
def handle_connect():
    # Send last 50 messages
    messages = ChatMessage.query.order_by(ChatMessage.timestamp.desc()).limit(50).all()
    # Reverse to show oldest first
    for msg in reversed(messages):
        emit('message', msg.to_dict())

@socketio.on('send_message')
def handle_message(data):
    content = data.get('msg')
    sender = "Guest"
    is_admin = False

    if current_user.is_authenticated:
        sender = current_user.username
        is_admin = current_user.is_admin

    msg = ChatMessage(sender=sender, content=content, is_admin=is_admin)
    db.session.add(msg)
    db.session.commit()

    emit('message', msg.to_dict(), broadcast=True)

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True, allow_unsafe_werkzeug=True)
