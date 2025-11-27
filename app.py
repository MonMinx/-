import os
import uuid
from datetime import datetime
from flask import Flask, request, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import inspect, text
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from flask_cors import CORS
from flask_socketio import SocketIO, emit
from PIL import Image

# --- 核心配置 ---
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
# 设置 static_folder 为当前目录，以便能直接访问 index.html
app = Flask(__name__, static_url_path='', static_folder=BASE_DIR)
app.secret_key = os.environ.get('SECRET_KEY', 'neko-studio-production-secret-key-2025') # 优先从环境变量读取

UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'catlan.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 32 * 1024 * 1024 # 32MB Limit
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

CORS(app)
db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
socketio = SocketIO(app, cors_allowed_origins="*")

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

        # 限制宽度 1920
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

class Staff(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80))
    role = db.Column(db.String(50), default='photographer') # photographer, makeup_artist
    bio = db.Column(db.Text)
    avatar_url = db.Column(db.String(200))
    portfolio_images = db.relationship('PortfolioImage', backref='staff', cascade='all, delete-orphan', lazy=True)

class PortfolioImage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    staff_id = db.Column(db.Integer, db.ForeignKey('staff.id'), nullable=False)
    image_url = db.Column(db.String(200))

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
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    username = db.Column(db.String(80))
    avatar_url = db.Column(db.String(200))
    message = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

@login_manager.user_loader
def load_user(user_id):
    # 使用 db.session.get 替代已废弃的 .query.get()
    return db.session.get(User, int(user_id))

def check_and_migrate_db():
    """
    启动时检查数据库结构，安全地添加新表和新字段，保护旧数据。
    """
    with app.app_context():
        inspector = inspect(db.engine)

        if not inspector.has_table('guestbook'):
            print("INFO: 'guestbook' table not found. Creating now...")
            Guestbook.__table__.create(db.engine)
            print("INFO: 'guestbook' table created successfully.")

        # 1. 检查并创建 ChatMessage 表
        if not inspector.has_table('chat_message'):
            print("INFO: 'chat_message' table not found. Creating now...")
            ChatMessage.__table__.create(db.engine)
            print("INFO: 'chat_message' table created successfully.")

        # 2. 检查并为 User 表添加 avatar_url 字段
        user_columns = [c['name'] for c in inspector.get_columns('user')]
        if 'avatar_url' not in user_columns:
            print("INFO: 'avatar_url' column not found in 'user' table. Adding now...")
            try:
                with db.engine.begin() as connection:
                    # 使用 SQLAlchemy 的 text() 包装原生 SQL
                    connection.execute(text('ALTER TABLE user ADD COLUMN avatar_url VARCHAR(200) DEFAULT ""'))
                print("INFO: 'avatar_url' column added successfully to 'user' table.")
            except Exception as e:
                print(f"ERROR: Could not add 'avatar_url' column to 'user' table: {e}")

        # 3. 确保 Staff 表也有 avatar_url (旧版可能没有)
        staff_columns = [c['name'] for c in inspector.get_columns('staff')]
        if 'avatar_url' not in staff_columns:
            print("INFO: 'avatar_url' column not found in 'staff' table. Adding now...")
            try:
                with db.engine.begin() as connection:
                    connection.execute(text('ALTER TABLE staff ADD COLUMN avatar_url VARCHAR(200) DEFAULT ""'))
                print("INFO: 'avatar_url' column added successfully to 'staff' table.")
            except Exception as e:
                print(f"ERROR: Could not add 'avatar_url' column to 'staff' table: {e}")


def init_site_data():
    """初始化网站默认内容和超级管理员"""
    defaults = {
        'hero_title': '猫 岚 摄 影',
        'hero_subtitle': 'RAW. REAL. RETRO.',
        'hero_image_url': '',
        'about_content': '这里是关于我们的介绍...',
        'about_qr_url': '',
        'current_theme': 'auto' # auto, snow, leaves etc.
    }
    for key, val in defaults.items():
        if not db.session.get(SiteContent, key) and not SiteContent.query.filter_by(key=key).first():
            db.session.add(SiteContent(key=key, value=val))

    if not User.query.filter_by(role='super_admin').first():
        hashed = generate_password_hash('boss888')
        boss = User(username='boss', password_hash=hashed, role='super_admin')
        db.session.add(boss)
    db.session.commit()

# --- API 接口 ---

@app.route('/api/check_session', methods=['GET'])
def check_session():
    if current_user.is_authenticated:
        return jsonify({
            'is_login': True,
            'username': current_user.username,
            'role': current_user.role,
            'avatar_url': current_user.avatar_url or ''
        })
    return jsonify({'is_login': False})

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    if User.query.filter_by(username=data['username']).first():
        return jsonify({'message': '用户名已存在'}), 400
    hashed = generate_password_hash(data['password'])
    db.session.add(User(username=data['username'], password_hash=hashed, role='user'))
    db.session.commit()
    return jsonify({'message': '注册成功，请登录'})

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    user = User.query.filter_by(username=data['username']).first()
    if user and check_password_hash(user.password_hash, data['password']):
        login_user(user)
        return jsonify({'message': '登录成功', 'role': user.role, 'username': user.username})
    return jsonify({'message': '用户名或密码错误'}), 401

@app.route('/api/logout')
@login_required
def logout():
    logout_user()
    return jsonify({'message': 'Bye'})

# --- 图片上传 ---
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

# --- 核心业务 ---

# 获取画廊 (含ID)
@app.route('/api/gallery', methods=['GET'])
def get_gallery():
    photos = Photo.query.filter_by(status='approved').order_by(Photo.timestamp.desc()).all()
    return jsonify([{
        'id': p.id,
        'url': f'/static/uploads/{p.filename}',
        'uploader': p.uploader_name,
        'category': p.category
    } for p in photos])

# 删除画廊图片 (新增功能)
@app.route('/api/gallery/<int:id>', methods=['DELETE'])
@login_required
def delete_gallery_photo(id):
    if current_user.role not in ['admin', 'super_admin']: return jsonify({'message': '403'}), 403
    photo = Photo.query.get(id)
    if photo:
        db.session.delete(photo)
        db.session.commit()
        return jsonify({'message': '已删除'})
    return jsonify({'message': '未找到'}), 404

# 排班管理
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
    s = Schedule.query.get(id)
    if s: db.session.delete(s); db.session.commit()
    return jsonify({'message': 'OK'})

# 图片审核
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
    photo = Photo.query.get(data['id'])
    if photo:
        photo.status = 'approved' if data['action'] == 'approve' else 'rejected'
        db.session.commit()
    return jsonify({'message': 'OK'})

# 员工管理 (Boss Only)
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
    user = User.query.get(id)
    if user:
        if user.role == 'super_admin': return jsonify({'message': '不能删BOSS'}), 400
        db.session.delete(user)
        db.session.commit()
        return jsonify({'message': '已删除'})
    return jsonify({'message': '未找到'}), 404

# CMS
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

# 留言板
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

@app.route('/api/user/avatar', methods=['POST'])
@login_required
def update_avatar():
    if 'file' not in request.files: return jsonify({'message': '无文件'}), 400
    file = request.files['file']
    if file and allowed_file(file.filename):
        try:
            unique_filename = f"avatar_{current_user.id}_{uuid.uuid4().hex}.jpg"
            save_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)

            # 使用 Cropper.js 时，前端可能已经裁切好，但我们还是处理一下以防万一
            if not process_image(file, save_path): return jsonify({'message': '处理失败'}), 500

            url = f'/static/uploads/{unique_filename}'
            user = db.session.get(User, current_user.id)
            user.avatar_url = url
            db.session.commit()
            return jsonify({'message': '头像更新成功', 'url': url})
        except Exception as e:
            return jsonify({'message': str(e)}), 500
    return jsonify({'message': '格式不支持'}), 400

# --- Services & Gear APIs ---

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
    s = Service.query.get(id)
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
    g = Gear.query.get(id)
    if g: db.session.delete(g); db.session.commit()
    return jsonify({'message': 'OK'})

# --- Staff (Photographer & MUA) APIs ---

@app.route('/api/staff', methods=['GET'])
def get_staff():
    staff_list = Staff.query.all()
    result = []
    for s in staff_list:
        portfolio = [p.image_url for p in s.portfolio_images]
        result.append({
            'id': s.id,
            'name': s.name,
            'role': s.role,
            'bio': s.bio,
            'avatar_url': s.avatar_url,
            'portfolio': portfolio
        })
    return jsonify(result)

@app.route('/api/admin/staff', methods=['POST'])
@login_required
def add_staff():
    if current_user.role != 'super_admin': return jsonify({'message': '无权操作'}), 403
    data = request.json
    new_s = Staff(name=data['name'], role=data.get('role', 'photographer'), bio=data['bio'], avatar_url=data.get('avatar_url', ''))
    db.session.add(new_s)
    db.session.commit()

    # Handle portfolio images if passed (list of urls)
    if 'portfolio' in data and isinstance(data['portfolio'], list):
        for url in data['portfolio']:
            db.session.add(PortfolioImage(staff_id=new_s.id, image_url=url))

    db.session.commit()
    return jsonify({'message': '添加成功'})

@app.route('/api/admin/staff/<int:id>', methods=['DELETE'])
@login_required
def delete_staff(id):
    if current_user.role != 'super_admin': return jsonify({'message': '无权操作'}), 403
    s = Staff.query.get(id)
    if s: db.session.delete(s); db.session.commit()
    return jsonify({'message': '已删除'})

@app.route('/api/admin/staff/<int:id>/portfolio', methods=['POST'])
@login_required
def add_staff_portfolio(id):
    if current_user.role not in ['admin', 'super_admin']:
        return jsonify({'message': '权限不足'}), 403

    s = db.session.get(Staff, id)
    if not s:
        return jsonify({'message': '未找到指定的员工'}), 404

    data = request.json
    url = data.get('url')

    if url:
        new_portfolio_image = PortfolioImage(staff_id=s.id, image_url=url)
        db.session.add(new_portfolio_image)
        db.session.commit()
        # 返回成功信息，并附带新图片的ID，便于前端处理
        return jsonify({
            'message': '作品添加成功',
            'portfolio_image': {
                'id': new_portfolio_image.id,
                'url': new_portfolio_image.image_url
            }
        }), 201

    return jsonify({'message': '图片URL不能为空'}), 400

# --- Event APIs ---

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
    e = Event.query.get(id)
    if e: db.session.delete(e); db.session.commit()
    return jsonify({'message': 'OK'})

# --- SocketIO Events ---
@socketio.on('connect')
def handle_connect():
    """用户连接时，加载最近50条聊天记录"""
    print('Client connected')
    messages = ChatMessage.query.order_by(ChatMessage.timestamp.desc()).limit(50).all()
    # 倒序，让前端能正确显示
    messages.reverse()

    history = [{
        'username': msg.username,
        'message': msg.message,
        'avatar_url': msg.avatar_url or '',
        'timestamp': msg.timestamp.strftime('%Y-%m-%d %H:%M:%S')
    } for msg in messages]
    emit('history', {'messages': history})

@socketio.on('message')
@login_required
def handle_message(data):
    """接收并保存新消息，然后广播给所有客户端"""
    message_text = data.get('message', '')
    if not message_text: return

    new_msg = ChatMessage(
        user_id=current_user.id,
        username=current_user.username,
        avatar_url=current_user.avatar_url,
        message=message_text
    )
    db.session.add(new_msg)
    db.session.commit()

    emit('message', {
        'username': new_msg.username,
        'message': new_msg.message,
        'avatar_url': new_msg.avatar_url or '',
        'timestamp': new_msg.timestamp.strftime('%Y-%m-%d %H:%M:%S')
    }, broadcast=True)


if __name__ == '__main__':
    with app.app_context():
        # 1. 确保所有表都已创建（如果不存在）
        db.create_all()
        # 2. 执行自定义的数据库迁移（添加新字段等）
        check_and_migrate_db()
        # 3. 初始化站点数据（如默认 Boss 账号）
        init_site_data()

    print("Starting server with SocketIO...")
    # 修复在某些服务器上 Werkzeug 的兼容性问题
    socketio.run(app, debug=False, host='0.0.0.0', port=5000, allow_unsafe_werkzeug=True)
# Placeholder image generation
@app.route('/static/placeholder.png')
def placeholder():
    from PIL import Image, ImageDraw
    import io
    img = Image.new('RGB', (200, 200), color = 'grey')
    d = ImageDraw.Draw(img)
    d.text((10,10), "Placeholder", fill=(255,255,0))
    img_io = io.BytesIO()
    img.save(img_io, 'PNG')
    img_io.seek(0)
    return send_file(img_io, mimetype='image/png')
# --- API: 删除作品集图片 ---
@app.route('/api/admin/portfolio/<int:image_id>', methods=['DELETE'])
@login_required
def delete_portfolio_image(image_id):
    """
    删除指定的作品集图片.
    """
    if current_user.role not in ['admin', 'super_admin']:
        return jsonify({'message': '权限不足'}), 403

    image_to_delete = db.session.get(PortfolioImage, image_id)

    if not image_to_delete:
        return jsonify({'message': '未找到指定的图片'}), 404

    # (可选) 在这里添加逻辑，从磁盘上删除文件
    # try:
    #     image_path = os.path.join(app.config['UPLOAD_FOLDER'], os.path.basename(image_to_delete.image_url))
    #     if os.path.exists(image_path):
    #         os.remove(image_path)
    # except Exception as e:
    #     print(f"WARN: Could not delete file {image_to_delete.image_url}. Reason: {e}")

    db.session.delete(image_to_delete)
    db.session.commit()

    return jsonify({'message': '图片已成功删除'})
