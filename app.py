from flask import Flask, render_template, request, jsonify, url_for, session, redirect
import requests
import json
import os
import time
import re
from flask_mail import Mail, Message
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime

# ======================================================================
# 1) API / 메일 설정
# ======================================================================
NAVER_CLIENT_ID = "XhbISKDx7OQc8Q9IlehS"
NAVER_CLIENT_SECRET = "NZ9lcMcLLK"

# ---- 네이버 메일 SMTP 설정 ----
MAIL_SERVER = 'smtp.naver.com'
MAIL_PORT = 587            # TLS
MAIL_USE_TLS = True
MAIL_USE_SSL = False
MAIL_USERNAME = 'your_id@naver.com'        # 네이버 메일 전체 주소
MAIL_PASSWORD = 'your_naver_password'      # 네이버 계정 비밀번호
MAIL_DEFAULT_SENDER = 'your_id@naver.com'  # 발신자(계정과 동일 권장)

DB_FILE = 'subscribers.db'

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'

# 세션 쿠키 (로컬 개발 친화 설정)
app.config.update(
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=False,
    SESSION_COOKIE_DOMAIN=None,
)

# Flask-Mail 구성
app.config.update(
    MAIL_SERVER=MAIL_SERVER,
    MAIL_PORT=MAIL_PORT,
    MAIL_USE_TLS=MAIL_USE_TLS,
    MAIL_USE_SSL=MAIL_USE_SSL,
    MAIL_USERNAME=MAIL_USERNAME,
    MAIL_PASSWORD=MAIL_PASSWORD,
    MAIL_DEFAULT_SENDER=MAIL_DEFAULT_SENDER
)
mail = Mail(app)

# 스케줄러
scheduler = BackgroundScheduler()

# ======================================================================
# 2) 유틸: HH:MM 형식 검증
# ======================================================================
HHMM_PATTERN = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
def is_valid_hhmm(s: str) -> bool:
    return bool(s and HHMM_PATTERN.match(s))

# ======================================================================
# 3) 이메일 / 스케줄러 함수
# ======================================================================
def send_welcome_email(recipient_email, recipient_name):
    """가입 환영 메일 발송"""
    try:
        name_for_mail = recipient_name or "회원"
        msg = Message(
            subject=f"[{name_for_mail}님] 뉴스 구독 서비스에 오신 것을 환영합니다!",
            recipients=[recipient_email],
            body=f"""
안녕하세요, {name_for_mail}님!
저희 맞춤형 뉴스 구독 서비스에 가입해 주셔서 진심으로 감사드립니다.

등록하신 키워드에 맞춰 매일 최신 뉴스를 받아보실 수 있습니다.
서비스 사용 중 궁금한 점이 있으시면 언제든지 문의해주세요.

감사합니다.

- 맞춤형 뉴스 구독 서비스 운영팀 드림
            """
        )
        mail.send(msg)
        print(f"✅ 환영 이메일 전송 성공: {recipient_email}")
        return True
    except Exception as e:
        print(f"❌ 이메일 전송 실패 ({recipient_email}): {e}")
        return False

def send_daily_news_digest():
    """
    매 분 실행되어 현재 HH:MM과 사용자 설정 시간 일치 시 발송 로직 수행(샘플).
    """
    now = datetime.now()
    current_time_str = now.strftime('%H:%M')

    # 로그 노이즈 줄이기
    if now.second < 3:
        print(f"--- ⏱️ 스케줄러 실행 ({current_time_str}) ---")

    subscribers = load_subscribers()
    for email, user in subscribers.items():
        user_time = user.get('delivery_time')
        if user_time == current_time_str:
            print(f"[{current_time_str}] 📰 다이제스트 대상: {user.get('username')} <{email}>")
            keywords = user.get('keywords', [])
            if not keywords:
                print("   > 키워드 없음: 발송 스킵")
                continue
            # 실제 뉴스 수집/메일 전송은 필요 시 이곳에서 구현
            # 예: articles = sum((search_naver_news_api(k) for k in keywords), [])
            # msg = Message(subject="오늘의 맞춤 뉴스", recipients=[email], body=formatted_text)
            # mail.send(msg)
            pass

# ======================================================================
# 4) 네이버 뉴스 API
# ======================================================================
def search_naver_news_api(keyword):
    api_url = "https://openapi.naver.com/v1/search/news.json"
    headers = {
        "X-Naver-Client-Id": NAVER_CLIENT_ID,
        "X-Naver-Client-Secret": NAVER_CLIENT_SECRET
    }
    params = {"query": keyword, "display": 7, "sort": "date"}

    articles = []
    try:
        resp = requests.get(api_url, headers=headers, params=params, timeout=8)
        resp.raise_for_status()
        data = resp.json()
        for item in data.get('items', []):
            title = (item.get('title') or '').replace('<b>', '').replace('</b>', '').replace('&quot;', '"')
            link = item.get('link') or ''
            articles.append({"title": title, "link": link})
        return articles
    except requests.exceptions.RequestException as e:
        print(f"Error calling Naver API for '{keyword}': {e}")
        return []
    except Exception as e:
        print(f"Error processing Naver API response for '{keyword}': {e}")
        return []

# ======================================================================
# 5) 간단 파일 DB
# ======================================================================
def load_subscribers():
    if not os.path.exists(DB_FILE):
        return {}
    try:
        with open(DB_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except json.JSONDecodeError:
        return {}
    except Exception as e:
        print(f"Error loading subscribers: {e}")
        return {}

def save_subscribers(data):
    try:
        with open(DB_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
        return True
    except Exception as e:
        print(f"Error saving subscribers: {e}")
        return False

# ======================================================================
# 6) 라우팅
# ======================================================================
@app.route('/')
def index():
    username = session.get('username')
    userinfo = None
    if username:
        subs = load_subscribers()
        for sub in subs.values():
            if sub.get('username') == username:
                userinfo = sub
                break
    return render_template('index.html', username=username, userinfo=userinfo)

# 구독 관리 페이지 (서버에서 로그인 보호 + 템플릿 데이터 주입)
@app.route('/keyword-management')
def keyword_management():
    username = session.get('username')
    if not username:
        return redirect(url_for('login', next='keyword-management'))
    userinfo = None
    subs = load_subscribers()
    for sub in subs.values():
        if sub.get('username') == username:
            userinfo = sub
            break
    return render_template('keyword_management.html', username=username, userinfo=userinfo)

@app.route('/signup')
def signup():
    return render_template('signup.html')

@app.route('/login')
def login():
    return render_template('login.html')

@app.route('/login_check', methods=['POST'])
def login_check():
    data = request.get_json(silent=True) or {}
    username = data.get('username')
    password = data.get('password')
    subs = load_subscribers()

    for sub in subs.values():
        if sub.get('username') == username and sub.get('password') == password:
            session['username'] = username
            return jsonify({"status": "success"})
    return jsonify({"status": "error", "message": "아이디 또는 비밀번호가 올바르지 않습니다."})

@app.route('/logout')
def logout():
    session.pop('username', None)
    return redirect(url_for('index'))

@app.route('/search_news', methods=['POST'])
def search_news():
    if not (NAVER_CLIENT_ID and NAVER_CLIENT_SECRET):
        return jsonify({"status": "error", "message": "네이버 개발자 자격증명을 app.py에 입력해주세요."})

    data = request.get_json(silent=True) or {}
    keywords = data.get('keywords', [])

    if not isinstance(keywords, list) or not keywords:
        return jsonify({"status": "error", "message": "검색 키워드를 배열로 전달해주세요."})

    results = {}
    for i, kw in enumerate(keywords):
        if not isinstance(kw, str):
            continue
        results[kw] = search_naver_news_api(kw)
        if i < len(keywords) - 1:
            time.sleep(0.5)  # API rate 보호

    return jsonify({"status": "success", "results": results})

@app.route('/subscribe', methods=['POST'])
def subscribe():
    """회원가입 + 구독 저장 (임의 HH:MM 허용)"""
    try:
        data = request.get_json(silent=True) or {}
        email = data.get('email')
        username = data.get('username')
        password = data.get('password')
        name = data.get('name')
        phone = data.get('phone')
        keywords = data.get('keywords', [])
        delivery_time = (data.get('delivery_time') or '').strip()

        if not is_valid_hhmm(delivery_time):
            delivery_time = '09:00'  # 기본값

        if not email or not username or not password:
            return jsonify({"status": "error", "message": "이메일, 아이디, 비밀번호는 필수 입력 항목입니다."}), 400
        if '@' not in email or '.' not in email:
            return jsonify({"status": "error", "message": "유효하지 않은 이메일 형식입니다."}), 400

        subs = load_subscribers()
        if any(sub.get('username') == username for sub in subs.values()):
            return jsonify({"status": "error", "message": "이미 사용 중인 아이디입니다."}), 400
        if email in subs:
            return jsonify({"status": "error", "message": "이미 등록된 이메일 주소입니다."}), 400

        subs[email] = {
            'email': email,
            'username': username,
            'password': password,  # ⚠ 실제 서비스에서는 해싱 필수
            'name': name,
            'phone': phone,
            'keywords': keywords if isinstance(keywords, list) else [],
            'delivery_time': delivery_time,
            'subscribed_at': time.strftime("%Y-%m-%d %H:%M:%S")
        }

        if save_subscribers(subs):
            session['username'] = username
            send_welcome_email(email, name or username)
            return jsonify({"status": "success", "message": "회원가입 및 구독 신청이 완료되었습니다."})
        else:
            return jsonify({"status": "error", "message": "데이터 저장 중 오류가 발생했습니다."}), 500

    except Exception as e:
        print(f"ERROR during subscription: {e}")
        return jsonify({"status": "error", "message": "서버 내부 오류가 발생했습니다."}), 500

@app.route('/update_keywords', methods=['POST'])
def update_keywords():
    """로그인 사용자의 키워드/발송시간 업데이트 (임의 HH:MM 허용)"""
    if 'username' not in session:
        return jsonify({'status': 'error', 'message': '로그인 필요'}), 401

    data = request.get_json(silent=True) or {}
    keywords = data.get('keywords', [])
    new_delivery_time = (data.get('delivery_time') or '').strip()

    if not isinstance(keywords, list) or any(not isinstance(k, str) for k in keywords):
        return jsonify({'status': 'error', 'message': '키워드 형식 오류'}), 400
    if len(keywords) == 0:
        return jsonify({'status': 'error', 'message': '최소 1개 키워드 필요'}), 400
    if new_delivery_time and not is_valid_hhmm(new_delivery_time):
        return jsonify({'status': 'error', 'message': '발송 시간은 HH:MM 형식이어야 합니다.'}), 400

    username = session['username']
    subs = load_subscribers()

    for email_key, sub in subs.items():
        if sub.get('username') == username:
            sub['keywords'] = keywords
            if new_delivery_time:
                sub['delivery_time'] = new_delivery_time
            save_subscribers(subs)
            return jsonify({'status': 'success', 'message': '구독 설정이 저장되었습니다!'})

    return jsonify({'status': 'error', 'message': '사용자 정보를 찾을 수 없습니다.'}), 404

# 프로필
@app.route('/profile/edit')
def profile_edit():
    username = session.get('username')
    if not username:
        return redirect(url_for('login'))

    subs = load_subscribers()
    user_data = None
    for sub in subs.values():
        if sub.get('username') == username:
            user_data = sub
            break

    if not user_data:
        session.pop('username', None)
        return redirect(url_for('login'))

    return render_template('profile_edit.html', user=user_data)

@app.route('/update_profile', methods=['POST'])
def update_profile():
    if 'username' not in session:
        return jsonify({'status': 'error', 'message': '로그인이 필요합니다.'}), 401

    username = session['username']
    data = request.get_json(silent=True) or {}

    new_email = data.get('email')
    new_name = data.get('name')
    new_phone = data.get('phone')
    new_password = data.get('new_password')
    current_password = data.get('current_password')

    if not current_password:
        return jsonify({'status': 'error', 'message': '현재 비밀번호를 입력해야 저장이 가능합니다.'}), 400

    subs = load_subscribers()
    user_email_key = None
    user_info = None

    for email_key, sub in subs.items():
        if sub.get('username') == username:
            user_email_key = email_key
            user_info = sub
            break

    if not user_info:
        return jsonify({'status': 'error', 'message': '사용자 정보를 찾을 수 없습니다.'}), 404

    if user_info.get('password') != current_password:
        return jsonify({'status': 'error', 'message': '현재 비밀번호가 일치하지 않아 변경할 수 없습니다.'}), 401

    current_key = user_email_key
    if new_email and new_email != current_key:
        if new_email in subs:
            return jsonify({'status': 'error', 'message': '이미 사용 중인 이메일 주소입니다.'}), 400
        del subs[current_key]
        user_info['email'] = new_email
        subs[new_email] = user_info
    elif new_email:
        user_info['email'] = new_email

    if new_name:
        user_info['name'] = new_name
    if new_phone:
        user_info['phone'] = new_phone
    if new_password:
        user_info['password'] = new_password

    if save_subscribers(subs):
        return jsonify({'status': 'success', 'message': '정보가 성공적으로 저장되었습니다.'})
    else:
        return jsonify({'status': 'error', 'message': '데이터 저장 중 오류가 발생했습니다.'}), 500

# (선택) 세션 확인용
@app.route('/whoami')
def whoami():
    return {'username': session.get('username')}

# ======================================================================
# 7) 실행
# ======================================================================
if __name__ == '__main__':
    # 매 분 체크하여 사용자 개별 설정 시간과 일치 시 발송
    scheduler.add_job(func=send_daily_news_digest, trigger='interval', minutes=1, id='daily_digest_check')
    scheduler.start()
    app.run(debug=True)
