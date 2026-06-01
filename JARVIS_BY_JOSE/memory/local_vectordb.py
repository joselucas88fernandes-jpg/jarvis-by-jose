"""
Local Unified Semantic Memory — LanceDB + sentence-transformers
==============================================================
Fully offline embedding generation using all-MiniLM-L6-v2.
"""

import sys
import threading
import uuid
import json
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any

import numpy as np

def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent

BASE_DIR = get_base_dir()
DB_PATH  = BASE_DIR / "memory" / "lancedb_unified"

# ── Model singleton ────────────────────────────────────────────────────────────
_model      = None
_model_lock = threading.Lock()

def _get_model():
    global _model
    if _model is not None:
        return _model
    with _model_lock:
        if _model is None:
            try:
                from sentence_transformers import SentenceTransformer
                print("[VectorDB] 📦 Loading sentence-transformer model…")
                _model = SentenceTransformer("all-MiniLM-L6-v2")
                print("[VectorDB] ✅ Model loaded (all-MiniLM-L6-v2, 384-dim)")
            except Exception as e:
                print(f"[VectorDB] ❌ Model load failed: {e}")
                _model = None
    return _model


def generate_embedding(text: str) -> list[float]:
    model = _get_model()
    if model is None:
        return [0.0] * 384
    try:
        vec = model.encode(text, convert_to_numpy=True, normalize_embeddings=True)
        return vec.tolist()
    except Exception as e:
        print(f"[VectorDB] ⚠️ Embedding error: {e}")
        return [0.0] * 384


# ── LanceDB schema & connection ───────────────────────────────────────────────
_db_lock = threading.Lock()

def _get_db():
    import lancedb
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return lancedb.connect(str(DB_PATH))

def _get_table():
    import pyarrow as pa
    db = _get_db()
    
    schema = pa.schema([
        pa.field("id",           pa.utf8()),
        pa.field("vector",       pa.list_(pa.float32(), 384)),
        pa.field("text",         pa.utf8()),
        pa.field("theme",        pa.utf8()),
        pa.field("access_count", pa.int64()),
        pa.field("timestamp",    pa.utf8()),
    ])

    if "memories" not in db.table_names():
        return db.create_table("memories", schema=schema)
    return db.open_table("memories")


# ── Background Journaling Logic ──────────────────────────────────────────────

def add_memory_async(raw_text: str, client: Any):
    """
    Called by the main AI. 
    Triggers a background thread to evaluate the memory and save it.
    """
    threading.Thread(target=_journal_memory, args=(raw_text, client), daemon=True).start()

def _journal_memory(raw_text: str, client: Any):
    try:
        # 1. Evaluate with Gemini
        prompt = (
            f"Evaluate the following interaction and extract the core fact/memory.\n"
            f"Interaction: \"{raw_text}\"\n\n"
            f"Return ONLY a JSON with two fields:\n"
            f"- 'text': The concise core memory (e.g., 'User likes pizza')\n"
            f"- 'theme': One of ['technical', 'personal', 'projects', 'system']\n"
        )
        
        response = client.models.generate_content(
            model="gemini-2.0-flash-lite",
            contents=prompt,
            config={'response_mime_type': 'application/json'}
        )
        
        eval_data = json.loads(response.text)
        mem_text = eval_data.get("text", raw_text)
        theme = eval_data.get("theme", "personal")
        
        # 2. Embed and Store
        vector = generate_embedding(mem_text)
        
        with _db_lock:
            tbl = _get_table()
            tbl.add([{
                "id":           str(uuid.uuid4()),
                "vector":       [float(v) for v in vector],
                "text":         mem_text,
                "theme":        theme,
                "access_count": 1,
                "timestamp":    datetime.now().isoformat(),
            }])
            print(f"[VectorDB] 💾 Journaled: {theme} - {mem_text}")
            
    except Exception as e:
        print(f"[VectorDB] ❌ Journaling failed: {e}")

# ── Retrieval & CRUD ─────────────────────────────────────────────────────────

def query_memories(query_text: str, top_k: int = 5) -> list[dict]:
    try:
        query_vector = generate_embedding(query_text)
        tbl = _get_table()
        
        # Search
        raw = tbl.search(query_vector).limit(top_k).to_list()
        
        results = []
        for row in raw:
            res = {
                "id":           row["id"],
                "text":         row["text"],
                "theme":        row["theme"],
                "access_count": int(row["access_count"]),
                "timestamp":    row["timestamp"],
                "similarity":   float(1.0 - row.get("_distance", 0.0)),
            }
            results.append(res)
            # Increment access count
            _increment_access_async(row["id"])
            
        return results
    except Exception as e:
        print(f"[VectorDB] ⚠️ Query error: {e}")
        return []

def _increment_access_async(memory_id: str):
    threading.Thread(target=_increment_access, args=(memory_id,), daemon=True).start()

def _increment_access(memory_id: str):
    try:
        with _db_lock:
            tbl = _get_table()
            # Simple way to increment in LanceDB
            df = tbl.to_pandas()
            mask = df["id"] == memory_id
            if mask.any():
                new_count = int(df.loc[mask, "access_count"].iloc[0]) + 1
                tbl.update(f"id = '{memory_id}'", {"access_count": new_count})
    except Exception as e:
        print(f"[VectorDB] ⚠️ Increment error: {e}")

def update_memory(memory_id: str, new_text: str):
    with _db_lock:
        try:
            vector = generate_embedding(new_text)
            tbl = _get_table()
            tbl.update(f"id = '{memory_id}'", {
                "text": new_text,
                "vector": [float(v) for v in vector],
                "timestamp": datetime.now().isoformat()
            })
            print(f"[VectorDB] 📝 Updated: {memory_id}")
        except Exception as e:
            print(f"[VectorDB] ❌ Update error: {e}")

def delete_memory(memory_id: str):
    with _db_lock:
        try:
            tbl = _get_table()
            tbl.delete(f"id = '{memory_id}'")
            print(f"[VectorDB] 🗑️ Deleted: {memory_id}")
        except Exception as e:
            print(f"[VectorDB] ❌ Delete error: {e}")

def get_all_memories() -> list[dict]:
    try:
        tbl = _get_table()
        df = tbl.to_pandas()
        if df.empty:
            return []
        return df.drop(columns=["vector"]).to_dict(orient="records")
    except Exception:
        return []

def initialize_db():
    try:
        _get_table()
    except Exception as e:
        print(f"[VectorDB] ⚠️ Init error: {e}")
