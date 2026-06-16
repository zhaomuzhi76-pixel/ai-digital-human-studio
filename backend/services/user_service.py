# backend/services/user_service.py
"""
用户管理服务 - 工业级实现
支持：密码哈希（bcrypt）、JWT Token、刷新令牌、密码强度验证、登录限流
"""

import hashlib
import secrets
import re
import time
from datetime import datetime, timedelta
from typing import Optional, Dict, Tuple
from dataclasses import dataclass
import sqlite3
import json
import os
import bcrypt
import jwt

# JWT 配置
JWT_SECRET = os.getenv("JWT_SECRET", secrets.token_urlsafe(32))
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24小时
REFRESH_TOKEN_EXPIRE_DAYS = 7  # 7天


@dataclass
class PasswordStrength:
    """密码强度结果"""
    is_valid: bool
    score: int  # 0-4
    message: str
    errors: list


class UserService:
    """用户服务 - 工业级实现"""
    
    def __init__(self, db_path: str = "./backend/storage/users.db"):
        self.db_path = os.path.abspath(db_path)
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()
        # 登录失败记录（简单内存限流，生产环境建议用 Redis）
        self._login_attempts = {}  # username -> {"count": int, "first_attempt": timestamp}
    
    def _init_db(self):
        """初始化数据库表"""
        with sqlite3.connect(self.db_path) as conn:
            # 用户表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT,
                    phone TEXT,
                    password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL,
                    nickname TEXT,
                    avatar TEXT,
                    role TEXT DEFAULT 'user',
                    is_active INTEGER DEFAULT 1,
                    is_verified INTEGER DEFAULT 0,
                    created_at TIMESTAMP,
                    updated_at TIMESTAMP,
                    last_login TIMESTAMP,
                    last_login_ip TEXT,
                    login_count INTEGER DEFAULT 0
                )
            """)
            
            # 刷新令牌表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS refresh_tokens (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    token TEXT UNIQUE NOT NULL,
                    expires_at TIMESTAMP,
                    revoked INTEGER DEFAULT 0,
                    created_at TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            """)
            
            # 登录日志表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS login_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT,
                    username TEXT,
                    ip_address TEXT,
                    user_agent TEXT,
                    success INTEGER,
                    message TEXT,
                    created_at TIMESTAMP
                )
            """)
            
            # 创建索引
            conn.execute("CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user ON refresh_tokens(user_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_login_logs_user ON login_logs(user_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_login_logs_time ON login_logs(created_at)")
    
    def _hash_password(self, password: str) -> Tuple[str, str]:
        """使用 bcrypt 哈希密码（返回 hash 和 salt）"""
        salt = bcrypt.gensalt().decode('utf-8')
        password_hash = bcrypt.hashpw(password.encode('utf-8'), salt.encode('utf-8')).decode('utf-8')
        return password_hash, salt
    
    def _verify_password(self, password: str, password_hash: str) -> bool:
        """验证密码"""
        return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))
    
    def _generate_user_id(self) -> str:
        """生成用户ID"""
        return f"user_{secrets.token_urlsafe(16)}"
    
    def _generate_tokens(self, user_id: str, username: str) -> Dict:
        """生成 JWT 访问令牌和刷新令牌"""
        # 访问令牌（24小时）
        access_token_expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = jwt.encode(
            {
                "sub": user_id,
                "username": username,
                "type": "access",
                "exp": access_token_expire,
                "iat": datetime.utcnow()
            },
            JWT_SECRET,
            algorithm=JWT_ALGORITHM
        )
        
        # 刷新令牌（7天）
        refresh_token_expire = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
        refresh_token = jwt.encode(
            {
                "sub": user_id,
                "username": username,
                "type": "refresh",
                "exp": refresh_token_expire,
                "iat": datetime.utcnow()
            },
            JWT_SECRET,
            algorithm=JWT_ALGORITHM
        )
        
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60
        }
    
    def validate_password_strength(self, password: str) -> PasswordStrength:
        """验证密码强度"""
        errors = []
        score = 0
        
        if len(password) < 8:
            errors.append("密码长度至少8位")
        else:
            score += 1
        
        if re.search(r'[A-Z]', password):
            score += 1
        else:
            errors.append("密码需要包含大写字母")
        
        if re.search(r'[a-z]', password):
            score += 1
        else:
            errors.append("密码需要包含小写字母")
        
        if re.search(r'\d', password):
            score += 1
        else:
            errors.append("密码需要包含数字")
        
        if re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
            score += 1
        else:
            errors.append("密码需要包含特殊字符")
        
        # 检查常见弱密码
        common_passwords = ['12345678', 'password', 'qwerty123', 'admin123', '11111111']
        if password.lower() in common_passwords:
            errors.append("密码过于简单，请使用更复杂的密码")
            score = max(0, score - 1)
        
        if len(errors) == 0:
            message = "密码强度: 强"
        elif len(errors) <= 2:
            message = f"密码强度: 中。{'; '.join(errors)}"
        else:
            message = f"密码强度: 弱。{'; '.join(errors)}"
        
        return PasswordStrength(
            is_valid=score >= 3,
            score=score,
            message=message,
            errors=errors
        )
    
    def _check_rate_limit(self, username: str, ip: str = None) -> bool:
        """检查登录限流"""
        key = f"{username}_{ip}" if ip else username
        now = time.time()
        
        if key not in self._login_attempts:
            self._login_attempts[key] = {"count": 0, "first_attempt": now}
            return True
        
        attempt = self._login_attempts[key]
        
        # 清除超过30分钟的记录
        if now - attempt["first_attempt"] > 1800:
            del self._login_attempts[key]
            return True
        
        # 10分钟内最多5次尝试
        if attempt["count"] >= 5:
            return False
        
        return True
    
    def _record_login_attempt(self, username: str, success: bool, ip: str = None):
        """记录登录尝试"""
        key = f"{username}_{ip}" if ip else username
        if key in self._login_attempts:
            if success:
                del self._login_attempts[key]
            else:
                self._login_attempts[key]["count"] += 1
    
    def _log_login(self, user_id: str, username: str, ip: str, user_agent: str, success: bool, message: str):
        """记录登录日志"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    INSERT INTO login_logs (user_id, username, ip_address, user_agent, success, message, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (user_id, username, ip, user_agent, 1 if success else 0, message, datetime.now()))
        except:
            pass  # 日志记录失败不影响主流程
    
    def register(self, username: str, password: str, email: str = None, 
                 phone: str = None, nickname: str = None, ip: str = None) -> Dict:
        """用户注册"""
        # 验证用户名
        if len(username) < 3 or len(username) > 20:
            return {"success": False, "error": "用户名长度应为3-20个字符"}
        
        if not re.match(r'^[a-zA-Z0-9_]+$', username):
            return {"success": False, "error": "用户名只能包含字母、数字和下划线"}
        
        # 验证密码强度
        strength = self.validate_password_strength(password)
        if not strength.is_valid:
            return {"success": False, "error": strength.message}
        
        # 验证邮箱格式
        if email:
            if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
                return {"success": False, "error": "邮箱格式不正确"}
        
        # 验证手机号
        if phone:
            if not re.match(r'^1[3-9]\d{9}$', phone):
                return {"success": False, "error": "手机号格式不正确"}
        
        user_id = self._generate_user_id()
        password_hash, salt = self._hash_password(password)
        
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    INSERT INTO users (id, username, email, phone, password_hash, salt, 
                                     nickname, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (user_id, username, email, phone, password_hash, salt, 
                      nickname or username, datetime.now(), datetime.now()))
                
                self._log_login(user_id, username, ip or "", "registration", True, "用户注册成功")
                
                # 生成令牌
                tokens = self._generate_tokens(user_id, username)
                
                return {
                    "success": True,
                    "user_id": user_id,
                    "username": username,
                    "nickname": nickname or username,
                    "access_token": tokens["access_token"],
                    "refresh_token": tokens["refresh_token"],
                    "expires_in": tokens["expires_in"]
                }
        except sqlite3.IntegrityError as e:
            if "username" in str(e):
                return {"success": False, "error": "用户名已存在"}
            return {"success": False, "error": "注册失败，请稍后重试"}
    
    def login(self, username: str, password: str, ip: str = None, user_agent: str = None) -> Dict:
        """用户登录"""
        # 限流检查
        if not self._check_rate_limit(username, ip):
            self._log_login("", username, ip or "", user_agent or "", False, "登录尝试过于频繁")
            return {"success": False, "error": "登录尝试过于频繁，请30分钟后重试"}
        
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("""
                SELECT id, username, nickname, password_hash, is_active, login_count
                FROM users 
                WHERE username = ?
            """, (username,)).fetchone()
            
            if not row:
                self._record_login_attempt(username, False, ip)
                self._log_login("", username, ip or "", user_agent or "", False, "用户名不存在")
                return {"success": False, "error": "用户名或密码错误"}
            
            if row["is_active"] != 1:
                self._record_login_attempt(username, False, ip)
                self._log_login(row["id"], username, ip or "", user_agent or "", False, "账号已被禁用")
                return {"success": False, "error": "账号已被禁用"}
            
            if not self._verify_password(password, row["password_hash"]):
                self._record_login_attempt(username, False, ip)
                self._log_login(row["id"], username, ip or "", user_agent or "", False, "密码错误")
                return {"success": False, "error": "用户名或密码错误"}
            
            # 登录成功
            self._record_login_attempt(username, True, ip)
            
            # 更新登录信息
            conn.execute("""
                UPDATE users 
                SET last_login = ?, last_login_ip = ?, login_count = login_count + 1, updated_at = ?
                WHERE id = ?
            """, (datetime.now(), ip or "", datetime.now(), row["id"]))
            
            self._log_login(row["id"], username, ip or "", user_agent or "", True, "登录成功")
            
            # 生成令牌
            tokens = self._generate_tokens(row["id"], username)
            
            return {
                "success": True,
                "user_id": row["id"],
                "username": row["username"],
                "nickname": row["nickname"],
                "access_token": tokens["access_token"],
                "refresh_token": tokens["refresh_token"],
                "expires_in": tokens["expires_in"]
            }
    
    def verify_token(self, token: str) -> Optional[Dict]:
        """验证 JWT 令牌"""
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            
            if payload.get("type") != "access":
                return None
            
            user_id = payload.get("sub")
            username = payload.get("username")
            
            if not user_id or not username:
                return None
            
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                row = conn.execute("""
                    SELECT id, username, nickname, role, is_active
                    FROM users WHERE id = ? AND is_active = 1
                """, (user_id,)).fetchone()
                
                if not row:
                    return None
                
                return {
                    "user_id": row["id"],
                    "username": row["username"],
                    "nickname": row["nickname"],
                    "role": row["role"]
                }
        except jwt.ExpiredSignatureError:
            return None
        except jwt.InvalidTokenError:
            return None
    
    def refresh_token(self, refresh_token: str) -> Optional[Dict]:
        """刷新访问令牌"""
        try:
            payload = jwt.decode(refresh_token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            
            if payload.get("type") != "refresh":
                return None
            
            user_id = payload.get("sub")
            username = payload.get("username")
            
            if not user_id or not username:
                return None
            
            with sqlite3.connect(self.db_path) as conn:
                row = conn.execute("SELECT id FROM users WHERE id = ? AND is_active = 1", (user_id,)).fetchone()
                if not row:
                    return None
            
            return self._generate_tokens(user_id, username)
        except:
            return None
    
    def get_user_by_id(self, user_id: str) -> Optional[Dict]:
        """获取用户信息"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("""
                SELECT id, username, email, phone, nickname, avatar, role, 
                       created_at, last_login, login_count
                FROM users WHERE id = ?
            """, (user_id,)).fetchone()
            return dict(row) if row else None


_user_service = None

def get_user_service() -> UserService:
    global _user_service
    if _user_service is None:
        _user_service = UserService()
    return _user_service
