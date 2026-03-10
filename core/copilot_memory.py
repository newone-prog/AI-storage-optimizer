"""
Copilot Memory -- SQLite Persistence for Learning & Self-Improvement
====================================================================
Stores every interaction, learned patterns, usage statistics, and
feedback so the copilot gets smarter over time.

Database location: %LOCALAPPDATA%\\StorageOptimizer\\copilot_memory.db

NOTE (user preference):  All caches and downloaded data go to E: drive,
never C:.  This rule applies to every project on this machine.
"""

import os
import re
import time
import uuid
import json
import hashlib
import sqlite3
from typing import Dict, List, Optional, Tuple, Any
from collections import defaultdict

from utils.logger import get_logger

logger = get_logger("CopilotMemory")

# Database lives alongside the existing telemetry DB
_APPDATA = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
MEMORY_DB_PATH = os.path.join(_APPDATA, "StorageOptimizer", "copilot_memory.db")


class CopilotMemory:
    """
    Persistent memory for the AI Co-Pilot.  Tracks:
      - Every interaction (query, intent, entities, response, action, rating)
      - User corrections (when the copilot misclassified)
      - Learned patterns (query -> correct intent mappings discovered over time)
      - Usage stats per intent (count, avg rating, last triggered)
      - Session metadata for context continuity
      - Web search cache
    """

    def __init__(self, db_path: str = None):
        self.db_path = db_path or MEMORY_DB_PATH
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()
        self._session_id = str(uuid.uuid4())[:12]
        self._interaction_counter = 0
        logger.info(
            f"CopilotMemory initialized | session={self._session_id} "
            f"| db={self.db_path}"
        )

    # ================================================================
    # Schema
    # ================================================================

    def _init_db(self):
        try:
            with sqlite3.connect(self.db_path) as conn:
                c = conn.cursor()

                # Every query / response pair
                c.execute("""
                    CREATE TABLE IF NOT EXISTS copilot_interactions (
                        id              TEXT PRIMARY KEY,
                        timestamp       REAL NOT NULL,
                        session_id      TEXT,
                        query           TEXT NOT NULL,
                        detected_intent TEXT,
                        confidence      REAL,
                        entities_json   TEXT,
                        response_text   TEXT,
                        action_name     TEXT,
                        action_params   TEXT,
                        rating          INTEGER DEFAULT 0,
                        corrected_intent TEXT,
                        feedback_text   TEXT
                    )
                """)

                # Patterns the copilot has learned from corrections / feedback
                c.execute("""
                    CREATE TABLE IF NOT EXISTS copilot_learned_patterns (
                        id              INTEGER PRIMARY KEY AUTOINCREMENT,
                        created_at      REAL NOT NULL,
                        updated_at      REAL NOT NULL,
                        query_pattern   TEXT NOT NULL,
                        correct_intent  TEXT NOT NULL,
                        score_boost     REAL DEFAULT 5.0,
                        use_count       INTEGER DEFAULT 0,
                        source          TEXT DEFAULT 'correction',
                        active          INTEGER DEFAULT 1
                    )
                """)

                # Aggregate stats per intent
                c.execute("""
                    CREATE TABLE IF NOT EXISTS copilot_usage_stats (
                        intent          TEXT PRIMARY KEY,
                        total_count     INTEGER DEFAULT 0,
                        positive_count  INTEGER DEFAULT 0,
                        negative_count  INTEGER DEFAULT 0,
                        correction_count INTEGER DEFAULT 0,
                        avg_confidence  REAL DEFAULT 0.0,
                        last_triggered  REAL
                    )
                """)

                # Brain modification history (audit trail for self-rewriting)
                c.execute("""
                    CREATE TABLE IF NOT EXISTS copilot_brain_audit (
                        id              INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp       REAL NOT NULL,
                        action          TEXT NOT NULL,
                        intent_name     TEXT,
                        field_changed   TEXT,
                        old_value       TEXT,
                        new_value       TEXT,
                        reason          TEXT,
                        success         INTEGER DEFAULT 1
                    )
                """)

                # Web-search result cache (on E: drive via the brain,
                # but the index lives here for fast lookup)
                c.execute("""
                    CREATE TABLE IF NOT EXISTS copilot_web_cache (
                        query_hash      TEXT PRIMARY KEY,
                        query           TEXT NOT NULL,
                        result_json     TEXT NOT NULL,
                        cached_at       REAL NOT NULL,
                        ttl_seconds     INTEGER DEFAULT 3600
                    )
                """)

                conn.commit()
                logger.info("CopilotMemory database tables verified.")
        except Exception as e:
            logger.error(f"Failed to init memory DB: {e}")

    # ================================================================
    # Interaction Logging
    # ================================================================

    def log_interaction(
        self,
        query: str,
        detected_intent: str,
        confidence: float,
        entities: Dict,
        response_text: str,
        action_name: Optional[str] = None,
        action_params: Optional[Dict] = None,
    ) -> str:
        """
        Log a single interaction.  Returns the interaction_id so the UI
        can later attach feedback to it.
        """
        interaction_id = str(uuid.uuid4())[:16]
        self._interaction_counter += 1
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """INSERT INTO copilot_interactions
                       (id, timestamp, session_id, query, detected_intent,
                        confidence, entities_json, response_text,
                        action_name, action_params)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        interaction_id,
                        time.time(),
                        self._session_id,
                        query,
                        detected_intent,
                        confidence,
                        json.dumps(entities),
                        response_text[:2000],
                        action_name,
                        json.dumps(action_params) if action_params else None,
                    ),
                )

                # Upsert usage stats
                conn.execute(
                    """INSERT INTO copilot_usage_stats
                           (intent, total_count, avg_confidence, last_triggered)
                       VALUES (?, 1, ?, ?)
                       ON CONFLICT(intent) DO UPDATE SET
                           total_count    = total_count + 1,
                           avg_confidence = (avg_confidence * total_count + ?)
                                            / (total_count + 1),
                           last_triggered = ?""",
                    (
                        detected_intent,
                        confidence,
                        time.time(),
                        confidence,
                        time.time(),
                    ),
                )
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to log interaction: {e}")
        return interaction_id

    @property
    def interaction_count(self) -> int:
        return self._interaction_counter

    # ================================================================
    # Feedback
    # ================================================================

    def log_feedback(self, interaction_id: str, rating: int, feedback_text: str = ""):
        """
        Attach feedback to an interaction.
        rating: +1 = thumbs up, -1 = thumbs down, 0 = neutral
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "UPDATE copilot_interactions SET rating=?, feedback_text=? WHERE id=?",
                    (rating, feedback_text, interaction_id),
                )

                row = conn.execute(
                    "SELECT detected_intent FROM copilot_interactions WHERE id=?",
                    (interaction_id,),
                ).fetchone()
                if row:
                    intent = row[0]
                    col = "positive_count" if rating > 0 else "negative_count"
                    if rating != 0:
                        conn.execute(
                            f"UPDATE copilot_usage_stats SET {col} = {col} + 1 WHERE intent=?",
                            (intent,),
                        )
                conn.commit()
                logger.info(f"Feedback logged: {interaction_id} -> rating={rating}")
        except Exception as e:
            logger.error(f"Failed to log feedback: {e}")

    # ================================================================
    # Corrections
    # ================================================================

    def log_correction(self, interaction_id: str, correct_intent: str):
        """
        User corrects the copilot's intent classification.
        Creates / strengthens a learned pattern for future use.
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                row = conn.execute(
                    "SELECT query, detected_intent FROM copilot_interactions WHERE id=?",
                    (interaction_id,),
                ).fetchone()
                if not row:
                    return

                query, old_intent = row
                conn.execute(
                    "UPDATE copilot_interactions SET corrected_intent=? WHERE id=?",
                    (correct_intent, interaction_id),
                )

                normalized = re.sub(r"[^\w\s]", "", query.lower()).strip()
                existing = conn.execute(
                    """SELECT id, score_boost, use_count
                       FROM copilot_learned_patterns
                       WHERE query_pattern=? AND correct_intent=?""",
                    (normalized, correct_intent),
                ).fetchone()

                if existing:
                    conn.execute(
                        """UPDATE copilot_learned_patterns
                           SET score_boost = MIN(score_boost + 1.0, 50.0),
                               use_count  = use_count + 1,
                               updated_at = ?
                           WHERE id=?""",
                        (time.time(), existing[0]),
                    )
                else:
                    conn.execute(
                        """INSERT INTO copilot_learned_patterns
                           (created_at, updated_at, query_pattern, correct_intent,
                            score_boost, source)
                           VALUES (?, ?, ?, ?, 5.0, 'correction')""",
                        (time.time(), time.time(), normalized, correct_intent),
                    )

                conn.execute(
                    """UPDATE copilot_usage_stats
                       SET correction_count = correction_count + 1
                       WHERE intent=?""",
                    (old_intent,),
                )
                conn.commit()
                logger.info(
                    f"Correction: '{query[:50]}' | {old_intent} -> {correct_intent}"
                )
        except Exception as e:
            logger.error(f"Failed to log correction: {e}")

    # ================================================================
    # Learned Patterns
    # ================================================================

    def get_learned_patterns(self) -> List[Dict]:
        """Returns all active learned patterns for the brain overlay."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    """SELECT query_pattern, correct_intent, score_boost,
                              use_count, source
                       FROM copilot_learned_patterns
                       WHERE active = 1
                       ORDER BY use_count DESC, score_boost DESC"""
                ).fetchall()
                return [dict(r) for r in rows]
        except Exception as e:
            logger.error(f"Failed to get learned patterns: {e}")
            return []

    # ================================================================
    # Usage Stats
    # ================================================================

    def get_usage_stats(self) -> Dict[str, Dict]:
        """Returns usage stats keyed by intent name."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    "SELECT * FROM copilot_usage_stats ORDER BY total_count DESC"
                ).fetchall()
                return {r["intent"]: dict(r) for r in rows}
        except Exception as e:
            logger.error(f"Failed to get usage stats: {e}")
            return {}

    # ================================================================
    # Suggestion Generation
    # ================================================================

    def get_top_suggestions(self, n: int = 4) -> List[str]:
        """
        Most-frequently-used queries, weighted by positive feedback.
        Used to offer personalized quick suggestions.
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                rows = conn.execute(
                    """SELECT query, COUNT(*) as cnt,
                              SUM(CASE WHEN rating > 0 THEN 1 ELSE 0 END) as pos
                       FROM copilot_interactions
                       WHERE rating >= 0
                       GROUP BY query
                       ORDER BY (cnt + pos * 2) DESC
                       LIMIT ?""",
                    (n * 3,),
                ).fetchall()

                seen_intents = set()
                suggestions = []
                for query, cnt, pos in rows:
                    intent_row = conn.execute(
                        "SELECT detected_intent FROM copilot_interactions WHERE query=? LIMIT 1",
                        (query,),
                    ).fetchone()
                    intent = intent_row[0] if intent_row else ""
                    if intent not in seen_intents:
                        seen_intents.add(intent)
                        suggestions.append(query)
                    if len(suggestions) >= n:
                        break
                return suggestions
        except Exception as e:
            logger.error(f"Failed to get suggestions: {e}")
            return []

    # ================================================================
    # Rephrase Detection
    # ================================================================

    def detect_rephrase(self, query: str, lookback: int = 5) -> Optional[str]:
        """
        If the current query looks like a rephrase of a recent
        negatively-rated query, return the corrected/original intent
        so the classifier can bias towards it.
        """
        try:
            normalized = re.sub(r"[^\w\s]", "", query.lower()).strip()
            tokens = set(normalized.split())
            if not tokens:
                return None

            with sqlite3.connect(self.db_path) as conn:
                rows = conn.execute(
                    """SELECT query, detected_intent, corrected_intent
                       FROM copilot_interactions
                       WHERE session_id=? AND rating < 0
                       ORDER BY timestamp DESC
                       LIMIT ?""",
                    (self._session_id, lookback),
                ).fetchall()

                for prev_query, prev_intent, corrected in rows:
                    prev_norm = re.sub(r"[^\w\s]", "", prev_query.lower()).strip()
                    prev_tokens = set(prev_norm.split())
                    overlap = len(tokens & prev_tokens)
                    union = len(tokens | prev_tokens)
                    if union > 0 and overlap / union > 0.4:
                        return corrected or prev_intent
            return None
        except Exception as e:
            logger.error(f"Rephrase detection error: {e}")
            return None

    # ================================================================
    # Brain Audit Trail
    # ================================================================

    def log_brain_change(
        self,
        action: str,
        intent_name: str = "",
        field_changed: str = "",
        old_value: str = "",
        new_value: str = "",
        reason: str = "",
        success: bool = True,
    ):
        """Log any modification the brain makes to itself."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """INSERT INTO copilot_brain_audit
                       (timestamp, action, intent_name, field_changed,
                        old_value, new_value, reason, success)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        time.time(),
                        action,
                        intent_name,
                        field_changed,
                        str(old_value)[:500],
                        str(new_value)[:500],
                        reason,
                        1 if success else 0,
                    ),
                )
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to log brain change: {e}")

    def get_recent_audit(self, n: int = 20) -> List[Dict]:
        """Returns recent brain modification audit entries."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    "SELECT * FROM copilot_brain_audit ORDER BY timestamp DESC LIMIT ?",
                    (n,),
                ).fetchall()
                return [dict(r) for r in rows]
        except Exception as e:
            logger.error(f"Failed to get audit: {e}")
            return []

    # ================================================================
    # Web Cache
    # ================================================================

    def cache_web_result(self, query: str, result: Dict, ttl: int = 3600):
        """Cache a web-search result (index here, heavy data on E: if needed)."""
        query_hash = hashlib.md5(query.lower().strip().encode()).hexdigest()
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """INSERT OR REPLACE INTO copilot_web_cache
                       (query_hash, query, result_json, cached_at, ttl_seconds)
                       VALUES (?, ?, ?, ?, ?)""",
                    (query_hash, query, json.dumps(result), time.time(), ttl),
                )
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to cache web result: {e}")

    def get_cached_web_result(self, query: str) -> Optional[Dict]:
        """Retrieve a cached web result if still within TTL."""
        query_hash = hashlib.md5(query.lower().strip().encode()).hexdigest()
        try:
            with sqlite3.connect(self.db_path) as conn:
                row = conn.execute(
                    """SELECT result_json, cached_at, ttl_seconds
                       FROM copilot_web_cache WHERE query_hash=?""",
                    (query_hash,),
                ).fetchone()
                if row:
                    result_json, cached_at, ttl = row
                    if time.time() - cached_at < ttl:
                        return json.loads(result_json)
                    # Expired
                    conn.execute(
                        "DELETE FROM copilot_web_cache WHERE query_hash=?",
                        (query_hash,),
                    )
                    conn.commit()
        except Exception as e:
            logger.error(f"Failed to get cached web result: {e}")
        return None

    # ================================================================
    # Analytics  (used by brain for self-reflection)
    # ================================================================

    def get_interaction_count_total(self) -> int:
        """Total interactions across all sessions."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                row = conn.execute(
                    "SELECT COUNT(*) FROM copilot_interactions"
                ).fetchone()
                return row[0] if row else 0
        except Exception:
            return 0

    def get_misclassification_rate(self) -> float:
        """Fraction of interactions that were corrected."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                total = conn.execute(
                    "SELECT COUNT(*) FROM copilot_interactions"
                ).fetchone()[0]
                corrected = conn.execute(
                    "SELECT COUNT(*) FROM copilot_interactions "
                    "WHERE corrected_intent IS NOT NULL"
                ).fetchone()[0]
                return corrected / max(total, 1)
        except Exception:
            return 0.0

    def get_negative_feedback_intents(
        self, min_count: int = 2
    ) -> List[Tuple[str, int]]:
        """Intents getting the most thumbs-down.  Brain targets these."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                rows = conn.execute(
                    """SELECT detected_intent, COUNT(*) as neg_count
                       FROM copilot_interactions
                       WHERE rating < 0
                       GROUP BY detected_intent
                       HAVING neg_count >= ?
                       ORDER BY neg_count DESC""",
                    (min_count,),
                ).fetchall()
                return [(r[0], r[1]) for r in rows]
        except Exception:
            return []

    def get_recent_corrections(self, n: int = 50) -> List[Dict]:
        """Recent corrections for the brain's self-reflection pass."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    """SELECT query, detected_intent, corrected_intent, confidence
                       FROM copilot_interactions
                       WHERE corrected_intent IS NOT NULL
                       ORDER BY timestamp DESC LIMIT ?""",
                    (n,),
                ).fetchall()
                return [dict(r) for r in rows]
        except Exception:
            return []

    def get_recent_negative_queries(self, n: int = 30) -> List[Dict]:
        """Recent negatively-rated queries -- brain studies these."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    """SELECT query, detected_intent, confidence, feedback_text
                       FROM copilot_interactions
                       WHERE rating < 0
                       ORDER BY timestamp DESC LIMIT ?""",
                    (n,),
                ).fetchall()
                return [dict(r) for r in rows]
        except Exception:
            return []

    # ================================================================
    # Maintenance
    # ================================================================

    def cleanup_old_data(self, max_age_days: int = 90):
        """Prune interactions older than max_age_days to keep DB compact."""
        cutoff = time.time() - (max_age_days * 86400)
        try:
            with sqlite3.connect(self.db_path) as conn:
                deleted = conn.execute(
                    "DELETE FROM copilot_interactions WHERE timestamp < ?",
                    (cutoff,),
                ).rowcount
                conn.execute(
                    "DELETE FROM copilot_web_cache WHERE cached_at + ttl_seconds < ?",
                    (time.time(),),
                )
                conn.commit()
                if deleted:
                    logger.info(f"Memory cleanup: removed {deleted} old interactions.")
        except Exception as e:
            logger.error(f"Memory cleanup error: {e}")
