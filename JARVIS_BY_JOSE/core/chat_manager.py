import sqlite3
import uuid
import json
import threading
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional, Any

def get_base_dir() -> Path:
    return Path(__file__).resolve().parent.parent

BASE_DIR = get_base_dir()
DB_PATH = BASE_DIR / "memory" / "chat_history.db"

class ChatManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._init_db()
        self.active_chat_id: Optional[str] = None
        self.is_temporary = False
        self.temp_messages: List[Dict[str, str]] = []

    def _init_db(self):
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            conn = sqlite3.connect(str(DB_PATH))
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS chats (
                    chat_id TEXT PRIMARY KEY,
                    title TEXT,
                    created_at TEXT,
                    is_archived INTEGER DEFAULT 0
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id TEXT,
                    role TEXT,
                    content TEXT,
                    timestamp TEXT,
                    FOREIGN KEY (chat_id) REFERENCES chats(chat_id)
                )
            """)
            conn.commit()
            conn.close()

    def create_chat(self, title: str = "New Conversation", temporary: bool = False) -> str:
        chat_id = str(uuid.uuid4())[:8]
        self.is_temporary = temporary
        self.active_chat_id = chat_id
        
        if temporary:
            self.temp_messages = []
            print(f"[ChatManager] 🌀 Started temporary chat: {chat_id}")
            return chat_id
            
        with self._lock:
            conn = sqlite3.connect(str(DB_PATH))
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO chats (chat_id, title, created_at) VALUES (?, ?, ?)",
                (chat_id, title, datetime.now().isoformat())
            )
            conn.commit()
            conn.close()
        
        print(f"[ChatManager] 💾 Created persistent chat: {chat_id} - {title}")
        return chat_id

    def add_message(self, role: str, content: str):
        if not self.active_chat_id:
            self.create_chat()
            
        timestamp = datetime.now().isoformat()
        
        if self.is_temporary:
            self.temp_messages.append({"role": role, "content": content})
            return

        with self._lock:
            conn = sqlite3.connect(str(DB_PATH))
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO messages (chat_id, role, content, timestamp) VALUES (?, ?, ?, ?)",
                (self.active_chat_id, role, content, timestamp)
            )
            conn.commit()
            conn.close()

    def get_messages(self, chat_id: str) -> List[Dict[str, str]]:
        if self.is_temporary and chat_id == self.active_chat_id:
            return self.temp_messages
            
        with self._lock:
            conn = sqlite3.connect(str(DB_PATH))
            cursor = conn.cursor()
            cursor.execute(
                "SELECT role, content FROM messages WHERE chat_id = ? ORDER BY id ASC",
                (chat_id,)
            )
            rows = cursor.fetchall()
            conn.close()
            return [{"role": r, "content": c} for r, c in rows]

    def list_chats(self) -> List[Dict[str, Any]]:
        with self._lock:
            conn = sqlite3.connect(str(DB_PATH))
            cursor = conn.cursor()
            cursor.execute("SELECT chat_id, title, created_at FROM chats WHERE is_archived = 0 ORDER BY created_at DESC")
            rows = cursor.fetchall()
            conn.close()
            return [{"chat_id": r[0], "title": r[1], "created_at": r[2]} for r in rows]

    def rename_chat(self, chat_id: str, new_title: str):
        with self._lock:
            conn = sqlite3.connect(str(DB_PATH))
            cursor = conn.cursor()
            cursor.execute("UPDATE chats SET title = ? WHERE chat_id = ?", (new_title, chat_id))
            conn.commit()
            conn.close()

    def delete_chat(self, chat_id: str):
        with self._lock:
            conn = sqlite3.connect(str(DB_PATH))
            cursor = conn.cursor()
            cursor.execute("DELETE FROM messages WHERE chat_id = ?", (chat_id,))
            cursor.execute("DELETE FROM chats WHERE chat_id = ?", (chat_id,))
            conn.commit()
            conn.close()
        if self.active_chat_id == chat_id:
            self.active_chat_id = None
            self.temp_messages = []
