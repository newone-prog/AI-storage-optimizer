"""
Copilot Brain -- Self-Improvement Engine
========================================
The brain is a mutable overlay on top of the hardcoded INTENTS dict.
It can rewrite its own intent definitions, add new intents, adjust
weights, add keywords/patterns, and store response templates.

Three-layer architecture:
  Layer 0  -- Hardcoded INTENTS in copilot.py (immutable safety net)
  Layer 1  -- Brain file at %APPDATA%\\StorageOptimizer\\copilot_brain.json
              (mutable, persisted, the copilot's learned knowledge)
  Layer 2  -- _active_intents (runtime merge of L0 + L1)

The copilot has FULL POWER to rewrite Layer 1.  It can:
  - Add/remove keywords and regex patterns on any intent
  - Change weight values freely
  - Create entirely new intent categories
  - Add response templates
  - Override fallback behavior

Safety (minimal, sensible):
  - Atomic writes (tmp -> backup -> replace)
  - One backup kept for rollback
  - Regex patterns are test-compiled before saving
  - Smoke test: 5 canonical queries must classify correctly
  - Auto-rollback if smoke test fails
  - Full audit trail in copilot_memory.db

Internet access: Uses urllib to query DuckDuckGo Instant Answers (free,
no API key) and caches results.  Falls back gracefully when offline.

NOTE (user preference):  All caches / downloads go to E: drive, not C:.
"""

import os
import re
import json
import time
import copy
import shutil
from typing import Dict, List, Optional, Any, Tuple
from collections import defaultdict

from utils.logger import get_logger

logger = get_logger("CopilotBrain")

# Brain file location
_APPDATA = os.environ.get("APPDATA", os.path.expanduser("~"))
BRAIN_DIR = os.path.join(_APPDATA, "StorageOptimizer")
BRAIN_FILE = os.path.join(BRAIN_DIR, "copilot_brain.json")
BRAIN_BACKUP = os.path.join(BRAIN_DIR, "copilot_brain.backup.json")

# Cache directory on E: drive (user preference)
CACHE_DIR = os.path.join("E:\\", "StorageOptimizer_Cache")

# Smoke test: these canonical queries MUST still classify correctly
# after any brain modification.  If they don't, we auto-rollback.
SMOKE_TESTS = [
    ("scan my storage", "scan_storage"),
    ("clean up my disk", "clean_storage"),
    ("show disk usage", "disk_usage"),
    ("hello", "greeting"),
    ("what can you do", "help"),
]

# Default empty brain
_EMPTY_BRAIN = {
    "version": 1,
    "last_modified": 0.0,
    "interaction_count_at_last_reflect": 0,
    "modifications": {},
    "new_intents": {},
    "response_templates": {},
    "personality_notes": "",
    "custom_fallback_hints": [],
}


class CopilotBrain:
    """
    Self-improvement engine for the AI Co-Pilot.

    The brain merges its learned modifications with the hardcoded INTENTS
    to produce active_intents -- the runtime intent dict used by the
    classifier.

    It has full freedom to modify itself (add keywords, patterns, weights,
    new intents, response templates) with just enough safety to not break
    itself (atomic saves, backups, smoke tests, audit trail).
    """

    def __init__(self, base_intents: Dict, memory=None):
        """
        Args:
            base_intents: The hardcoded INTENTS dict from copilot.py (Layer 0)
            memory: Optional CopilotMemory instance for audit logging
        """
        self._base_intents = copy.deepcopy(base_intents)
        self._memory = memory
        self._brain_data = copy.deepcopy(_EMPTY_BRAIN)
        self._active_intents: Dict = {}
        self._ensure_dirs()
        self.load()
        logger.info("CopilotBrain initialized | brain_file=%s", BRAIN_FILE)

    def _ensure_dirs(self):
        os.makedirs(BRAIN_DIR, exist_ok=True)
        os.makedirs(CACHE_DIR, exist_ok=True)

    # ================================================================
    # Load / Save / Merge
    # ================================================================

    def load(self):
        """Load brain file from disk and merge with base intents."""
        if os.path.exists(BRAIN_FILE):
            try:
                with open(BRAIN_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                # Validate structure
                if isinstance(data, dict) and "version" in data:
                    self._brain_data = data
                    logger.info(
                        "Brain file loaded. Modifications: %d, New intents: %d",
                        len(data.get("modifications", {})),
                        len(data.get("new_intents", {})),
                    )
                else:
                    logger.warning(
                        "Brain file has invalid structure, using empty brain."
                    )
            except (json.JSONDecodeError, IOError) as e:
                logger.error("Failed to load brain file: %s", e)
                # Try backup
                if os.path.exists(BRAIN_BACKUP):
                    try:
                        with open(BRAIN_BACKUP, "r", encoding="utf-8") as f:
                            self._brain_data = json.load(f)
                        logger.info("Loaded brain from backup.")
                    except Exception:
                        logger.error("Backup also failed. Using empty brain.")
        else:
            logger.info("No brain file found. Starting fresh.")

        self._rebuild_active_intents()

    def _rebuild_active_intents(self):
        """Merge Layer 0 (base) + Layer 1 (brain modifications) -> Layer 2 (active)."""
        merged = copy.deepcopy(self._base_intents)

        # Apply modifications to existing intents
        for intent_name, mods in self._brain_data.get("modifications", {}).items():
            if intent_name not in merged:
                continue

            if "add_keywords" in mods:
                existing = set(merged[intent_name].get("keywords", []))
                for kw in mods["add_keywords"]:
                    existing.add(kw)
                merged[intent_name]["keywords"] = list(existing)

            if "remove_keywords" in mods:
                existing = merged[intent_name].get("keywords", [])
                remove_set = set(mods["remove_keywords"])
                merged[intent_name]["keywords"] = [
                    k for k in existing if k not in remove_set
                ]

            if "add_patterns" in mods:
                existing = set(merged[intent_name].get("patterns", []))
                for p in mods["add_patterns"]:
                    existing.add(p)
                merged[intent_name]["patterns"] = list(existing)

            if "remove_patterns" in mods:
                existing = merged[intent_name].get("patterns", [])
                remove_set = set(mods["remove_patterns"])
                merged[intent_name]["patterns"] = [
                    p for p in existing if p not in remove_set
                ]

            if "weight_override" in mods:
                merged[intent_name]["weight"] = mods["weight_override"]

        # Add entirely new intents
        for intent_name, intent_def in self._brain_data.get("new_intents", {}).items():
            if intent_name not in merged:
                merged[intent_name] = {
                    "keywords": intent_def.get("keywords", []),
                    "patterns": intent_def.get("patterns", []),
                    "weight": intent_def.get("weight", 1.0),
                }

        self._active_intents = merged
        logger.info(
            "Active intents rebuilt: %d total (%d base + %d new)",
            len(merged),
            len(self._base_intents),
            len(self._brain_data.get("new_intents", {})),
        )

    def get_active_intents(self) -> Dict:
        """Returns the merged Layer 2 intent dict for the classifier."""
        return self._active_intents

    def get_response_template(self, intent_name: str) -> Optional[str]:
        """Get a custom response template for an intent, if one exists."""
        templates = self._brain_data.get("response_templates", {})
        return templates.get(intent_name)

    def get_personality_notes(self) -> str:
        """Get any personality modifications the brain has stored."""
        return self._brain_data.get("personality_notes", "")

    def get_custom_fallback_hints(self) -> List[str]:
        """Get custom hints the brain has learned for better fallbacks."""
        return self._brain_data.get("custom_fallback_hints", [])

    # ================================================================
    # Modification API (full freedom)
    # ================================================================

    def add_keyword(self, intent_name: str, keyword: str, reason: str = "") -> bool:
        """Add a keyword to an intent."""
        mods = self._brain_data.setdefault("modifications", {})
        intent_mods = mods.setdefault(intent_name, {})
        kw_list = intent_mods.setdefault("add_keywords", [])
        if keyword not in kw_list:
            kw_list.append(keyword)
        return self._commit_change(
            "add_keyword", intent_name, "keywords", "", keyword, reason
        )

    def remove_keyword(self, intent_name: str, keyword: str, reason: str = "") -> bool:
        """Remove a keyword from an intent."""
        mods = self._brain_data.setdefault("modifications", {})
        intent_mods = mods.setdefault(intent_name, {})
        rm_list = intent_mods.setdefault("remove_keywords", [])
        if keyword not in rm_list:
            rm_list.append(keyword)
        return self._commit_change(
            "remove_keyword", intent_name, "keywords", keyword, "", reason
        )

    def add_pattern(self, intent_name: str, pattern: str, reason: str = "") -> bool:
        """Add a regex pattern to an intent (validates compilation first)."""
        if not self._validate_regex(pattern):
            logger.warning("Invalid regex rejected: %s", pattern)
            self._audit(
                "add_pattern_rejected",
                intent_name,
                "patterns",
                "",
                pattern,
                f"Invalid regex: {reason}",
                success=False,
            )
            return False

        mods = self._brain_data.setdefault("modifications", {})
        intent_mods = mods.setdefault(intent_name, {})
        p_list = intent_mods.setdefault("add_patterns", [])
        if pattern not in p_list:
            p_list.append(pattern)
        return self._commit_change(
            "add_pattern", intent_name, "patterns", "", pattern, reason
        )

    def set_weight(self, intent_name: str, weight: float, reason: str = "") -> bool:
        """Override the weight for an intent.  No hard cap -- full freedom."""
        old_weight = self._active_intents.get(intent_name, {}).get("weight", 1.0)
        mods = self._brain_data.setdefault("modifications", {})
        intent_mods = mods.setdefault(intent_name, {})
        intent_mods["weight_override"] = weight
        return self._commit_change(
            "set_weight", intent_name, "weight", str(old_weight), str(weight), reason
        )

    def set_response_template(
        self, intent_name: str, template: str, reason: str = ""
    ) -> bool:
        """Set a custom response template for an intent."""
        templates = self._brain_data.setdefault("response_templates", {})
        old = templates.get(intent_name, "")
        templates[intent_name] = template
        return self._commit_change(
            "set_template",
            intent_name,
            "response_template",
            old[:100],
            template[:100],
            reason,
        )

    def add_intent(
        self,
        intent_name: str,
        keywords: List[str],
        patterns: List[str],
        weight: float = 1.0,
        response_template: str = "",
        reason: str = "",
    ) -> bool:
        """Create an entirely new intent category."""
        # Validate all patterns
        for p in patterns:
            if not self._validate_regex(p):
                logger.warning("New intent rejected -- bad regex: %s", p)
                self._audit(
                    "add_intent_rejected",
                    intent_name,
                    "patterns",
                    "",
                    p,
                    "Invalid regex",
                    success=False,
                )
                return False

        new_intents = self._brain_data.setdefault("new_intents", {})
        new_intents[intent_name] = {
            "keywords": keywords,
            "patterns": patterns,
            "weight": weight,
        }
        if response_template:
            self._brain_data.setdefault("response_templates", {})[intent_name] = (
                response_template
            )

        return self._commit_change(
            "add_intent",
            intent_name,
            "full_intent",
            "",
            json.dumps(keywords[:3]),
            reason,
        )

    def update_personality(self, notes: str, reason: str = "") -> bool:
        """Update personality notes."""
        old = self._brain_data.get("personality_notes", "")
        self._brain_data["personality_notes"] = notes
        return self._commit_change(
            "update_personality", "", "personality", old[:100], notes[:100], reason
        )

    def add_fallback_hint(self, hint: str, reason: str = "") -> bool:
        """Add a custom hint for smarter fallback responses."""
        hints = self._brain_data.setdefault("custom_fallback_hints", [])
        if hint not in hints:
            hints.append(hint)
        return self._commit_change(
            "add_fallback_hint", "", "fallback_hints", "", hint[:100], reason
        )

    # ================================================================
    # Self-Reflection (the copilot analyzes its own performance)
    # ================================================================

    def self_reflect(self, memory) -> List[str]:
        """
        Analyze recent corrections and negative feedback, then propose
        and apply improvements.  Called periodically (e.g. every 50
        interactions).

        Returns a list of human-readable descriptions of changes made.
        """
        changes_made = []

        try:
            # 1. Learn from corrections
            corrections = memory.get_recent_corrections(50)
            correction_clusters = defaultdict(list)
            for c in corrections:
                key = (c["detected_intent"], c["corrected_intent"])
                correction_clusters[key].append(c["query"])

            for (wrong, right), queries in correction_clusters.items():
                if len(queries) >= 2:
                    # Multiple corrections from wrong -> right
                    # Extract common words from the queries
                    all_words = defaultdict(int)
                    for q in queries:
                        for word in re.findall(r"[a-z]+", q.lower()):
                            if len(word) > 2:
                                all_words[word] += 1
                    # Words appearing in most corrections become new keywords
                    threshold = max(2, len(queries) // 2)
                    new_keywords = [
                        w
                        for w, count in all_words.items()
                        if count >= threshold and w not in self._get_all_keywords(right)
                    ]
                    for kw in new_keywords[:3]:
                        if self.add_keyword(
                            right,
                            kw,
                            f"Self-reflect: {len(queries)} corrections "
                            f"from '{wrong}' to '{right}'",
                        ):
                            changes_made.append(
                                f"Added keyword '{kw}' to intent '{right}' "
                                f"(learned from {len(queries)} corrections)"
                            )

            # 2. Study negative feedback
            neg_intents = memory.get_negative_feedback_intents(min_count=3)
            for intent, neg_count in neg_intents:
                stats = memory.get_usage_stats().get(intent, {})
                total = stats.get("total_count", 1)
                neg_ratio = neg_count / max(total, 1)

                if neg_ratio > 0.3:
                    # More than 30% negative -- reduce weight
                    current_weight = self._active_intents.get(intent, {}).get(
                        "weight", 1.0
                    )
                    new_weight = max(0.1, current_weight * 0.85)
                    if self.set_weight(
                        intent,
                        new_weight,
                        f"Self-reflect: {neg_ratio:.0%} negative feedback",
                    ):
                        changes_made.append(
                            f"Reduced weight for '{intent}' from "
                            f"{current_weight:.2f} to {new_weight:.2f} "
                            f"({neg_ratio:.0%} negative)"
                        )

            # 3. Boost well-liked intents
            usage_stats = memory.get_usage_stats()
            for intent, stats in usage_stats.items():
                pos = stats.get("positive_count", 0)
                total = stats.get("total_count", 1)
                if pos >= 5 and pos / total > 0.7:
                    current_weight = self._active_intents.get(intent, {}).get(
                        "weight", 1.0
                    )
                    if current_weight < 2.0:
                        new_weight = min(2.5, current_weight * 1.1)
                        if self.set_weight(
                            intent, new_weight, f"Self-reflect: {pos}/{total} positive"
                        ):
                            changes_made.append(
                                f"Boosted weight for '{intent}' to "
                                f"{new_weight:.2f} ({pos}/{total} positive)"
                            )

            # 4. Learn from frequently-used learned patterns
            patterns = memory.get_learned_patterns()
            for p in patterns:
                if p["use_count"] >= 3:
                    intent = p["correct_intent"]
                    # Try to extract a regex from the pattern
                    words = p["query_pattern"].split()
                    if len(words) >= 2:
                        bigram = (
                            r"\b" + r"\s+".join(re.escape(w) for w in words[:3]) + r"\b"
                        )
                        if self._validate_regex(bigram):
                            existing_patterns = self._active_intents.get(
                                intent, {}
                            ).get("patterns", [])
                            if bigram not in existing_patterns:
                                if self.add_pattern(
                                    intent,
                                    bigram,
                                    f"Self-reflect: learned pattern "
                                    f"used {p['use_count']}x",
                                ):
                                    changes_made.append(
                                        f"Added pattern '{bigram}' to '{intent}' "
                                        f"(used {p['use_count']}x)"
                                    )

            # Update last-reflect counter
            self._brain_data["interaction_count_at_last_reflect"] = (
                memory.get_interaction_count_total()
            )

            if changes_made:
                logger.info(
                    "Self-reflection made %d changes: %s",
                    len(changes_made),
                    "; ".join(changes_made),
                )
            else:
                logger.info("Self-reflection: no changes needed.")

        except Exception as e:
            logger.error("Self-reflection error: %s", e)
            changes_made.append(f"Self-reflection encountered an error: {e}")

        return changes_made

    def should_reflect(self, memory) -> bool:
        """Check if it's time for a self-reflection pass (every 50 interactions)."""
        current = memory.get_interaction_count_total()
        last = self._brain_data.get("interaction_count_at_last_reflect", 0)
        return (current - last) >= 50

    # ================================================================
    # Internet Access
    # ================================================================

    def web_search(self, query: str, memory=None) -> Optional[Dict]:
        """
        Search the web using DuckDuckGo Instant Answers API.
        Free, no API key, no signup.  Results are cached.

        Returns dict with keys: abstract, answer, source, url
        or None if offline / no results.
        """
        # Check cache first
        if memory:
            cached = memory.get_cached_web_result(query)
            if cached:
                logger.info("Web cache hit for: %s", query[:50])
                return cached

        try:
            import urllib.request
            import urllib.parse

            encoded = urllib.parse.quote_plus(query)
            url = f"https://api.duckduckgo.com/?q={encoded}&format=json&no_html=1&skip_disambig=1"

            req = urllib.request.Request(
                url, headers={"User-Agent": "StorageOptimizer-CoPilot/1.0"}
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))

            result = {
                "abstract": data.get("AbstractText", ""),
                "answer": data.get("Answer", ""),
                "heading": data.get("Heading", ""),
                "source": data.get("AbstractSource", ""),
                "url": data.get("AbstractURL", ""),
                "related": [],
            }

            # Collect related topics
            for topic in data.get("RelatedTopics", [])[:5]:
                if isinstance(topic, dict) and "Text" in topic:
                    result["related"].append(
                        {
                            "text": topic["Text"][:200],
                            "url": topic.get("FirstURL", ""),
                        }
                    )

            # Cache the result
            if memory and (result["abstract"] or result["answer"] or result["related"]):
                memory.cache_web_result(query, result, ttl=3600)

            logger.info("Web search completed for: %s", query[:50])
            return result

        except Exception as e:
            logger.warning("Web search failed (probably offline): %s", e)
            return None

    # ================================================================
    # Validation & Safety
    # ================================================================

    def _validate_regex(self, pattern: str) -> bool:
        """Test-compile a regex.  Also basic ReDoS check."""
        try:
            compiled = re.compile(pattern)
            # Basic ReDoS heuristic: reject nested quantifiers
            if re.search(r"\(.+\+\).+\+|\(.+\*\).+\*", pattern):
                logger.warning("Potential ReDoS pattern rejected: %s", pattern)
                return False
            # Quick runtime test
            compiled.search("test string for validation purposes only")
            return True
        except re.error:
            return False

    def _smoke_test(self) -> bool:
        """
        Run canonical queries against the active intents to make sure
        the brain hasn't broken basic classification.
        """
        from core.copilot import classify_intent as _base_classify

        # Build a temporary classifier using active intents
        for query, expected_intent in SMOKE_TESTS:
            try:
                scores = self._classify_with_intents(query, self._active_intents)
                if not scores or scores[0][0] != expected_intent:
                    actual = scores[0][0] if scores else "none"
                    logger.error(
                        "Smoke test FAILED: '%s' expected '%s' got '%s'",
                        query,
                        expected_intent,
                        actual,
                    )
                    return False
            except Exception as e:
                logger.error("Smoke test exception: %s", e)
                return False

        logger.info("All %d smoke tests passed.", len(SMOKE_TESTS))
        return True

    def _classify_with_intents(
        self, text: str, intents: Dict
    ) -> List[Tuple[str, float]]:
        """Minimal classifier for smoke testing.  Mirrors copilot.classify_intent."""
        tokens = re.findall(r"[a-zA-Z0-9_\.\:\\\-\/%]+", text.lower())
        text_lower = text.lower().strip()
        scores: Dict[str, float] = defaultdict(float)

        for intent_name, intent_def in intents.items():
            weight = intent_def.get("weight", 1.0)
            for kw in intent_def.get("keywords", []):
                kw_tokens = re.findall(r"[a-zA-Z0-9_\.\:\\\-\/%]+", kw.lower())
                if all(kt in tokens for kt in kw_tokens):
                    scores[intent_name] += 2.0 * weight
                elif any(kt in tokens for kt in kw_tokens):
                    scores[intent_name] += 0.5 * weight
            for pattern in intent_def.get("patterns", []):
                try:
                    if re.search(pattern, text_lower):
                        scores[intent_name] += 3.0 * weight
                except re.error:
                    pass

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return [(name, score) for name, score in ranked if score > 0]

    # ================================================================
    # Commit Pipeline:  validate -> save -> smoke test -> rollback if bad
    # ================================================================

    def _commit_change(
        self,
        action: str,
        intent_name: str,
        field: str,
        old_val: str,
        new_val: str,
        reason: str,
    ) -> bool:
        """
        Full commit pipeline for any brain modification:
        1. Rebuild active intents with the change
        2. Validate all regex patterns
        3. Atomic save to disk
        4. Run smoke tests
        5. If smoke fails, auto-rollback from backup
        6. Audit-log the result
        """
        # Rebuild with the change
        self._rebuild_active_intents()

        # Validate all patterns in active intents
        for iname, idef in self._active_intents.items():
            for p in idef.get("patterns", []):
                if not self._validate_regex(p):
                    logger.error("Validation failed for pattern '%s' in '%s'", p, iname)
                    self._rollback()
                    self._audit(
                        action,
                        intent_name,
                        field,
                        old_val,
                        new_val,
                        f"REJECTED (bad regex): {reason}",
                        success=False,
                    )
                    return False

        # Atomic save
        if not self._atomic_save():
            self._audit(
                action,
                intent_name,
                field,
                old_val,
                new_val,
                f"REJECTED (save failed): {reason}",
                success=False,
            )
            return False

        # Smoke test
        if not self._smoke_test():
            logger.error("Smoke test failed after change. Auto-rolling back.")
            self._rollback()
            self._audit(
                action,
                intent_name,
                field,
                old_val,
                new_val,
                f"ROLLED BACK (smoke test failed): {reason}",
                success=False,
            )
            return False

        # Success
        self._audit(action, intent_name, field, old_val, new_val, reason, success=True)
        return True

    def _atomic_save(self) -> bool:
        """Write brain to disk atomically: tmp -> backup -> replace."""
        try:
            self._brain_data["last_modified"] = time.time()
            tmp_path = BRAIN_FILE + ".tmp"
            content = json.dumps(self._brain_data, indent=2, ensure_ascii=False)

            # Write to tmp
            with open(tmp_path, "w", encoding="utf-8") as f:
                f.write(content)

            # Rotate backup
            if os.path.exists(BRAIN_FILE):
                shutil.copy2(BRAIN_FILE, BRAIN_BACKUP)

            # Atomic replace
            os.replace(tmp_path, BRAIN_FILE)
            logger.info("Brain saved atomically to %s", BRAIN_FILE)
            return True

        except Exception as e:
            logger.error("Atomic save failed: %s", e)
            # Clean up tmp
            tmp_path = BRAIN_FILE + ".tmp"
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
            return False

    def _rollback(self):
        """Restore brain from backup."""
        if os.path.exists(BRAIN_BACKUP):
            try:
                shutil.copy2(BRAIN_BACKUP, BRAIN_FILE)
                self.load()
                logger.info("Brain rolled back from backup.")
            except Exception as e:
                logger.error("Rollback failed: %s", e)
        else:
            # No backup -- reset to empty
            self._brain_data = copy.deepcopy(_EMPTY_BRAIN)
            self._rebuild_active_intents()
            logger.warning("No backup available. Brain reset to empty.")

    def _audit(
        self,
        action: str,
        intent_name: str,
        field: str,
        old_val: str,
        new_val: str,
        reason: str,
        success: bool = True,
    ):
        """Write to the audit trail in copilot_memory.db."""
        if self._memory:
            self._memory.log_brain_change(
                action=action,
                intent_name=intent_name,
                field_changed=field,
                old_value=old_val,
                new_value=new_val,
                reason=reason,
                success=success,
            )

    # ================================================================
    # Helpers
    # ================================================================

    def _get_all_keywords(self, intent_name: str) -> set:
        """Get all current keywords for an intent (base + modifications)."""
        keywords = set()
        base = self._base_intents.get(intent_name, {}).get("keywords", [])
        keywords.update(base)
        mods = self._brain_data.get("modifications", {}).get(intent_name, {})
        keywords.update(mods.get("add_keywords", []))
        keywords -= set(mods.get("remove_keywords", []))
        return keywords

    def get_brain_summary(self) -> Dict:
        """Human-readable summary of brain state for the copilot to report."""
        return {
            "total_modifications": sum(
                len(m) for m in self._brain_data.get("modifications", {}).values()
            ),
            "new_intents": list(self._brain_data.get("new_intents", {}).keys()),
            "response_templates": len(self._brain_data.get("response_templates", {})),
            "last_modified": self._brain_data.get("last_modified", 0),
            "active_intent_count": len(self._active_intents),
            "base_intent_count": len(self._base_intents),
            "has_personality_notes": bool(self._brain_data.get("personality_notes")),
            "fallback_hints": len(self._brain_data.get("custom_fallback_hints", [])),
        }

    def get_modification_details(self) -> Dict:
        """Full details of all brain modifications."""
        return {
            "modifications": self._brain_data.get("modifications", {}),
            "new_intents": self._brain_data.get("new_intents", {}),
            "response_templates": self._brain_data.get("response_templates", {}),
            "personality_notes": self._brain_data.get("personality_notes", ""),
            "custom_fallback_hints": self._brain_data.get("custom_fallback_hints", []),
        }
