# backend/services/memory_service.py
"""
记忆服务 - 为数字人添加长期记忆
"""

import os
import sqlite3
import json
import re
from typing import List, Dict, Optional
from datetime import datetime, timedelta
import threading


class MemoryService:
    """长期记忆服务"""
    
    def __init__(self, db_path: str = "./backend/storage/memory/memory.db"):
        self.db_path = os.path.abspath(db_path)
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()
        self._lock = threading.Lock()
    
    def _init_db(self):
        """初始化数据库"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT,
                    session_id TEXT,
                    role TEXT,
                    content TEXT,
                    summary TEXT,
                    created_at TIMESTAMP,
                    importance INTEGER DEFAULT 1
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS user_profile (
                    user_id TEXT PRIMARY KEY,
                    preferences TEXT,
                    habits TEXT,
                    updated_at TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT,
                    fact TEXT,
                    confidence REAL DEFAULT 0.8,
                    created_at TIMESTAMP,
                    last_accessed TIMESTAMP,
                    category TEXT
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_conversations_user ON conversations(user_id, created_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_facts_user ON facts(user_id)")
    
    def add_conversation(self, user_id: str, session_id: str, 
                         role: str, content: str, importance: int = 1) -> int:
        """添加对话记录"""
        with self._lock:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute("""
                    INSERT INTO conversations (user_id, session_id, role, content, created_at, importance)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (user_id, session_id, role, content, datetime.now(), importance))
                
                if role == "user":
                    facts = self._extract_facts(content)
                    for fact in facts:
                        self._add_fact_internal(conn, user_id, fact)
                
                return cursor.lastrowid
    
    def _add_fact_internal(self, conn, user_id: str, fact: str):
        """内部添加事实方法"""
        conn.execute("""
            INSERT OR REPLACE INTO facts (user_id, fact, confidence, created_at, last_accessed)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, fact, 0.8, datetime.now(), datetime.now()))
    
    def _extract_facts(self, text: str) -> List[str]:
        """从文本中提取事实（只从陈述句中提取）"""
        facts = []
        
        # 如果是疑问句，不提取事实
        if text.strip().endswith('？') or text.strip().endswith('?'):
            return facts
        
        # 检查是否包含疑问词
        question_words = ['什么', '谁', '哪个', '怎么', '如何', '为什么', '哪儿', '哪里']
        for qw in question_words:
            if qw in text:
                # 简单启发：如果是问句，跳过
                if text.strip().startswith(qw):
                    return facts
        
        # 姓名提取
        name_patterns = [
            r'我叫\s*([\u4e00-\u9fa5]{2,4})',
            r'我是\s*([\u4e00-\u9fa5]{2,4})',
            r'我的名字是\s*([\u4e00-\u9fa5]{2,4})',
        ]
        for pattern in name_patterns:
            match = re.search(pattern, text)
            if match:
                name = match.group(1)
                if len(name) >= 2 and name not in ["什么", "哪个", "谁"]:
                    facts.append(f"identity: {name}")
                    print(f"[记忆] 提取姓名: {name}")
        
        # 喜好提取
        preference_patterns = [
            r'我喜欢\s*([^，,。.!！?？\s]{1,30})',
            r'我爱\s*([^，,。.!！?？\s]{1,30})',
            r'我特别喜欢\s*([^，,。.!！?？\s]{1,30})',
        ]
        for pattern in preference_patterns:
            match = re.search(pattern, text)
            if match:
                pref = match.group(1)
                if pref and len(pref) >= 2 and pref not in ["什么", "哪个", "谁", "怎么"]:
                    facts.append(f"preference: {pref}")
                    print(f"[记忆] 提取喜好: {pref}")
        
        return list(set(facts))
    
    def get_recent_conversations(self, user_id: str, hours: int = 24, 
                                  limit: int = 10) -> List[Dict]:
        """获取最近对话"""
        cutoff = datetime.now() - timedelta(hours=hours)
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT role, content, created_at 
                FROM conversations 
                WHERE user_id = ? AND created_at > ?
                ORDER BY created_at DESC
                LIMIT ?
            """, (user_id, cutoff, limit)).fetchall()
            return [dict(row) for row in rows]
    
    def get_conversation_history(self, user_id: str, session_id: str = None,
                                  limit: int = 20) -> List[Dict]:
        """获取对话历史"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            if session_id:
                rows = conn.execute("""
                    SELECT role, content, created_at 
                    FROM conversations 
                    WHERE user_id = ? AND session_id = ?
                    ORDER BY created_at ASC
                    LIMIT ?
                """, (user_id, session_id, limit)).fetchall()
            else:
                rows = conn.execute("""
                    SELECT role, content, created_at, session_id
                    FROM conversations 
                    WHERE user_id = ?
                    ORDER BY created_at DESC
                    LIMIT ?
                """, (user_id, limit)).fetchall()
            return [dict(row) for row in rows]
    
    def get_facts(self, user_id: str, limit: int = 30) -> List[Dict]:
        """获取用户事实"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT fact, confidence, created_at, category 
                FROM facts 
                WHERE user_id = ? 
                ORDER BY confidence DESC, last_accessed DESC
                LIMIT ?
            """, (user_id, limit)).fetchall()
            return [dict(row) for row in rows]
    
    def get_facts_text(self, user_id: str, limit: int = 20) -> str:
        """获取用户事实（文本格式）"""
        facts = self.get_facts(user_id, limit)
        if not facts:
            return ""
        
        lines = ["## 👤 关于用户的已知信息\n"]
        for fact in facts:
            lines.append(f"- {fact['fact']}\n")
        return "".join(lines)
    
    def update_preference(self, user_id: str, preference: str):
        """更新用户偏好"""
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT preferences FROM user_profile WHERE user_id = ?", (user_id,)
            ).fetchone()
            
            if row and row[0]:
                try:
                    prefs = json.loads(row[0])
                except:
                    prefs = []
            else:
                prefs = []
            
            if preference not in prefs:
                prefs.append(preference)
            
            conn.execute("""
                INSERT OR REPLACE INTO user_profile (user_id, preferences, updated_at)
                VALUES (?, ?, ?)
            """, (user_id, json.dumps(prefs), datetime.now()))
    
    def get_user_profile(self, user_id: str) -> Dict:
        """获取用户画像"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT preferences, habits, updated_at FROM user_profile WHERE user_id = ?",
                (user_id,)
            ).fetchone()
            
            if row:
                result = dict(row)
                if result.get("preferences"):
                    try:
                        result["preferences"] = json.loads(result["preferences"])
                    except:
                        result["preferences"] = []
                return result
            return {"preferences": [], "habits": None}
    
    def get_memory_context(self, user_id: str, query: str = None, 
                           max_tokens: int = 1000) -> str:
        """获取记忆上下文"""
        parts = []
        
        facts_text = self.get_facts_text(user_id)
        if facts_text:
            parts.append(facts_text)
        
        profile = self.get_user_profile(user_id)
        if profile.get("preferences"):
            parts.append("## 📝 用户偏好\n")
            for pref in profile["preferences"][:5]:
                parts.append(f"- {pref}\n")
        
        recent = self.get_recent_conversations(user_id, hours=72, limit=5)
        if recent:
            parts.append("\n## 💬 最近的对话\n")
            for conv in recent:
                role_name = "用户" if conv["role"] == "user" else "助手"
                content = conv["content"][:100]
                parts.append(f"- {role_name}: {content}...\n")
        
        context = "".join(parts)
        
        if len(context) > max_tokens:
            context = context[:max_tokens] + "...\n"
        
        return context
    
    def clear_old_memories(self, days: int = 30):
        """清理旧记忆"""
        cutoff = datetime.now() - timedelta(days=days)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                DELETE FROM conversations 
                WHERE created_at < ? AND importance < 2
            """, (cutoff,))
            conn.execute("""
                UPDATE facts SET last_accessed = ?
                WHERE last_accessed < ?
            """, (datetime.now(), cutoff))


_memory_service = None

def get_memory_service() -> MemoryService:
    global _memory_service
    if _memory_service is None:
        _memory_service = MemoryService()
    return _memory_service
