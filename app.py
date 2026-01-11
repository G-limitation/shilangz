"""
推广购课系统 - Python 后端
使用 Flask + SQLite3，一键启动，零配置
"""

from flask import Flask, request, jsonify, send_from_directory, session, redirect, Response
import sqlite3
import os
import uuid
import hashlib
import io
import socket
import qrcode
from datetime import datetime
from functools import wraps

app = Flask(__name__, static_folder='static', static_url_path='/static')
app.secret_key = 'promotion_course_system_secret_key_2024'

# 数据库文件路径
DB_PATH = 'course_system.db'

def get_db():
    """获取数据库连接"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """初始化数据库，自动创建表"""
    conn = get_db()
    cursor = conn.cursor()
    
    # 创建用户表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phone VARCHAR(20) UNIQUE NOT NULL,
            password VARCHAR(64) NOT NULL,
            scene VARCHAR(64) UNIQUE NOT NULL,
            referrer_id INTEGER DEFAULT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (referrer_id) REFERENCES users(id)
        )
    ''')
    
    conn.commit()
    conn.close()
    print("数据库初始化完成！")

def hash_password(password):
    """密码加密"""
    return hashlib.sha256(password.encode()).hexdigest()

def generate_scene():
    """生成唯一的 scene 参数"""
    return uuid.uuid4().hex[:16]

def login_required(f):
    """登录验证装饰器"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'success': False, 'message': '请先登录'}), 401
        return f(*args, **kwargs)
    return decorated_function

def get_local_ip():
    """获取本机局域网 IP 地址"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return '127.0.0.1'

# ==================== 静态页面路由 ====================

@app.route('/')
def index():
    """首页 - 跳转到登录页"""
    return redirect('/login.html')

@app.route('/login.html')
def login_page():
    """用户登录页"""
    return send_from_directory('templates', 'login.html')

@app.route('/register.html')
def register_page():
    """购课注册页"""
    return send_from_directory('templates', 'register.html')

@app.route('/qrcode.html')
def qrcode_page():
    """推广二维码生成页"""
    return send_from_directory('templates', 'qrcode.html')

@app.route('/customers.html')
def customers_page():
    """客户统计页"""
    return send_from_directory('templates', 'customers.html')

# ==================== API 接口 ====================

@app.route('/api/register', methods=['POST'])
def api_register():
    """用户注册接口"""
    data = request.get_json()
    phone = data.get('phone', '').strip()
    password = data.get('password', '').strip()
    scene = data.get('scene', '').strip()  # 推荐人的 scene 参数
    
    # 验证手机号
    if not phone or len(phone) != 11:
        return jsonify({'success': False, 'message': '请输入正确的11位手机号'})
    
    # 验证密码
    if not password or len(password) < 6:
        return jsonify({'success': False, 'message': '密码至少6位'})
    
    conn = get_db()
    cursor = conn.cursor()
    
    # 检查手机号是否已注册
    cursor.execute('SELECT id FROM users WHERE phone = ?', (phone,))
    if cursor.fetchone():
        conn.close()
        return jsonify({'success': False, 'message': '该手机号已注册'})
    
    # 查找推荐人
    referrer_id = None
    if scene:
        cursor.execute('SELECT id FROM users WHERE scene = ?', (scene,))
        referrer = cursor.fetchone()
        if referrer:
            referrer_id = referrer['id']
    
    # 生成用户唯一的 scene
    user_scene = generate_scene()
    
    # 创建用户
    try:
        cursor.execute('''
            INSERT INTO users (phone, password, scene, referrer_id, created_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (phone, hash_password(password), user_scene, referrer_id, datetime.now()))
        conn.commit()
        user_id = cursor.lastrowid
        conn.close()
        
        # 注册成功后自动登录
        session['user_id'] = user_id
        session['phone'] = phone
        session['scene'] = user_scene
        
        return jsonify({
            'success': True, 
            'message': '注册成功！已自动登录',
            'user': {
                'id': user_id,
                'phone': phone,
                'scene': user_scene
            }
        })
    except Exception as e:
        conn.close()
        return jsonify({'success': False, 'message': f'注册失败：{str(e)}'})

@app.route('/api/login', methods=['POST'])
def api_login():
    """用户登录接口"""
    data = request.get_json()
    phone = data.get('phone', '').strip()
    password = data.get('password', '').strip()
    
    if not phone or not password:
        return jsonify({'success': False, 'message': '请输入手机号和密码'})
    
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id, phone, scene FROM users 
        WHERE phone = ? AND password = ?
    ''', (phone, hash_password(password)))
    
    user = cursor.fetchone()
    conn.close()
    
    if user:
        session['user_id'] = user['id']
        session['phone'] = user['phone']
        session['scene'] = user['scene']
        
        return jsonify({
            'success': True,
            'message': '登录成功',
            'user': {
                'id': user['id'],
                'phone': user['phone'],
                'scene': user['scene']
            }
        })
    else:
        return jsonify({'success': False, 'message': '手机号或密码错误'})

@app.route('/api/logout', methods=['POST'])
def api_logout():
    """退出登录"""
    session.clear()
    return jsonify({'success': True, 'message': '已退出登录'})

@app.route('/api/user/info', methods=['GET'])
@login_required
def api_user_info():
    """获取当前用户信息"""
    return jsonify({
        'success': True,
        'user': {
            'id': session.get('user_id'),
            'phone': session.get('phone'),
            'scene': session.get('scene')
        }
    })

@app.route('/api/user/qrcode', methods=['GET'])
@login_required
def api_user_qrcode():
    """获取用户推广二维码信息"""
    user_id = session.get('user_id')
    scene = session.get('scene')
    
    # 使用局域网 IP 生成推广链接（手机才能访问）
    local_ip = get_local_ip()
    promo_url = f"http://{local_ip}:5000/register.html?scene={scene}"
    
    return jsonify({
        'success': True,
        'data': {
            'scene': scene,
            'promo_url': promo_url
        }
    })

@app.route('/api/qrcode/image')
@login_required
def api_qrcode_image():
    """生成推广二维码图片"""
    scene = session.get('scene')
    # 使用局域网 IP 生成推广链接（手机才能访问）
    local_ip = get_local_ip()
    promo_url = f"http://{local_ip}:5000/register.html?scene={scene}"
    
    # 使用 Python qrcode 库生成二维码
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=2,
    )
    qr.add_data(promo_url)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="#333333", back_color="white")
    
    # 将图片转为字节流
    img_io = io.BytesIO()
    img.save(img_io, 'PNG')
    img_io.seek(0)
    
    return Response(img_io.getvalue(), mimetype='image/png')

@app.route('/api/qrcode/merge', methods=['POST'])
@login_required
def api_qrcode_merge():
    """将二维码合成到背景图片右下角"""
    from PIL import Image
    
    if 'image' not in request.files:
        return jsonify({'success': False, 'message': '请上传图片'})
    
    file = request.files['image']
    if file.filename == '':
        return jsonify({'success': False, 'message': '请选择图片'})
    
    try:
        # 打开背景图片
        bg_image = Image.open(file.stream).convert('RGBA')
        
        # 生成二维码
        scene = session.get('scene')
        local_ip = get_local_ip()
        promo_url = f"http://{local_ip}:5000/register.html?scene={scene}"
        
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=8,
            border=1,
        )
        qr.add_data(promo_url)
        qr.make(fit=True)
        qr_image = qr.make_image(fill_color="#333333", back_color="white").convert('RGBA')
        
        # 计算二维码大小（背景图宽度的1/4）
        qr_size = min(bg_image.width, bg_image.height) // 4
        qr_image = qr_image.resize((qr_size, qr_size), Image.LANCZOS)
        
        # 给二维码添加白色背景和边框
        padding = 10
        qr_with_border = Image.new('RGBA', (qr_size + padding * 2, qr_size + padding * 2), 'white')
        qr_with_border.paste(qr_image, (padding, padding))
        
        # 计算右下角位置（留一定边距）
        margin = 20
        x = bg_image.width - qr_with_border.width - margin
        y = bg_image.height - qr_with_border.height - margin
        
        # 合成图片
        bg_image.paste(qr_with_border, (x, y), qr_with_border)
        
        # 转换为 RGB 并保存
        result = bg_image.convert('RGB')
        img_io = io.BytesIO()
        result.save(img_io, 'JPEG', quality=95)
        img_io.seek(0)
        
        return Response(img_io.getvalue(), mimetype='image/jpeg',
                       headers={'Content-Disposition': 'attachment; filename=promo_image.jpg'})
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'合成失败：{str(e)}'})

@app.route('/api/user/customers', methods=['GET'])
@login_required
def api_user_customers():
    """获取用户推广的客户列表"""
    user_id = session.get('user_id')
    
    conn = get_db()
    cursor = conn.cursor()
    
    # 查询该用户推广的所有客户
    cursor.execute('''
        SELECT u.id, u.phone, u.created_at,
            (SELECT COUNT(*) FROM users WHERE referrer_id = u.id) as referral_count
        FROM users u
        WHERE u.referrer_id = ?
        ORDER BY u.created_at DESC
    ''', (user_id,))
    
    customers = cursor.fetchall()
    conn.close()
    
    customer_list = []
    for c in customers:
        customer_list.append({
            'id': c['id'],
            'phone': c['phone'][:3] + '****' + c['phone'][-4:],  # 手机号脱敏
            'phone_full': c['phone'],  # 完整手机号
            'created_at': c['created_at'],
            'referral_count': c['referral_count']
        })
    
    return jsonify({
        'success': True,
        'data': {
            'total': len(customer_list),
            'customers': customer_list
        }
    })

@app.route('/api/stats/overview', methods=['GET'])
@login_required
def api_stats_overview():
    """获取用户推广统计概览"""
    user_id = session.get('user_id')
    
    conn = get_db()
    cursor = conn.cursor()
    
    # 直接推广人数
    cursor.execute('SELECT COUNT(*) as count FROM users WHERE referrer_id = ?', (user_id,))
    direct_count = cursor.fetchone()['count']
    
    # 今日新增
    cursor.execute('''
        SELECT COUNT(*) as count FROM users 
        WHERE referrer_id = ? AND DATE(created_at) = DATE('now')
    ''', (user_id,))
    today_count = cursor.fetchone()['count']
    
    conn.close()
    
    return jsonify({
        'success': True,
        'data': {
            'direct_count': direct_count,
            'today_count': today_count
        }
    })

@app.route('/api/all/promoters', methods=['GET'])
@login_required
def api_all_promoters():
    """获取所有分享者及其发展的用户"""
    conn = get_db()
    cursor = conn.cursor()
    
    # 获取所有有推广记录的用户（分享者）
    cursor.execute('''
        SELECT DISTINCT u.id, u.phone, u.created_at,
            (SELECT COUNT(*) FROM users WHERE referrer_id = u.id) as referral_count
        FROM users u
        WHERE EXISTS (SELECT 1 FROM users c WHERE c.referrer_id = u.id)
        ORDER BY referral_count DESC
    ''')
    promoters = cursor.fetchall()
    
    result = []
    for p in promoters:
        # 获取该分享者发展的所有用户
        cursor.execute('''
            SELECT id, phone, created_at FROM users 
            WHERE referrer_id = ? ORDER BY created_at DESC
        ''', (p['id'],))
        customers = cursor.fetchall()
        
        customer_list = []
        for c in customers:
            customer_list.append({
                'id': c['id'],
                'phone': c['phone'][:3] + '****' + c['phone'][-4:],
                'phone_full': c['phone'],
                'created_at': c['created_at']
            })
        
        result.append({
            'promoter_id': p['id'],
            'promoter_phone': p['phone'][:3] + '****' + p['phone'][-4:],
            'promoter_phone_full': p['phone'],
            'referral_count': p['referral_count'],
            'customers': customer_list
        })
    
    conn.close()
    
    return jsonify({
        'success': True,
        'data': {
            'promoters': result,
            'total_promoters': len(result)
        }
    })

# ==================== 启动服务 ====================

if __name__ == '__main__':
    # 创建必要的目录
    os.makedirs('templates', exist_ok=True)
    os.makedirs('static', exist_ok=True)
    
    # 初始化数据库
    init_db()
    
    print("=" * 50)
    print("推广购课系统已启动！")
    print("=" * 50)
    print("访问地址: http://127.0.0.1:5000")
    print("登录页面: http://127.0.0.1:5000/login.html")
    print("注册页面: http://127.0.0.1:5000/register.html")
    print("=" * 50)
    
    app.run(host='0.0.0.0', port=5000, debug=True)
