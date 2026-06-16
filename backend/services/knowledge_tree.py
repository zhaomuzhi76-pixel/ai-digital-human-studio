# backend/services/knowledge_tree.py
"""
知识树服务 - 类 OpenHuman 记忆树
"""

import os
import json
import hashlib
import sqlite3
from typing import List, Dict, Any, Optional
from datetime import datetime
import threading


class KnowledgeTree:
    """知识树服务"""
    
    def __init__(self, storage_path: str = "./backend/storage/knowledge_tree"):
        self.storage_path = os.path.abspath(storage_path)
        os.makedirs(self.storage_path, exist_ok=True)
        self.db_path = os.path.join(self.storage_path, "knowledge.db")
        self._init_db()
        self._lock = threading.Lock()
    
    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS nodes (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    content TEXT,
                    summary TEXT,
                    source TEXT,
                    parent_id TEXT,
                    created_at TIMESTAMP,
                    category TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS categories (
                    name TEXT PRIMARY KEY,
                    description TEXT,
                    created_at TIMESTAMP
                )
            """)
    
    def add_document(self, content: str, title: str, source: str = "file", 
                     category: str = None) -> str:
        with self._lock:
            summary = content[:500] + "..." if len(content) > 500 else content
            if category is None:
                category = "其他"
            
            node_id = hashlib.md5(f"{title}_{datetime.now()}".encode()).hexdigest()
            
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    INSERT INTO nodes (id, title, content, summary, source, parent_id, created_at, category)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (node_id, title, content, summary, source, None, datetime.now(), category))
            
            return node_id
    
    def search(self, query: str, max_results: int = 10) -> List[Dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT id, title, summary, source, category, created_at
                FROM nodes
                WHERE title LIKE ? OR content LIKE ? OR summary LIKE ?
                ORDER BY created_at DESC
                LIMIT ?
            """, (f"%{query}%", f"%{query}%", f"%{query}%", max_results)).fetchall()
            return [dict(row) for row in rows]
    
    def get_detailed_context(self, query: str = None, max_tokens: int = 1500) -> str:
        if query:
            results = self.search(query, max_results=3)
            if results:
                context = ["## 📚 相关知识库文档\n"]
                for r in results:
                    context.append(f"\n### {r['title']}\n")
                    context.append(f"{r['summary']}...\n")
                return "".join(context)
        return ""


_knowledge_tree = None

def get_knowledge_tree() -> KnowledgeTree:
    global _knowledge_tree
    if _knowledge_tree is None:
        _knowledge_tree = KnowledgeTree()
    return _knowledge_tree
