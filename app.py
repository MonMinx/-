
import os
import uuid
import logging
from datetime import datetime
from flask import Flask, request, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from flask_cors import CORS
from PIL import Image
from flask_socketio import SocketIO, emit
from sqlalchemy import text

# --- 核心配置 ---
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DEFAULT_AVATAR = '/static/placeholder.png'

# Setup logging
logging.basicConfig(filename='chat.log', level=logging.INFO,
                    format='%(asctime)s %(levelname)s: %(message)s')

# 设置 static_folder 为当前目录，以便能直接访问 index.html
app = Flask(__name__, static_url_path='', static_folder=BASE_DIR)
app.secret_key = os.environ.get('SECRET_KEY', 'neko-studio-production-secret-key-2025')

UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'catlan.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 32 * 1024 * 1024 # 32MB Limit
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

CORS(app)
# Use threading async_mode for Windows compatibility
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')
db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)

# --- 路由: 提供首页 ---
@app.route('/')
def index():
    return send_file('index.html')

# --- 工具函数 ---
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def process_image(file_storage, save_path):
    try:
        img = Image.open(file_storage)
        if img.mode in ("RGBA", "P"): img = img.convert("RGB")

        max_width = 1920
        if img.width > max_width:
            ratio = max_width / float(img.width)
            new_height = int((float(img.height) * float(ratio)))
            img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)

        img.save(save_path, format='JPEG', quality=85, optimize=True)
        return True
    except Exception as e:
        print(f"Image Error: {e}")
        return False

# --- 数据库模型 ---
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), default='user')
    avatar_url = db.Column(db.String(200), default='')

# ... (All other models remain the same) ...
class SiteContent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(50), unique=True)
    value = db.Column(db.Text)

class Schedule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(50))
    studio = db.Column(db.String(50))
    date = db.Column(db.String(20))
    time_slot = db.Column(db.String(50))
    photographer = db.Column(db.String(50))
    model_name = db.Column(db.String(50))
    qq_number = db.Column(db.String(20))
    role_name = db.Column(db.String(50))
    created_at = db.Column(db.String(50))

class Photo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(200), nullable=False)
    uploader_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    uploader_name = db.Column(db.String(80))
    status = db.Column(db.String(20), default='pending')
    category = db.Column(db.String(50), default='general')
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    price = db.Column(db.String(50))
    description = db.Column(db.Text)

class Gear(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    type = db.Column(db.String(50)) # Camera, Lens, Light
    specs = db.Column(db.String(200))

class Photographer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80))
    bio = db.Column(db.Text)
    avatar_url = db.Column(db.String(200))

class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200))
    content = db.Column(db.Text)
    image_url = db.Column(db.String(300))
    date = db.Column(db.String(20)) # YYYY-MM-DD

class Guestbook(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80))
    content = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80))
    avatar = db.Column(db.String(200))
    message = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def init_site_data():
    defaults = { 'hero_title': '猫 岚 摄 影', 'hero_image_url': '', 'compare_before_url': '', 'compare_after_url': '' }
    for key, val in defaults.items():
        if not SiteContent.query.filter_by(key=key).first():
            db.session.add(SiteContent(key=key, value=val))
    if not User.query.filter_by(role='super_admin').first():
        hashed = generate_password_hash('boss888')
        boss = User(username='boss', password_hash=hashed, role='super_admin')
        db.session.add(boss)
    db.session.commit()

def check_and_migrate_db():
    """
    Universally compatible database migration script.
    This function uses raw SQL PRAGMA statements to inspect table info,
    making it independent of the SQLAlchemy inspection API version.
    """
    print("--- Running Database Migration Check ---")
    try:
        with db.engine.begin() as conn:
            # Helper function to check for a column
            def column_exists(table_name, column_name):
                try:
                    result = conn.execute(text(f"PRAGMA table_info({table_name})"))
                    for column in result:
                        if column[1] == column_name:
                            return True
                    return False
                except Exception:
                    # If the table doesn't exist, the column doesn't either.
                    return False

            # Migrate User table
            if not column_exists('user', 'avatar_url'):
                print("MIGRATING: Adding 'avatar_url' to 'user' table...")
                conn.execute(text("ALTER TABLE user ADD COLUMN avatar_url VARCHAR(200) DEFAULT ''"))
                print("... 'user' table migration complete.")
            else:
                print("SCHEMA OK: 'user.avatar_url' column already exists.")

            # Migrate Photographer table
            if not column_exists('photographer', 'avatar_url'):
                print("MIGRATING: Adding 'avatar_url' to 'photographer' table...")
                conn.execute(text("ALTER TABLE photographer ADD COLUMN avatar_url VARCHAR(200) DEFAULT ''"))
                print("... 'photographer' table migration complete.")
            else:
                print("SCHEMA OK: 'photographer.avatar_url' column already exists.")

    except Exception as e:
        print(f"DATABASE MIGRATION FAILED: {e}")
    print("--- Database Migration Check Finished ---")


# --- API 接口 ---

@app.route('/api/check_session', methods=['GET'])
def check_session():
    if current_user.is_authenticated:
        return jsonify({
            'is_login': True,
            'username': current_user.username,
            'role': current_user.role,
            'avatar_url': current_user.avatar_url or DEFAULT_AVATAR
        })
    return jsonify({'is_login': False})

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    user = User.query.filter_by(username=data['username']).first()
    if user and check_password_hash(user.password_hash, data['password']):
        login_user(user)
        return jsonify({
            'message': '登录成功',
            'role': user.role,
            'username': user.username,
            'avatar_url': user.avatar_url or DEFAULT_AVATAR
        })
    return jsonify({'message': '用户名或密码错误'}), 401

# --- SocketIO Chat ---
@socketio.on('connect')
def handle_connect():
    logging.info('Client connected')
    try:
        msgs = ChatMessage.query.order_by(ChatMessage.timestamp.desc()).limit(50).all()
        history = [{'username': m.username, 'avatar': m.avatar or DEFAULT_AVATAR, 'message': m.message} for m in reversed(msgs)]
        emit('history', history)
    except Exception as e:
        logging.error(f"History Error: {e}")

@socketio.on('message')
def handle_message(data):
    user_avatar = data.get('avatar', '') or DEFAULT_AVATAR
    try:
        msg = ChatMessage(username=data.get('username', 'Guest'), avatar=user_avatar, message=data.get('message', ''))
        db.session.add(msg)
        db.session.commit()
    except Exception as e:
        logging.error(f"Chat Save Error: {e}")

    emit('message', {
        'username': data.get('username', 'Guest'),
        'avatar': user_avatar,
        'message': data.get('message', '')
    }, broadcast=True)

# --- Photographer APIs ---
@app.route('/api/photographers', methods=['GET'])
def get_photographers():
    ps = Photographer.query.all()
    return jsonify([{'id': p.id, 'name': p.name, 'bio': p.bio or '', 'avatar_url': p.avatar_url or DEFAULT_AVATAR} for p in ps])

# ... (All other routes and functions remain the same) ...
@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    if User.query.filter_by(username=data['username']).first():
        return jsonify({'message': '用户名已存在'}), 400
    hashed = generate_password_hash(data['password'])
    db.session.add(User(username=data['username'], password_hash=hashed, role='user'))
    db.session.commit()
    return jsonify({'message': '注册成功，请登录'})

@app.route('/api/update_profile', methods=['POST'])
@login_required
def update_profile():
    data = request.json
    user = db.session.get(User, current_user.id)
    if 'avatar_url' in data:
        user.avatar_url = data['avatar_url']
    db.session.commit()
    return jsonify({'message': '更新成功'})

@app.route('/api/logout')
@login_required
def logout():
    logout_user()
    return jsonify({'message': 'Bye'})

@app.route('/api/upload', methods=['POST'])
@login_required
def upload_file():
    if 'file' not in request.files: return jsonify({'message': '无文件'}), 400
    file = request.files['file']
    if file.filename == '': return jsonify({'message': '文件名为空'}), 400

    if file and allowed_file(file.filename):
        try:
            unique_filename = f"{uuid.uuid4().hex}.jpg"
            save_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
            if not process_image(file, save_path): return jsonify({'message': '处理失败'}), 500

            url = f'/static/uploads/{unique_filename}'
            if request.form.get('type') == 'gallery':
                category = request.form.get('category', 'general')
                new_photo = Photo(filename=unique_filename, uploader_id=current_user.id, uploader_name=current_user.username, status='pending', category=category)
                db.session.add(new_photo)
                db.session.commit()
                return jsonify({'message': '上传成功，待审核', 'url': url})
            return jsonify({'message': '上传成功', 'url': url})
        except Exception as e:
            return jsonify({'message': str(e)}), 500
    return jsonify({'message': '格式不支持'}), 400

@app.route('/api/gallery', methods=['GET'])
def get_gallery():
    photos = Photo.query.filter_by(status='approved').order_by(Photo.timestamp.desc()).all()
    return jsonify([{
        'id': p.id,
        'url': f'/static/uploads/{p.filename}',
        'uploader': p.uploader_name or 'Unknown',
        'category': p.category or 'general'
    } for p in photos])

@app.route('/api/gallery/<int:id>', methods=['DELETE'])
@login_required
def delete_gallery_photo(id):
    if current_user.role not in ['admin', 'super_admin']: return jsonify({'message': '403'}), 403
    photo = db.session.get(Photo, id)
    if photo:
        db.session.delete(photo)
        db.session.commit()
        return jsonify({'message': '已删除'})
    return jsonify({'message': '未找到'}), 404

@app.route('/api/schedule', methods=['GET'])
def get_schedule():
    schedules = Schedule.query.order_by(Schedule.date.desc(), Schedule.time_slot.asc()).all()
    return jsonify([{ 'id': s.id, 'type': s.type, 'studio': s.studio, 'date': s.date, 'time_slot': s.time_slot, 'photographer': s.photographer, 'model_name': s.model_name, 'qq_number': s.qq_number, 'role_name': s.role_name, 'created_at': s.created_at } for s in schedules])

@app.route('/api/admin/schedule', methods=['POST'])
@login_required
def add_schedule():
    if current_user.role not in ['admin', 'super_admin']: return jsonify({'message': '403'}), 403
    data = request.json
    new_s = Schedule(type=data['type'], studio=data['studio'], date=data['date'], time_slot=data['time_slot'], photographer=data['photographer'], model_name=data['model_name'], qq_number=data['qq_number'], role_name=data['role_name'], created_at=datetime.now().strftime('%Y/%m/%d %H:%M'))
    db.session.add(new_s)
    db.session.commit()
    return jsonify({'message': 'OK'})

@app.route('/api/admin/schedule/<int:id>', methods=['DELETE'])
@login_required
def delete_schedule(id):
    if current_user.role not in ['admin', 'super_admin']: return jsonify({'message': '403'}), 403
    s = db.session.get(Schedule, id)
    if s: db.session.delete(s); db.session.commit()
    return jsonify({'message': 'OK'})

@app.route('/api/admin/pending_photos', methods=['GET'])
@login_required
def get_pending():
    if current_user.role not in ['admin', 'super_admin']: return jsonify({'message': '403'}), 403
    photos = Photo.query.filter_by(status='pending').all()
    return jsonify([{'id': p.id, 'url': f'/static/uploads/{p.filename}', 'uploader': p.uploader_name} for p in photos])

@app.route('/api/admin/review_photo', methods=['POST'])
@login_required
def review_photo():
    if current_user.role not in ['admin', 'super_admin']: return jsonify({'message': '403'}), 403
    data = request.json
    photo = db.session.get(Photo, data['id'])
    if photo:
        photo.status = 'approved' if data['action'] == 'approve' else 'rejected'
        db.session.commit()
    return jsonify({'message': 'OK'})

@app.route('/api/admin/create_staff', methods=['POST'])
@login_required
def create_staff():
    if current_user.role != 'super_admin': return jsonify({'message': '无权操作'}), 403
    data = request.json
    if User.query.filter_by(username=data['username']).first(): return jsonify({'message': '已存在'}), 400
    hashed = generate_password_hash(data['password'])
    db.session.add(User(username=data['username'], password_hash=hashed, role='admin'))
    db.session.commit()
    return jsonify({'message': '创建成功'})

@app.route('/api/admin/users', methods=['GET'])
@login_required
def get_all_users():
    if current_user.role != 'super_admin': return jsonify({'message': '403'}), 403
    users = User.query.all()
    return jsonify([{'id': u.id, 'username': u.username, 'role': u.role} for u in users])

@app.route('/api/admin/users/<int:id>', methods=['DELETE'])
@login_required
def delete_user(id):
    if current_user.role != 'super_admin': return jsonify({'message': '403'}), 403
    user = db.session.get(User, id)
    if user:
        if user.role == 'super_admin': return jsonify({'message': '不能删BOSS'}), 400
        db.session.delete(user)
        db.session.commit()
        return jsonify({'message': '已删除'})
    return jsonify({'message': '未找到'}), 404

@app.route('/api/content', methods=['GET'])
def get_content():
    contents = SiteContent.query.all()
    return jsonify({c.key: c.value for c in contents})

@app.route('/api/admin/update_content', methods=['POST'])
@login_required
def update_content():
    if current_user.role != 'super_admin': return jsonify({'message': 'Boss Only'}), 403
    data = request.json
    for k, v in data.items():
        item = SiteContent.query.filter_by(key=k).first()
        if item: item.value = v
        else: db.session.add(SiteContent(key=k, value=v))
    db.session.commit()
    return jsonify({'message': 'OK'})

@app.route('/api/comments', methods=['GET', 'POST'])
def comments():
    if request.method == 'GET':
        c = Guestbook.query.order_by(Guestbook.timestamp.desc()).all()
        return jsonify([{'user': x.username, 'content': x.content, 'time': x.timestamp.strftime('%Y-%m-%d')} for x in c])
    data = request.json
    user_name = current_user.username if current_user.is_authenticated else "匿名"
    db.session.add(Guestbook(username=user_name, content=data.get('content','')))
    db.session.commit()
    return jsonify({'message': 'OK'})

@app.route('/api/services', methods=['GET'])
def get_services():
    services = Service.query.all()
    return jsonify([{'id': s.id, 'name': s.name, 'price': s.price, 'description': s.description} for s in services])

@app.route('/api/gear', methods=['GET'])
def get_gear():
    gears = Gear.query.all()
    return jsonify([{'id': g.id, 'name': g.name, 'type': g.type, 'specs': g.specs} for g in gears])

@app.route('/api/admin/services', methods=['POST'])
@login_required
def manage_service():
    if current_user.role != 'super_admin': return jsonify({'message': '403'}), 403
    data = request.json
    new_s = Service(name=data['name'], price=data['price'], description=data['description'])
    db.session.add(new_s)
    db.session.commit()
    return jsonify({'message': 'OK'})

@app.route('/api/admin/services/<int:id>', methods=['DELETE'])
@login_required
def delete_service(id):
    if current_user.role != 'super_admin': return jsonify({'message': '403'}), 403
    s = db.session.get(Service, id)
    if s: db.session.delete(s); db.session.commit()
    return jsonify({'message': 'OK'})

@app.route('/api/admin/gear', methods=['POST'])
@login_required
def manage_gear():
    if current_user.role != 'super_admin': return jsonify({'message': '403'}), 403
    data = request.json
    new_g = Gear(name=data['name'], type=data['type'], specs=data['specs'])
    db.session.add(new_g)
    db.session.commit()
    return jsonify({'message': 'OK'})

@app.route('/api/admin/gear/<int:id>', methods=['DELETE'])
@login_required
def delete_gear(id):
    if current_user.role != 'super_admin': return jsonify({'message': '403'}), 403
    g = db.session.get(Gear, id)
    if g: db.session.delete(g); db.session.commit()
    return jsonify({'message': 'OK'})

@app.route('/api/admin/photographers', methods=['POST'])
@login_required
def add_photographer():
    if current_user.role != 'super_admin': return jsonify({'message': '403'}), 403
    data = request.json
    new_p = Photographer(name=data['name'], bio=data['bio'], avatar_url=data.get('avatar_url', ''))
    db.session.add(new_p)
    db.session.commit()
    return jsonify({'message': 'OK'})

@app.route('/api/admin/photographers/<int:id>', methods=['DELETE'])
@login_required
def delete_photographer(id):
    if current_user.role != 'super_admin': return jsonify({'message': '403'}), 403
    p = db.session.get(Photographer, id)
    if p: db.session.delete(p); db.session.commit()
    return jsonify({'message': 'OK'})

@app.route('/api/events', methods=['GET'])
def get_events():
    events = Event.query.order_by(Event.date.desc()).all()
    return jsonify([{'id': e.id, 'title': e.title, 'content': e.content, 'image_url': e.image_url, 'date': e.date} for e in events])

@app.route('/api/admin/events', methods=['POST'])
@login_required
def add_event():
    if current_user.role not in ['admin', 'super_admin']: return jsonify({'message': '403'}), 403
    data = request.json
    new_e = Event(title=data['title'], content=data['content'], image_url=data.get('image_url', ''), date=datetime.now().strftime('%Y-%m-%d'))
    db.session.add(new_e)
    db.session.commit()
    return jsonify({'message': 'OK'})

@app.route('/api/admin/events/<int:id>', methods=['DELETE'])
@login_required
def delete_event(id):
    if current_user.role not in ['admin', 'super_admin']: return jsonify({'message': '403'}), 403
    e = db.session.get(Event, id)
    if e: db.session.delete(e); db.session.commit()
    return jsonify({'message': 'OK'})

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        check_and_migrate_db()
        init_site_data()
    print("Starting server on port 5000...")
    # This block ensures compatibility with different Werkzeug versions.
    try:
        socketio.run(app, debug=False, host='0.0.0.0', port=5000)
    except RuntimeError as e:
        if 'allow_unsafe_werkzeug' in str(e):
            print("Newer Werkzeug detected, enabling allow_unsafe_werkzeug")
            socketio.run(app, debug=False, host='0.0.0.0', port=5000, allow_unsafe_werkzeug=True)
        else:
            raise
