"""
AI System Co-Pilot v3 — Self-Improving Intelligent Reasoning Engine
====================================================================
A conversational AI that deeply understands the Storage Optimizer
application and *learns from every interaction*.  It uses:

  1. Intent Classification  — regex + keyword scoring to understand WHAT the
     user wants (scan, clean, explain, navigate, diagnose, predict, …)
  2. Entity Extraction      — pulls drives, paths, sizes, app names, time
     ranges out of natural language
  3. Live System Telemetry  — gathers real-time CPU/RAM/Disk/process data
     to answer questions truthfully
  4. Application State Bus  — reads scan results, advisor recommendations,
     planner output, settings, and telemetry history so answers are always
     grounded in actual data
  5. Conversation Memory    — remembers the full session so follow-up
     questions ("what about D:?") work naturally
  6. Action Dispatch        — can *execute* application features on behalf
     of the user (trigger scan, run cleanup, switch theme, open tabs, …)
  7. Personality Layer      — polite, concise, technically precise
  8. Self-Improvement       — learns from feedback, corrections, and usage
     patterns.  Can rewrite its own intent definitions, keywords, weights,
     patterns, and response templates via the CopilotBrain.
  9. Internet Access        — can search the web via DuckDuckGo for answers
     to questions it can't handle locally.

Runs primarily locally.  Internet used only when the user asks something
the copilot can't answer from its own knowledge + system telemetry.
"""

import os
import re
import time
import shutil
import platform
import datetime
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from collections import defaultdict

from utils.logger import get_logger

logger = get_logger("AICopilot")


# ═══════════════════════════════════════════════════════════════════════
# Data Structures
# ═══════════════════════════════════════════════════════════════════════


@dataclass
class ConversationTurn:
    role: str  # "user" or "assistant"
    text: str
    timestamp: float = field(default_factory=time.time)
    metadata: Dict = field(default_factory=dict)


@dataclass
class CopilotAction:
    """Represents a command the copilot wants the main window to execute."""

    action: str  # e.g. "scan", "clean", "navigate", "health_check", …
    params: Dict = field(default_factory=dict)
    confirmation: str = ""  # human-readable description shown before execution


@dataclass
class CopilotResponse:
    """Returned to the UI layer — contains text + optional executable action."""

    text: str
    action: Optional[CopilotAction] = None
    suggestions: List[str] = field(default_factory=list)
    interaction_id: Optional[str] = None  # for feedback attachment


# ═══════════════════════════════════════════════════════════════════════
# Intent Definitions
# ═══════════════════════════════════════════════════════════════════════

INTENTS = {
    # ── Storage & Scanning ────────────────────────────────────────────
    "scan_storage": {
        "keywords": [
            "scan",
            "analyze",
            "check storage",
            "check disk",
            "examine",
            "inspect",
            "look at my",
            "find junk",
            "find trash",
            "search files",
        ],
        "patterns": [
            r"scan\s+(my\s+)?storage",
            r"run\s+a?\s*scan",
            r"start\s+scan",
            r"check\s+(my\s+)?disk",
            r"analyze\s+(my\s+)?drive",
        ],
        "weight": 1.0,
    },
    "clean_storage": {
        "keywords": [
            "clean",
            "cleanup",
            "delete",
            "remove",
            "free up",
            "reclaim",
            "clear",
            "purge",
            "wipe",
            "empty",
        ],
        "patterns": [
            r"clean\s*(up)?",
            r"free\s+up\s+space",
            r"delete\s+(temp|cache|junk)",
            r"run\s+cleanup",
            r"start\s+clean",
        ],
        "weight": 1.0,
    },
    "why_full": {
        "keywords": [
            "why",
            "full",
            "filling",
            "running out",
            "no space",
            "out of space",
            "low space",
            "disk full",
        ],
        "patterns": [
            r"why\s+(is|are)\s+(my\s+)?(disk|drive|c:?|storage)\s+(full|filling)",
            r"running\s+out\s+of\s+space",
            r"no\s+space\s+left",
            r"low\s+(on\s+)?disk",
        ],
        "weight": 1.2,
    },
    "disk_usage": {
        "keywords": [
            "disk usage",
            "how much space",
            "free space",
            "used space",
            "storage left",
            "drive space",
            "disk space",
            "capacity",
        ],
        "patterns": [
            r"how\s+much\s+(free\s+)?space",
            r"disk\s+usage",
            r"storage\s+(usage|left|remaining)",
            r"what('?s)?\s+(the\s+)?capacity",
        ],
        "weight": 1.0,
    },
    # ── System Health & Diagnostics ───────────────────────────────────
    "health_check": {
        "keywords": [
            "health",
            "sfc",
            "dism",
            "system check",
            "repair",
            "integrity",
            "corrupted",
            "broken files",
        ],
        "patterns": [
            r"run\s+health\s+check",
            r"system\s+(health|integrity)",
            r"run\s+sfc",
            r"run\s+dism",
            r"check\s+system\s+files",
        ],
        "weight": 1.0,
    },
    "system_info": {
        "keywords": [
            "system info",
            "cpu",
            "ram",
            "memory",
            "processor",
            "specs",
            "hardware",
            "os version",
            "windows version",
            "computer info",
        ],
        "patterns": [
            r"(system|computer|pc|my)\s+(info|specs|details|hardware)",
            r"(cpu|ram|memory)\s+(usage|info|details)",
            r"what('?s)?\s+my\s+(cpu|ram|os)",
        ],
        "weight": 1.0,
    },
    "process_info": {
        "keywords": [
            "process",
            "running",
            "task manager",
            "what's using",
            "which app",
            "top process",
            "resource hog",
        ],
        "patterns": [
            r"what('?s)?\s+(running|using)\s+(my\s+)?(cpu|ram|disk|memory)",
            r"top\s+process",
            r"resource\s+hog",
            r"which\s+app",
        ],
        "weight": 1.0,
    },
    # ── AI & Advisor ──────────────────────────────────────────────────
    "get_advice": {
        "keywords": [
            "advice",
            "recommend",
            "suggestion",
            "what should",
            "optimize",
            "best action",
            "tips",
            "help me",
        ],
        "patterns": [
            r"(give|show)\s+(me\s+)?advice",
            r"what\s+should\s+i\s+do",
            r"recommend",
            r"optimize\s+my",
            r"(best|top)\s+(action|tip|suggestion)",
        ],
        "weight": 1.0,
    },
    "explain_recommendation": {
        "keywords": [
            "explain",
            "why recommend",
            "tell me more",
            "what does that mean",
            "elaborate",
            "details about",
        ],
        "patterns": [
            r"explain\s+(that|this|the)",
            r"tell\s+me\s+more",
            r"what\s+does\s+(that|this)\s+mean",
            r"why\s+(do\s+you\s+)?recommend",
        ],
        "weight": 0.9,
    },
    # ── Prediction & Time Machine ─────────────────────────────────────
    "predict_growth": {
        "keywords": [
            "predict",
            "forecast",
            "future",
            "growth",
            "trend",
            "projection",
            "next week",
            "next month",
            "timeline",
        ],
        "patterns": [
            r"predict\s+(my\s+)?(storage|disk|growth)",
            r"(future|forecast|projection)",
            r"how\s+will\s+(my\s+)?storage\s+grow",
        ],
        "weight": 1.0,
    },
    "history": {
        "keywords": [
            "history",
            "past",
            "timeline",
            "over time",
            "last week",
            "trend",
            "time machine",
            "historical",
        ],
        "patterns": [
            r"storage\s+history",
            r"(show|display)\s+timeline",
            r"time\s+machine",
            r"over\s+(the\s+)?(last|past)",
        ],
        "weight": 1.0,
    },
    # ── Navigation ────────────────────────────────────────────────────
    "navigate": {
        "keywords": [
            "go to",
            "open",
            "show me",
            "switch to",
            "take me",
            "navigate",
            "tab",
        ],
        "patterns": [
            r"(go|switch|navigate)\s+to\s+(\w+)",
            r"open\s+(the\s+)?(\w+)\s*(tab|page|view)?",
            r"show\s+(me\s+)?(the\s+)?(\w+)\s*(tab|page|view)?",
            r"take\s+me\s+to",
        ],
        "weight": 0.8,
    },
    # ── Settings ──────────────────────────────────────────────────────
    "change_theme": {
        "keywords": [
            "theme",
            "dark mode",
            "light mode",
            "dark theme",
            "light theme",
            "switch theme",
            "appearance",
        ],
        "patterns": [
            r"(change|switch|set)\s+(to\s+)?(dark|light|auto)\s*(mode|theme)?",
            r"(dark|light|auto)\s*(mode|theme)",
        ],
        "weight": 1.1,
    },
    "change_settings": {
        "keywords": [
            "settings",
            "configure",
            "preference",
            "turn on",
            "turn off",
            "enable",
            "disable",
            "toggle",
        ],
        "patterns": [
            r"(change|update|modify)\s+settings",
            r"(enable|disable|turn\s+(on|off))\s+(.+)",
            r"(gpu|acrylic|quarantine|restore\s+point)",
        ],
        "weight": 0.9,
    },
    # ── Safety & Security ─────────────────────────────────────────────
    "safety_check": {
        "keywords": [
            "safe",
            "safety",
            "is it safe",
            "dangerous",
            "risk",
            "secure",
            "malware",
            "virus",
        ],
        "patterns": [
            r"is\s+(it|this|that)\s+safe",
            r"(safe|dangerous)\s+to\s+delete",
            r"security\s+(scan|check)",
            r"(malware|virus)\s+(scan|check)",
        ],
        "weight": 1.0,
    },
    # ── Relocation ────────────────────────────────────────────────────
    "relocate": {
        "keywords": [
            "relocate",
            "move",
            "junction",
            "symlink",
            "migrate",
            "transfer",
            "shift to",
        ],
        "patterns": [
            r"(relocate|move|migrate)\s+(.+)\s+to\s+(.+)",
            r"create\s+junction",
            r"move\s+(cache|npm|pip|hugging)",
        ],
        "weight": 1.0,
    },
    # ── File / Folder queries ─────────────────────────────────────────
    "largest_files": {
        "keywords": [
            "largest",
            "biggest",
            "heaviest",
            "top files",
            "space hog",
            "what's taking",
        ],
        "patterns": [
            r"(largest|biggest|heaviest)\s+(file|folder|director)",
            r"what('?s)?\s+(taking|using)\s+(the\s+)?most\s+space",
            r"(top|big)\s+files",
        ],
        "weight": 1.0,
    },
    "specific_path": {
        "keywords": ["about", "check", "look at"],
        "patterns": [r"[A-Z]:\\[\w\\]+", r"(check|look\s+at|scan)\s+[A-Z]:\\"],
        "weight": 0.7,
    },
    # ── Conversational / Meta ─────────────────────────────────────────
    "greeting": {
        "keywords": [
            "hello",
            "hi",
            "hey",
            "good morning",
            "good evening",
            "good afternoon",
            "howdy",
            "greetings",
            "what's up",
            "sup",
        ],
        "patterns": [r"^(hi|hey|hello|howdy|greetings|yo)\b"],
        "weight": 0.5,
    },
    "thanks": {
        "keywords": [
            "thanks",
            "thank you",
            "thx",
            "appreciate",
            "great job",
            "good job",
            "awesome",
            "nice",
        ],
        "patterns": [r"(thanks|thank\s+you|thx|appreciate|good\s+job)"],
        "weight": 0.5,
    },
    "help": {
        "keywords": [
            "help",
            "what can you do",
            "capabilities",
            "commands",
            "features",
            "menu",
        ],
        "patterns": [
            r"what\s+can\s+you\s+do",
            r"(show|list)\s+(your\s+)?(commands|capabilities|features)",
            r"help\s*$",
        ],
        "weight": 0.8,
    },
    "who_are_you": {
        "keywords": [
            "who are you",
            "what are you",
            "your name",
            "introduce",
            "about you",
        ],
        "patterns": [
            r"who\s+are\s+you",
            r"what\s+are\s+you",
            r"your\s+name",
            r"introduce\s+yourself",
        ],
        "weight": 0.6,
    },
    "joke": {
        "keywords": ["joke", "funny", "laugh", "humor", "entertain"],
        "patterns": [r"tell\s+(me\s+)?a\s+joke", r"(something\s+)?funny"],
        "weight": 0.4,
    },
    "web_search": {
        "keywords": [
            "search",
            "google",
            "look up",
            "internet",
            "web",
            "find online",
            "what is",
            "who is",
            "define",
            "meaning of",
        ],
        "patterns": [
            r"search\s+(the\s+)?(web|internet|online)\s+for",
            r"(google|look\s+up|search\s+for)\s+(.+)",
            r"what\s+is\s+(?!my\s|the\s+(capacity|storage|disk|cpu|ram))",
            r"who\s+is\s+(?!using)",
            r"define\s+\w+",
        ],
        "weight": 0.3,
    },
    "brain_status": {
        "keywords": [
            "brain",
            "learning",
            "self improve",
            "what have you learned",
            "modifications",
            "brain status",
        ],
        "patterns": [
            r"(brain|learning)\s+(status|state|info)",
            r"what\s+have\s+you\s+learned",
            r"how\s+have\s+you\s+(improved|changed|evolved)",
            r"show\s+(me\s+)?(your\s+)?(brain|learning|modifications)",
        ],
        "weight": 0.6,
    },
}

# Tab / page name mapping for navigation
TAB_ALIASES = {
    "dashboard": ["dashboard", "home", "overview", "main"],
    "cleanup": ["cleanup", "clean", "auto cleanup", "cleaner", "delete"],
    "relocation": ["relocation", "relocate", "move", "junction", "migrate"],
    "health": ["health", "system health", "sfc", "dism", "integrity", "repair"],
    "advisor": ["advisor", "ai advisor", "advice", "recommendations", "ai"],
    "planner": ["planner", "plan", "optimization plan", "strategy"],
    "copilot": ["copilot", "co-pilot", "chat", "assistant", "ai chat"],
    "timeline": ["timeline", "time machine", "history", "growth", "chart"],
    "settings": ["settings", "config", "preferences", "configuration", "options"],
}


# ═══════════════════════════════════════════════════════════════════════
# NLP Utilities (all local, zero API)
# ═══════════════════════════════════════════════════════════════════════


def _tokenize(text: str) -> List[str]:
    """Simple whitespace + punctuation tokenizer."""
    return re.findall(r"[a-zA-Z0-9_\.\:\\\-\/%]+", text.lower())


def _extract_drive_letter(text: str) -> Optional[str]:
    """Extract drive letters like C:, D:, E: from text."""
    match = re.search(r"\b([A-Za-z]):\s*(?:drive|\\)?", text)
    if match:
        return match.group(1).upper() + ":"
    return None


def _extract_path(text: str) -> Optional[str]:
    """Extract Windows file paths from text."""
    match = re.search(r"[A-Za-z]:\\[\w\.\-\\]+", text)
    if match:
        return match.group(0)
    return None


def _extract_size_mention(text: str) -> Optional[float]:
    """Extract sizes like '5 GB', '500 MB' from text."""
    match = re.search(r"(\d+(?:\.\d+)?)\s*(gb|mb|tb|kb)", text.lower())
    if match:
        val = float(match.group(1))
        unit = match.group(2)
        if unit == "tb":
            return val * 1024
        if unit == "gb":
            return val
        if unit == "mb":
            return val / 1024
        if unit == "kb":
            return val / (1024 * 1024)
    return None


def _extract_time_range(text: str) -> Optional[int]:
    """Extract time ranges like 'last 7 days', 'past week', 'this month'."""
    t = text.lower()
    if "week" in t:
        return 7
    if "month" in t:
        return 30
    if "year" in t:
        return 365
    match = re.search(r"(last|past)\s+(\d+)\s*day", t)
    if match:
        return int(match.group(2))
    return None


def _resolve_tab(text: str) -> Optional[str]:
    """Try to match user text to a known tab/page name."""
    t = text.lower()
    for tab_key, aliases in TAB_ALIASES.items():
        for alias in aliases:
            if alias in t:
                return tab_key
    return None


# ═══════════════════════════════════════════════════════════════════════
# Intent Classifier
# ═══════════════════════════════════════════════════════════════════════


def classify_intent(text: str, intents_dict: Dict = None) -> List[Tuple[str, float]]:
    """
    Score every intent against the input text.
    Returns a sorted list of (intent_name, score) with highest first.

    If intents_dict is provided, uses that instead of the hardcoded INTENTS
    (this is how the brain overlay injects learned knowledge).
    """
    source = intents_dict or INTENTS
    tokens = _tokenize(text)
    text_lower = text.lower().strip()
    scores: Dict[str, float] = defaultdict(float)

    for intent_name, intent_def in source.items():
        weight = intent_def.get("weight", 1.0)

        # Keyword matching (partial token overlap)
        for kw in intent_def.get("keywords", []):
            kw_tokens = _tokenize(kw)
            if all(kt in tokens for kt in kw_tokens):
                scores[intent_name] += 2.0 * weight
            elif any(kt in tokens for kt in kw_tokens):
                scores[intent_name] += 0.5 * weight

        # Regex pattern matching
        for pattern in intent_def.get("patterns", []):
            try:
                if re.search(pattern, text_lower):
                    scores[intent_name] += 3.0 * weight
            except re.error:
                pass  # skip broken patterns gracefully

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return [(name, score) for name, score in ranked if score > 0]


# ═══════════════════════════════════════════════════════════════════════
# System Telemetry Gatherer (live data, no API)
# ═══════════════════════════════════════════════════════════════════════


class SystemTelemetry:
    """Gathers real-time system information using only stdlib + psutil."""

    @staticmethod
    def get_disk_usage(drive: str = "C:\\") -> Dict:
        try:
            usage = shutil.disk_usage(drive)
            return {
                "drive": drive,
                "total_gb": round(usage.total / (1024**3), 2),
                "used_gb": round(usage.used / (1024**3), 2),
                "free_gb": round(usage.free / (1024**3), 2),
                "percent": round((usage.used / usage.total) * 100, 1),
            }
        except Exception:
            return {"drive": drive, "error": "Drive not accessible"}

    @staticmethod
    def get_all_drives() -> List[Dict]:
        drives = []
        try:
            import psutil

            for part in psutil.disk_partitions(all=False):
                if (
                    "fixed" in part.opts.lower()
                    or "rw" in part.opts.lower()
                    or os.name == "nt"
                ):
                    info = SystemTelemetry.get_disk_usage(part.mountpoint)
                    if "error" not in info:
                        info["filesystem"] = part.fstype
                        drives.append(info)
        except ImportError:
            # Fallback: just check common drive letters
            for letter in "CDEFGH":
                drive = f"{letter}:\\"
                if os.path.exists(drive):
                    drives.append(SystemTelemetry.get_disk_usage(drive))
        return drives

    @staticmethod
    def get_system_info() -> Dict:
        info = {
            "os": platform.system(),
            "os_version": platform.version(),
            "os_release": platform.release(),
            "architecture": platform.architecture()[0],
            "machine": platform.machine(),
            "processor": platform.processor(),
            "hostname": platform.node(),
        }
        try:
            import psutil

            mem = psutil.virtual_memory()
            info["ram_total_gb"] = round(mem.total / (1024**3), 2)
            info["ram_used_gb"] = round(mem.used / (1024**3), 2)
            info["ram_percent"] = mem.percent
            info["cpu_count"] = psutil.cpu_count()
            info["cpu_percent"] = psutil.cpu_percent(interval=0.3)
        except ImportError:
            pass
        return info

    @staticmethod
    def get_top_processes(n: int = 5) -> List[Dict]:
        procs = []
        try:
            import psutil

            for proc in psutil.process_iter(
                ["pid", "name", "memory_info", "cpu_percent"]
            ):
                try:
                    mem_mb = (
                        proc.info["memory_info"].rss / (1024**2)
                        if proc.info["memory_info"]
                        else 0
                    )
                    procs.append(
                        {
                            "name": proc.info["name"],
                            "pid": proc.info["pid"],
                            "memory_mb": round(mem_mb, 1),
                            "cpu": proc.info["cpu_percent"] or 0,
                        }
                    )
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            procs.sort(key=lambda x: x["memory_mb"], reverse=True)
        except ImportError:
            pass
        return procs[:n]

    @staticmethod
    def get_folder_size(path: str) -> Optional[float]:
        """Returns size in GB, or None if inaccessible."""
        if not os.path.exists(path):
            return None
        total = 0
        try:
            for dirpath, _, filenames in os.walk(path):
                for f in filenames:
                    fp = os.path.join(dirpath, f)
                    if not os.path.islink(fp):
                        try:
                            total += os.path.getsize(fp)
                        except Exception:
                            pass
        except Exception:
            return None
        return round(total / (1024**3), 3)


# ═══════════════════════════════════════════════════════════════════════
# Application State Bus
# ═══════════════════════════════════════════════════════════════════════


class AppStateBus:
    """
    A shared state container that the MainWindow populates after every
    scan / advisor run / plan generation.  The copilot reads from it to
    ground answers in real data.
    """

    def __init__(self):
        self.scan_results: Dict = {}
        self.adv_results: Dict = {}
        self.advisor_recommendations: List[Dict] = []
        self.optimization_plans: List = []
        self.large_orphans: List[Dict] = []
        self.startup_anomalies: List[Dict] = []
        self.dev_envs: List[Dict] = []
        self.total_freeable_bytes: float = 0
        self.calmness_score: float = 1.0
        self.last_scan_time: Optional[float] = None
        self.last_clean_result: Optional[Dict] = None
        self.settings: Dict = {}

    def has_scan_data(self) -> bool:
        return bool(self.scan_results) and self.last_scan_time is not None

    def freeable_gb(self) -> float:
        return self.total_freeable_bytes / (1024**3)

    def summary(self) -> str:
        """Quick one-liner about current state for context injection."""
        if not self.has_scan_data():
            return "No scan has been performed yet."
        age = ""
        if self.last_scan_time:
            mins = int((time.time() - self.last_scan_time) / 60)
            age = f" ({mins} min ago)" if mins < 120 else f" ({mins // 60}h ago)"
        return f"Last scan{age}: {self.freeable_gb():.2f} GB reclaimable across {len(self.scan_results)} targets."


# ═══════════════════════════════════════════════════════════════════════
# The Co-Pilot Brain
# ═══════════════════════════════════════════════════════════════════════


class AICopilot:
    """
    Conversational AI engine for the Storage Optimizer application.
    Self-improving: learns from feedback, corrections, and usage patterns.
    Has internet access for questions it can't answer locally.
    """

    def __init__(self, memory=None, brain=None):
        """
        Args:
            memory: Optional CopilotMemory for interaction logging & learning.
            brain:  Optional CopilotBrain for self-improvement overlay.
        """
        self.state = AppStateBus()
        self.history: List[ConversationTurn] = []
        self.telemetry = SystemTelemetry()
        self.memory = memory  # CopilotMemory instance (or None)
        self.brain = brain  # CopilotBrain instance (or None)
        self._personality = (
            "I'm your AI System Co-Pilot. I help you understand your "
            "storage, diagnose problems, and execute optimizations. "
            "I can scan your drives, clean junk, check system health, "
            "explain AI recommendations, predict growth trends, "
            "search the web, and I learn from every interaction."
        )
        # Track context for follow-ups
        self._last_intent: Optional[str] = None
        self._last_entities: Dict = {}
        self._last_interaction_id: Optional[str] = None
        logger.info("AI Copilot v3 initialized (self-improving reasoning engine)")


    def _init_llm(self):
        self.llm_available = False
        try:
            import torch
            from transformers import AutoTokenizer, AutoModelForCausalLM, AutoModelForSeq2SeqLM
            from core.gpu_utils import gpu_manager

            # Ensure we run on CUDA if available
            self.device = "cuda" if (torch.cuda.is_available() and gpu_manager.has_gpu) else "cpu"
            
            # Using a balanced model to handle conversational fallback on CUDA
            model_name = "google/flan-t5-base" 
            logger.info(f"Loading Copilot LLM ({model_name}) on {self.device.upper()} with balanced device map...")

            self.tokenizer = AutoTokenizer.from_pretrained(model_name)
            
            # Make the AI model run on CUDA and make it balanced
            if self.device == "cuda":
                try:
                    self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name, device_map="balanced")
                except ValueError:
                    # Fallback if accelerate is missing
                    self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name).to(self.device)
            else:
                self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name)
                
            self.llm_available = True
            logger.info("Copilot LLM Engine loaded and ready.")
        except Exception as e:
            logger.warning(f"Could not initialize LLM for Copilot: {e}")
            self.llm_available = False

    def _generate_llm_response(self, query: str) -> str:
        if not self.llm_available:
            return "I'm sorry, my neural engine is currently unavailable."
            
        import torch
        prompt = f"Answer this question as a helpful AI assistant for a storage optimization app: {query}"
        try:
            inputs = self.tokenizer(prompt, return_tensors="pt").to(self.model.device)
            with torch.no_grad():
                outputs = self.model.generate(**inputs, max_new_tokens=100, do_sample=True, temperature=0.7)
            response = self.tokenizer.decode(outputs[0], skip_special_tokens=True).strip()
            return response
        except Exception as e:
            logger.error(f"LLM generation failed: {e}")
            return "I encountered an error while trying to think about that."

    # ── Public API ────────────────────────────────────────────────────

    def generate_response(
        self, user_query: str, scan_results: Dict = None
    ) -> CopilotResponse:
        """
        Main entry point. Accepts a user query and returns a structured
        CopilotResponse containing text, optional action, suggestions,
        and an interaction_id for feedback attachment.

        If scan_results is passed (legacy compat), we populate the state bus.
        """
        # Legacy compat: populate state from scan_results arg
        if scan_results and not self.state.has_scan_data():
            self.state.scan_results = scan_results

        # Record user turn
        self.history.append(ConversationTurn(role="user", text=user_query))

        # 1. Extract entities
        entities = self._extract_entities(user_query)
        self._last_entities = entities

        # 2. Check for rephrase of a negatively-rated query
        rephrase_hint = None
        if self.memory:
            rephrase_hint = self.memory.detect_rephrase(user_query)

        # 3. Classify intent (using brain overlay if available)
        active_intents = None
        if self.brain:
            active_intents = self.brain.get_active_intents()

        # Also apply learned patterns from memory as score boosts
        intents = classify_intent(user_query, active_intents)

        # Apply learned-pattern boosts from memory
        if self.memory:
            intents = self._apply_learned_boosts(user_query, intents)

        # If rephrase detected, bias towards the corrected intent
        if rephrase_hint and intents:
            intents = self._bias_intent(intents, rephrase_hint, boost=5.0)

        top_intent = intents[0][0] if intents else "help"
        top_confidence = intents[0][1] if intents else 0.0
        self._last_intent = top_intent

        logger.info(
            f"Co-Pilot | Intent: {top_intent} (conf={top_confidence:.1f}) "
            f"| Entities: {entities} | Query: {user_query[:80]}"
        )

        # 4. Route to handler
        handler = self._get_handler(top_intent)
        response = handler(user_query, entities, intents)

        # 5. Check if brain has a custom response template
        if self.brain:
            template = self.brain.get_response_template(top_intent)
            if template and not response.action:
                # Use template but keep suggestions/action
                response = CopilotResponse(
                    text=template,
                    action=response.action,
                    suggestions=response.suggestions,
                )

        # 6. Log interaction to memory
        interaction_id = None
        if self.memory:
            interaction_id = self.memory.log_interaction(
                query=user_query,
                detected_intent=top_intent,
                confidence=top_confidence,
                entities=entities,
                response_text=response.text,
                action_name=response.action.action if response.action else None,
                action_params=response.action.params if response.action else None,
            )
            response.interaction_id = interaction_id
            self._last_interaction_id = interaction_id

        # 7. Trigger self-reflection if due
        if self.brain and self.memory and self.brain.should_reflect(self.memory):
            try:
                changes = self.brain.self_reflect(self.memory)
                if changes:
                    logger.info("Brain self-reflection: %s", "; ".join(changes))
            except Exception as e:
                logger.error("Self-reflection failed: %s", e)

        # Record assistant turn
        self.history.append(
            ConversationTurn(
                role="assistant",
                text=response.text,
                metadata={
                    "intent": top_intent,
                    "action": response.action.action if response.action else None,
                    "interaction_id": interaction_id,
                },
            )
        )

        return response

    # For backward compatibility — returns plain string
    def generate_response_text(self, user_query: str, scan_results: Dict = None) -> str:
        return self.generate_response(user_query, scan_results).text

    # ── Learning Helpers ──────────────────────────────────────────────

    def _apply_learned_boosts(
        self, query: str, intents: List[Tuple[str, float]]
    ) -> List[Tuple[str, float]]:
        """
        Apply score boosts from learned patterns stored in memory.
        """
        if not self.memory:
            return intents

        import re as _re

        normalized = _re.sub(r"[^\w\s]", "", query.lower()).strip()
        patterns = self.memory.get_learned_patterns()
        boost_map: Dict[str, float] = {}
        for p in patterns:
            pat = p["query_pattern"]
            # Exact or substring match
            if pat in normalized or normalized in pat:
                intent = p["correct_intent"]
                boost_map[intent] = boost_map.get(intent, 0) + p["score_boost"]

        if not boost_map:
            return intents

        # Apply boosts
        boosted = {}
        for name, score in intents:
            boosted[name] = score + boost_map.get(name, 0)
        # Add intents that only appear in boosts
        for name, boost in boost_map.items():
            if name not in boosted:
                boosted[name] = boost

        ranked = sorted(boosted.items(), key=lambda x: x[1], reverse=True)
        return [(n, s) for n, s in ranked if s > 0]

    def _bias_intent(
        self, intents: List[Tuple[str, float]], target: str, boost: float = 5.0
    ) -> List[Tuple[str, float]]:
        """Bias the classification towards a specific intent (for rephrase handling)."""
        result = []
        found = False
        for name, score in intents:
            if name == target:
                result.append((name, score + boost))
                found = True
            else:
                result.append((name, score))
        if not found:
            result.append((target, boost))
        result.sort(key=lambda x: x[1], reverse=True)
        return result

    # ── Entity Extraction ─────────────────────────────────────────────

    def _extract_entities(self, text: str) -> Dict:
        entities = {}
        drive = _extract_drive_letter(text)
        if drive:
            entities["drive"] = drive
        path = _extract_path(text)
        if path:
            entities["path"] = path
        size = _extract_size_mention(text)
        if size is not None:
            entities["size_gb"] = size
        days = _extract_time_range(text)
        if days:
            entities["days"] = days
        tab = _resolve_tab(text)
        if tab:
            entities["tab"] = tab
        return entities

    # ── Handler Router ────────────────────────────────────────────────

    def _get_handler(self, intent: str):
        handlers = {
            "scan_storage": self._handle_scan,
            "clean_storage": self._handle_clean,
            "why_full": self._handle_why_full,
            "disk_usage": self._handle_disk_usage,
            "health_check": self._handle_health_check,
            "system_info": self._handle_system_info,
            "process_info": self._handle_process_info,
            "get_advice": self._handle_advice,
            "explain_recommendation": self._handle_explain,
            "predict_growth": self._handle_predict,
            "history": self._handle_history,
            "navigate": self._handle_navigate,
            "change_theme": self._handle_theme,
            "change_settings": self._handle_settings,
            "safety_check": self._handle_safety,
            "relocate": self._handle_relocate,
            "largest_files": self._handle_largest,
            "specific_path": self._handle_specific_path,
            "greeting": self._handle_greeting,
            "thanks": self._handle_thanks,
            "help": self._handle_help,
            "who_are_you": self._handle_who,
            "joke": self._handle_joke,
            "web_search": self._handle_web_search,
            "brain_status": self._handle_brain_status,
        }
        return handlers.get(intent, self._handle_fallback)

    # ═══════════════════════════════════════════════════════════════════
    # Intent Handlers
    # ═══════════════════════════════════════════════════════════════════

    def _handle_scan(self, query, entities, intents) -> CopilotResponse:
        if self.state.has_scan_data():
            age_mins = (
                int((time.time() - self.state.last_scan_time) / 60)
                if self.state.last_scan_time
                else 999
            )
            if age_mins < 5:
                return CopilotResponse(
                    text=f"I ran a scan just {age_mins} minute(s) ago and found **{self.state.freeable_gb():.2f} GB** of reclaimable space across {len(self.state.scan_results)} targets. Would you like me to run a fresh scan anyway?",
                    action=None,
                    suggestions=["Run fresh scan", "Show scan details", "Clean up now"],
                )
        return CopilotResponse(
            text="Starting a full storage scan now. I'll analyze your drives, caches, temp files, developer environments, and look for anomalies. This may take a moment...",
            action=CopilotAction(
                action="scan", confirmation="Initiating full storage scan"
            ),
            suggestions=["Show disk usage while waiting", "What will the scan check?"],
        )

    def _handle_clean(self, query, entities, intents) -> CopilotResponse:
        if not self.state.has_scan_data():
            return CopilotResponse(
                text="I need to scan your storage first before I can safely clean anything. Let me run a scan to identify what's safe to remove.",
                action=CopilotAction(
                    action="scan", confirmation="Running scan before cleanup"
                ),
                suggestions=["What will be cleaned?", "Is it safe?"],
            )

        gb = self.state.freeable_gb()
        targets_summary = []
        for name, data in self.state.scan_results.items():
            if (
                isinstance(data, dict)
                and data.get("exists")
                and data.get("size", 0) > 0
            ):
                size_mb = data["size"] / (1024**2)
                targets_summary.append(f"  - **{name}**: {size_mb:.0f} MB")

        detail = "\n".join(targets_summary[:8])
        if len(targets_summary) > 8:
            detail += f"\n  - ... and {len(targets_summary) - 8} more"

        return CopilotResponse(
            text=f"I've identified **{gb:.2f} GB** of reclaimable space. Here's what I'll clean:\n\n{detail}\n\nAll files will be sent to the Recycle Bin (Quarantine Mode) for safety. Shall I proceed?",
            action=CopilotAction(
                action="clean",
                confirmation=f"Clean {gb:.2f} GB of cache and temp files",
            ),
            suggestions=[
                "Yes, clean it",
                "Show me more details first",
                "Is this safe?",
            ],
        )

    def _handle_why_full(self, query, entities, intents) -> CopilotResponse:
        drive = entities.get("drive", "C:")
        usage = self.telemetry.get_disk_usage(f"{drive}\\")

        if "error" in usage:
            return CopilotResponse(
                text=f"I can't access drive {drive}. Make sure it's connected and accessible."
            )

        parts = [
            f"Your **{drive}** drive is **{usage['percent']}%** full ({usage['used_gb']:.1f} GB used, {usage['free_gb']:.1f} GB free out of {usage['total_gb']:.1f} GB)."
        ]

        if self.state.has_scan_data():
            gb = self.state.freeable_gb()
            # Find the biggest culprits
            culprits = []
            for name, data in self.state.scan_results.items():
                if (
                    isinstance(data, dict)
                    and data.get("exists")
                    and data.get("size", 0) > 0
                ):
                    culprits.append((name, data["size"] / (1024**3)))
            culprits.sort(key=lambda x: x[1], reverse=True)

            if culprits:
                parts.append(f"\n**Top storage consumers from my last scan:**")
                for name, size in culprits[:5]:
                    parts.append(f"  - **{name}**: {size:.2f} GB")
                parts.append(f"\nTotal reclaimable: **{gb:.2f} GB**")

            if self.state.dev_envs:
                dev_total = sum(e["size"] for e in self.state.dev_envs) / (1024**3)
                parts.append(
                    f"\nI also found **{len(self.state.dev_envs)} developer environments** consuming **{dev_total:.1f} GB** (node_modules, venvs, etc.)"
                )

            if self.state.large_orphans:
                orphan_total = sum(o["size"] for o in self.state.large_orphans) / (
                    1024**3
                )
                parts.append(
                    f"\nPlus **{len(self.state.large_orphans)} large orphan files** totaling **{orphan_total:.1f} GB** (ISOs, archives, etc.)"
                )
        else:
            parts.append(
                "\nI haven't scanned your system yet. Run a scan and I'll tell you exactly what's eating your space."
            )

        return CopilotResponse(
            text="\n".join(parts),
            suggestions=["Scan my storage", "Clean up now", "Show all drives"],
        )

    def _handle_disk_usage(self, query, entities, intents) -> CopilotResponse:
        drive = entities.get("drive")
        if drive:
            usage = self.telemetry.get_disk_usage(f"{drive}\\")
            if "error" in usage:
                return CopilotResponse(text=f"Drive {drive} is not accessible.")
            return CopilotResponse(
                text=f"**{drive} Drive:**\n  Total: {usage['total_gb']:.1f} GB | Used: {usage['used_gb']:.1f} GB | Free: {usage['free_gb']:.1f} GB | Usage: {usage['percent']}%",
                suggestions=["Scan for junk on this drive", "Show all drives"],
            )

        # Show all drives
        drives = self.telemetry.get_all_drives()
        if not drives:
            return CopilotResponse(
                text="I couldn't detect any fixed drives on your system."
            )

        parts = ["**Disk Usage Summary:**\n"]
        for d in drives:
            if "error" in d:
                continue
            bar_filled = int(d["percent"] / 5)
            bar_empty = 20 - bar_filled
            bar = "[" + "|" * bar_filled + "." * bar_empty + "]"
            status = ""
            if d["percent"] > 90:
                status = "  ** CRITICAL **"
            elif d["percent"] > 75:
                status = "  * Warning *"
            parts.append(
                f"  **{d['drive']}** {bar} {d['percent']}%  ({d['free_gb']:.1f} GB free of {d['total_gb']:.1f} GB){status}"
            )

        return CopilotResponse(
            text="\n".join(parts),
            suggestions=["Why is my disk full?", "Scan storage", "Show system info"],
        )

    def _handle_health_check(self, query, entities, intents) -> CopilotResponse:
        return CopilotResponse(
            text="I'll run a **System Health Check** which includes:\n\n  1. **SFC (System File Checker)** — scans and repairs protected system files\n  2. **DISM** — checks Windows component store integrity\n\nThis requires administrator privileges and may take several minutes. Starting now...",
            action=CopilotAction(
                action="health_check", confirmation="Running SFC and DISM health checks"
            ),
            suggestions=["What does SFC do?", "Show system info"],
        )

    def _handle_system_info(self, query, entities, intents) -> CopilotResponse:
        info = self.telemetry.get_system_info()
        lines = ["**System Information:**\n"]
        lines.append(
            f"  OS: Windows {info.get('os_release', '?')} ({info.get('os_version', '?')})"
        )
        lines.append(f"  Architecture: {info.get('architecture', '?')}")
        lines.append(f"  Processor: {info.get('processor', 'Unknown')}")
        if "cpu_count" in info:
            lines.append(
                f"  CPU Cores: {info['cpu_count']} | Current Load: {info.get('cpu_percent', '?')}%"
            )
        if "ram_total_gb" in info:
            lines.append(
                f"  RAM: {info['ram_used_gb']:.1f} / {info['ram_total_gb']:.1f} GB ({info['ram_percent']}% used)"
            )
        lines.append(f"  Hostname: {info.get('hostname', '?')}")

        # Disk summary
        drives = self.telemetry.get_all_drives()
        for d in drives:
            if "error" not in d:
                lines.append(
                    f"  {d['drive']} {d['used_gb']:.1f}/{d['total_gb']:.1f} GB ({d['percent']}%)"
                )

        return CopilotResponse(
            text="\n".join(lines),
            suggestions=["Show top processes", "Check disk usage", "Run health check"],
        )

    def _handle_process_info(self, query, entities, intents) -> CopilotResponse:
        procs = self.telemetry.get_top_processes(8)
        if not procs:
            return CopilotResponse(
                text="I couldn't retrieve process information. The psutil module may not be available."
            )

        lines = ["**Top Processes by Memory Usage:**\n"]
        for i, p in enumerate(procs, 1):
            lines.append(
                f"  {i}. **{p['name']}** (PID {p['pid']}) — {p['memory_mb']:.0f} MB RAM"
            )

        total_mem = sum(p["memory_mb"] for p in procs)
        lines.append(
            f"\n  Top {len(procs)} processes using **{total_mem:.0f} MB** total."
        )

        return CopilotResponse(
            text="\n".join(lines),
            suggestions=["Show system info", "Why is my disk full?", "Scan storage"],
        )

    def _handle_advice(self, query, entities, intents) -> CopilotResponse:
        if self.state.advisor_recommendations:
            recs = self.state.advisor_recommendations
            lines = [f"**AI Advisor has {len(recs)} recommendation(s):**\n"]
            for i, rec in enumerate(recs[:6], 1):
                risk_badge = {"High": "!!!", "Medium": "!!", "Low": "."}.get(
                    rec.get("risk", "Low"), ""
                )
                lines.append(
                    f"  {i}. [{rec.get('risk', '?')} Risk{risk_badge}] **{rec.get('type', 'Insight')}** (confidence: {rec.get('confidence', '?')}%)"
                )
                lines.append(f"     {rec.get('message', '')[:200]}")
            if len(recs) > 6:
                lines.append(
                    f"\n  ... and {len(recs) - 6} more. Check the AI Advisor tab for the full list."
                )
            return CopilotResponse(
                text="\n".join(lines),
                action=CopilotAction(
                    action="navigate",
                    params={"tab": "advisor"},
                    confirmation="Opening AI Advisor tab",
                ),
                suggestions=[
                    "Explain recommendation #1",
                    "Run cleanup",
                    "Show planner",
                ],
            )

        if self.state.has_scan_data():
            return CopilotResponse(
                text=f"Based on my scan, you have **{self.state.freeable_gb():.2f} GB** of reclaimable space. I'd recommend:\n\n  1. **Clean temp/cache files** — quickest win with zero risk\n  2. **Check the Planner tab** — I've generated optimized cleanup plans\n  3. **Review developer environments** — node_modules and venvs often waste space\n\nWant me to navigate you to the AI Advisor for detailed recommendations?",
                action=CopilotAction(
                    action="navigate",
                    params={"tab": "advisor"},
                    confirmation="Opening AI Advisor",
                ),
                suggestions=["Clean now", "Show planner", "Show largest files"],
            )

        return CopilotResponse(
            text="I need to analyze your system first. Let me run a scan so I can give you data-driven recommendations.",
            action=CopilotAction(
                action="scan", confirmation="Running scan for AI analysis"
            ),
            suggestions=["What will the scan find?", "Show disk usage"],
        )

    def _handle_explain(self, query, entities, intents) -> CopilotResponse:
        # Try to find what the user wants explained from context
        if self.state.advisor_recommendations:
            # Check if they referenced a number
            match = re.search(r"#?\s*(\d+)", query)
            idx = 0
            if match:
                idx = max(0, int(match.group(1)) - 1)
            if idx < len(self.state.advisor_recommendations):
                rec = self.state.advisor_recommendations[idx]
                return CopilotResponse(
                    text=f"**{rec.get('type', 'Recommendation')}** (Risk: {rec.get('risk', '?')}, Confidence: {rec.get('confidence', '?')}%)\n\n{rec.get('message', 'No details available.')}\n\n**Why this matters:** Storage issues compound over time. Addressing {rec.get('risk', 'this').lower()}-risk items prevents future disk space emergencies and keeps your system running smoothly.",
                    suggestions=[
                        "Clean this up",
                        "Next recommendation",
                        "Show all advice",
                    ],
                )

        # Fallback: explain what the copilot can do
        return self._handle_help(query, entities, intents)

    def _handle_predict(self, query, entities, intents) -> CopilotResponse:
        days = entities.get("days", 7)
        try:
            from core.time_machine import StorageTimeMachine

            tm = StorageTimeMachine()
            report = tm.get_growth_report(days=days)
            if report and report.get("growth_gb") is not None:
                growth = report["growth_gb"]
                daily_rate = growth / max(report.get("days", 1), 1)
                projected_7d = daily_rate * 7
                projected_30d = daily_rate * 30

                c_usage = self.telemetry.get_disk_usage("C:\\")
                free_gb = c_usage.get("free_gb", 0)
                days_until_full = (
                    int(free_gb / daily_rate) if daily_rate > 0.01 else 999
                )

                lines = [f"**Storage Growth Analysis (last {days} days):**\n"]
                lines.append(
                    f"  Growth observed: **{growth:+.2f} GB** over {report.get('days', '?'):.1f} days"
                )
                lines.append(f"  Daily rate: **{daily_rate:+.3f} GB/day**")
                lines.append(f"  7-day projection: **{projected_7d:+.2f} GB**")
                lines.append(f"  30-day projection: **{projected_30d:+.2f} GB**")
                if days_until_full < 365 and daily_rate > 0:
                    lines.append(
                        f"\n  At this rate, your C: drive could fill up in approximately **{days_until_full} days**."
                    )
                else:
                    lines.append(
                        f"\n  Your storage growth is stable. No immediate concern."
                    )
                return CopilotResponse(
                    text="\n".join(lines),
                    action=CopilotAction(
                        action="navigate",
                        params={"tab": "timeline"},
                        confirmation="Opening Time Machine",
                    ),
                    suggestions=[
                        "Show timeline chart",
                        "What's causing the growth?",
                        "Clean up now",
                    ],
                )
            else:
                return CopilotResponse(
                    text="I don't have enough historical data to make predictions yet. Run a few scans over the next few days and I'll be able to show you trends and forecasts.",
                    suggestions=["Run a scan now", "Show current disk usage"],
                )
        except Exception as e:
            logger.error(f"Prediction error: {e}")
            return CopilotResponse(
                text="I couldn't generate a prediction right now. Try running a scan first to build up historical data.",
                suggestions=["Scan storage", "Show disk usage"],
            )

    def _handle_history(self, query, entities, intents) -> CopilotResponse:
        return CopilotResponse(
            text="I'll open the **Time Machine** tab where you can see your storage growth timeline, historical snapshots, and identify which applications have been growing the fastest.",
            action=CopilotAction(
                action="navigate",
                params={"tab": "timeline"},
                confirmation="Opening Time Machine",
            ),
            suggestions=[
                "Predict future growth",
                "What's causing growth?",
                "Show system info",
            ],
        )

    def _handle_navigate(self, query, entities, intents) -> CopilotResponse:
        tab = entities.get("tab")
        if not tab:
            tab = _resolve_tab(query)

        if tab:
            tab_display = tab.replace("_", " ").title()
            return CopilotResponse(
                text=f"Navigating to **{tab_display}**.",
                action=CopilotAction(
                    action="navigate",
                    params={"tab": tab},
                    confirmation=f"Switching to {tab_display}",
                ),
            )

        return CopilotResponse(
            text="I can navigate you to any section. Which tab would you like?\n\n  - **Dashboard** — System overview and heatmap\n  - **Auto Cleanup** — Clean temp/cache files\n  - **Relocation** — Move caches to other drives\n  - **System Health** — SFC & DISM integrity checks\n  - **AI Advisor** — ML-powered recommendations\n  - **Planner** — Optimization plans\n  - **Time Machine** — Historical storage trends\n  - **Settings** — App configuration",
            suggestions=["Dashboard", "AI Advisor", "Settings"],
        )

    def _handle_theme(self, query, entities, intents) -> CopilotResponse:
        q = query.lower()
        theme = None
        if "dark" in q:
            theme = "dark"
        elif "light" in q:
            theme = "light"
        elif "auto" in q or "system" in q:
            theme = "auto"

        if theme:
            return CopilotResponse(
                text=f"Switching to **{theme.title()}** theme now.",
                action=CopilotAction(
                    action="change_theme",
                    params={"theme": theme},
                    confirmation=f"Applying {theme} theme",
                ),
            )

        return CopilotResponse(
            text="Which theme would you like? I support:\n  - **Dark** — Easy on the eyes\n  - **Light** — Bright and clean\n  - **Auto** — Follows your Windows system setting",
            suggestions=["Dark mode", "Light mode", "Auto"],
        )

    def _handle_settings(self, query, entities, intents) -> CopilotResponse:
        q = query.lower()

        # Detect specific setting toggles
        setting_map = {
            "gpu": ("gpu_enabled", "GPU Acceleration"),
            "cuda": ("gpu_enabled", "GPU Acceleration"),
            "acrylic": ("acrylic_effect", "Acrylic Effect"),
            "mica": ("acrylic_effect", "Acrylic Effect"),
            "transparency": ("acrylic_effect", "Acrylic Effect"),
            "quarantine": ("quarantine_mode", "Quarantine Mode"),
            "recycle": ("quarantine_mode", "Quarantine Mode"),
            "restore point": ("auto_restore_point", "Auto Restore Points"),
            "lazy": ("lazy_loading", "Lazy Model Loading"),
        }

        for keyword, (setting_key, display_name) in setting_map.items():
            if keyword in q:
                enable = "enable" in q or "turn on" in q or "on" in q
                disable = "disable" in q or "turn off" in q or "off" in q
                if enable or disable:
                    value = enable and not disable
                    return CopilotResponse(
                        text=f"{'Enabling' if value else 'Disabling'} **{display_name}**.",
                        action=CopilotAction(
                            action="change_setting",
                            params={"key": setting_key, "value": value},
                            confirmation=f"{'Enable' if value else 'Disable'} {display_name}",
                        ),
                    )

        return CopilotResponse(
            text="I can navigate you to Settings where you can configure theme, GPU acceleration, VRAM budget, AI models, safety options, and more.",
            action=CopilotAction(
                action="navigate",
                params={"tab": "settings"},
                confirmation="Opening Settings",
            ),
            suggestions=[
                "Enable dark mode",
                "Toggle GPU acceleration",
                "Show current settings",
            ],
        )

    def _handle_safety(self, query, entities, intents) -> CopilotResponse:
        lines = ["**Safety & Security Status:**\n"]
        lines.append("  - **Quarantine Mode**: Files go to Recycle Bin (recoverable)")
        lines.append("  - **Auto Restore Points**: Created before every cleanup")
        lines.append(
            "  - **File Safety Classifier**: Random Forest ML model verifies each target"
        )
        lines.append(
            "  - **Protected Paths**: System32, WinSxS, SysWOW64 are never touched"
        )

        if self.state.startup_anomalies:
            lines.append(
                f"\n  **Security Alerts**: {len(self.state.startup_anomalies)} startup anomaly(ies) detected!"
            )
            for a in self.state.startup_anomalies[:3]:
                lines.append(f"    - {a.get('message', 'Unknown')}")
        else:
            lines.append("\n  No startup anomalies detected. Your system looks clean.")

        lines.append(
            "\nAll cleanup operations are reversible. I prioritize your system's safety above everything."
        )

        return CopilotResponse(
            text="\n".join(lines),
            suggestions=["Run a scan", "Show system health", "Clean with safety on"],
        )

    def _handle_relocate(self, query, entities, intents) -> CopilotResponse:
        if not self.state.adv_results:
            return CopilotResponse(
                text="I need to scan first to identify what can be relocated. Let me run a scan.",
                action=CopilotAction(
                    action="scan", confirmation="Scanning for relocatable targets"
                ),
            )

        lines = ["**Relocatable Targets:**\n"]
        for name, data in self.state.adv_results.items():
            if isinstance(data, dict) and data.get("exists"):
                size_gb = data.get("size", 0) / (1024**3)
                lines.append(
                    f"  - **{name}**: {size_gb:.2f} GB at `{data.get('path', '?')}`"
                )

        lines.append(
            "\nRelocation creates an NTFS junction (symlink) so apps continue working transparently while data lives on another drive."
        )

        return CopilotResponse(
            text="\n".join(lines),
            action=CopilotAction(
                action="navigate",
                params={"tab": "relocation"},
                confirmation="Opening Relocation tab",
            ),
            suggestions=[
                "What is a junction?",
                "Is relocation safe?",
                "Show disk usage",
            ],
        )

    def _handle_largest(self, query, entities, intents) -> CopilotResponse:
        if not self.state.has_scan_data():
            return CopilotResponse(
                text="Let me scan your system first so I can show you the largest space consumers.",
                action=CopilotAction(
                    action="scan", confirmation="Scanning for largest files"
                ),
            )

        items = []
        for name, data in self.state.scan_results.items():
            if (
                isinstance(data, dict)
                and data.get("exists")
                and data.get("size", 0) > 0
            ):
                items.append((name, data["size"] / (1024**3), data.get("path", "")))

        items.sort(key=lambda x: x[1], reverse=True)

        lines = ["**Largest Space Consumers:**\n"]
        for i, (name, size, path) in enumerate(items[:10], 1):
            lines.append(f"  {i}. **{name}** — {size:.2f} GB")
            if path:
                lines.append(f"     `{path}`")

        if self.state.large_orphans:
            lines.append(
                f"\n**Large Orphan Files:** ({len(self.state.large_orphans)} found)"
            )
            for orphan in self.state.large_orphans[:5]:
                og = orphan["size"] / (1024**3)
                lines.append(f"  - `{os.path.basename(orphan['path'])}` — {og:.2f} GB")

        return CopilotResponse(
            text="\n".join(lines),
            suggestions=["Clean these up", "Why is my disk full?", "Show AI advice"],
        )

    def _handle_specific_path(self, query, entities, intents) -> CopilotResponse:
        path = entities.get("path")
        if not path:
            return CopilotResponse(
                text="Please specify a file or folder path and I'll analyze it for you.",
                suggestions=["Check C:\\Users", "Show disk usage"],
            )

        if os.path.isdir(path):
            size = self.telemetry.get_folder_size(path)
            if size is not None:
                return CopilotResponse(
                    text=f"**Folder Analysis:** `{path}`\n  Size: **{size:.3f} GB**\n  Status: {'Accessible' if os.access(path, os.R_OK) else 'Restricted access'}",
                    suggestions=["Scan full storage", "Show largest files"],
                )
        elif os.path.isfile(path):
            try:
                size_mb = os.path.getsize(path) / (1024**2)
                return CopilotResponse(
                    text=f"**File:** `{path}`\n  Size: **{size_mb:.1f} MB**"
                )
            except Exception:
                pass

        return CopilotResponse(
            text=f"I can't access `{path}`. It may not exist or I don't have permission."
        )

    def _handle_greeting(self, query, entities, intents) -> CopilotResponse:
        hour = datetime.datetime.now().hour
        if hour < 12:
            greeting = "Good morning"
        elif hour < 17:
            greeting = "Good afternoon"
        else:
            greeting = "Good evening"

        c_usage = self.telemetry.get_disk_usage("C:\\")
        status = ""
        if "error" not in c_usage:
            if c_usage["percent"] > 90:
                status = f" Your C: drive is at **{c_usage['percent']}%** — that's critical! I'd strongly recommend a scan."
            elif c_usage["percent"] > 75:
                status = f" Your C: drive is at **{c_usage['percent']}%** — getting a bit full. Want me to scan for junk?"
            else:
                status = (
                    f" Your C: drive is at **{c_usage['percent']}%** — looking healthy."
                )

        return CopilotResponse(
            text=f"{greeting}! I'm your AI System Co-Pilot, ready to help you optimize your PC.{status}\n\nWhat would you like to do?",
            suggestions=["Scan my storage", "Show disk usage", "What can you do?"],
        )

    def _handle_thanks(self, query, entities, intents) -> CopilotResponse:
        return CopilotResponse(
            text="You're welcome! I'm always here to help. Is there anything else you'd like me to check or optimize?",
            suggestions=["Scan storage", "Show system info", "Get AI advice"],
        )

    def _handle_help(self, query, entities, intents) -> CopilotResponse:
        return CopilotResponse(
            text="Here's everything I can do for you:\n\n"
            "**Storage Management:**\n"
            "  - Scan your storage for junk, caches, and temp files\n"
            "  - Clean up identified waste safely\n"
            "  - Show disk usage across all drives\n"
            "  - Find the largest files and folders\n"
            "  - Explain why your disk is full\n\n"
            "**System Intelligence:**\n"
            "  - Show detailed system info (CPU, RAM, OS)\n"
            "  - Show top processes using the most resources\n"
            "  - Run system health checks (SFC & DISM)\n"
            "  - Check security and startup anomalies\n\n"
            "**AI-Powered Features:**\n"
            "  - Get personalized optimization recommendations\n"
            "  - Predict future storage growth\n"
            "  - View historical storage trends\n"
            "  - Explain any AI recommendation in detail\n\n"
            "**App Control:**\n"
            "  - Navigate to any tab (e.g., 'open AI Advisor')\n"
            "  - Change theme (dark/light/auto)\n"
            "  - Toggle settings (GPU, quarantine mode, etc.)\n"
            "  - Relocate heavy caches to other drives\n\n"
            "**Self-Improvement & Internet:**\n"
            "  - I learn from your feedback (thumbs up/down)\n"
            "  - I can search the web for answers I don't know locally\n"
            "  - I improve my own understanding over time\n"
            "  - Ask 'brain status' to see what I've learned\n\n"
            "Just ask me anything in plain English!",
            suggestions=["Scan my storage", "Why is my disk full?", "Brain status"],
        )

    def _handle_who(self, query, entities, intents) -> CopilotResponse:
        brain_note = ""
        if self.brain:
            summary = self.brain.get_brain_summary()
            mods = summary.get("total_modifications", 0)
            if mods > 0:
                brain_note = f"\n\nI've made **{mods} self-improvements** so far — I'm always learning from our conversations."

        return CopilotResponse(
            text="I'm the **AI System Co-Pilot** — an intelligent assistant built directly into Storage Optimizer.\n\n"
            "I combine real-time system telemetry, ML-powered analysis, and natural language understanding to help you "
            "manage your storage, diagnose problems, and keep your PC running smoothly.\n\n"
            "**What makes me special:**\n"
            "  - I **learn and improve** from every conversation — my understanding gets better over time\n"
            "  - I can **search the internet** when I don't know something locally\n"
            "  - I have a **self-improving brain** that rewrites its own patterns, keywords, and responses\n"
            "  - I remember your preferences and adapt to how you ask things\n\n"
            f"Think of me as a storage expert who knows your system inside and out — and keeps getting smarter.{brain_note}",
            suggestions=["What can you do?", "Brain status", "Search something"],
        )

    def _handle_joke(self, query, entities, intents) -> CopilotResponse:
        jokes = [
            "Why did the hard drive go to therapy? Because it had too many bad sectors and couldn't handle the fragmentation in its life.",
            "My C: drive told me it needed space. I said 'We all do, buddy. We all do.'",
            "There are only 10 types of people: those who understand binary, and those with full hard drives.",
            "I asked my SSD how it was feeling. It said 'I'm running low... on patience and gigabytes.'",
            "Why don't temp files ever get invited to parties? Because they always get cleaned up.",
        ]
        import random

        joke = random.choice(jokes)
        return CopilotResponse(
            text=f"{joke}\n\nBut seriously, need me to check your storage?",
            suggestions=[
                "Yes, scan my storage",
                "Show disk usage",
                "Tell another joke",
            ],
        )

    def _handle_web_search(self, query, entities, intents) -> CopilotResponse:
        """Search the internet for information the copilot doesn't know locally."""
        if not self.brain:
            return CopilotResponse(
                text="Web search is not available right now — my brain module isn't loaded.",
                suggestions=["What can you do?", "Show system info"],
            )

        # Extract the actual search query — strip common prefixes
        import re as _re

        q = query.strip()
        q = _re.sub(
            r"^(search|google|look\s*up|find|web\s*search|search\s*(the\s*)?web\s*(for)?)\s*:?\s*",
            "",
            q,
            flags=_re.IGNORECASE,
        ).strip()
        if not q:
            return CopilotResponse(
                text="What would you like me to search for? Just say something like **'search how to free up disk space'**.",
                suggestions=[
                    "Search Windows temp files",
                    "Search SSD optimization tips",
                ],
            )

        result = self.brain.web_search(q, memory=self.memory)

        if result and result.get("abstract"):
            source = result.get("source", "DuckDuckGo")
            url = result.get("url", "")
            abstract = result["abstract"]
            link_text = f"\n\n*Source: [{source}]({url})*" if url else ""
            return CopilotResponse(
                text=f"**Web Search:** {q}\n\n{abstract}{link_text}",
                suggestions=[
                    "Search something else",
                    "Brain status",
                    "What can you do?",
                ],
            )
        elif result and result.get("related"):
            # No direct answer but we have related topics
            related = result["related"][:5]
            topics = "\n".join(f"  - {r}" for r in related)
            return CopilotResponse(
                text=f'I couldn\'t find a direct answer for **"{q}"**, but here are some related topics:\n\n{topics}',
                suggestions=[related[0] if related else "Try another search"],
            )
        else:
            return CopilotResponse(
                text=f'I searched the web for **"{q}"** but couldn\'t find a clear answer. '
                "Try rephrasing your question or being more specific.",
                suggestions=[
                    "Try another search",
                    "What can you do?",
                    "Show system info",
                ],
            )

    def _handle_brain_status(self, query, entities, intents) -> CopilotResponse:
        """Report on the copilot's self-improvement brain state."""
        if not self.brain:
            return CopilotResponse(
                text="My brain module isn't loaded — I'm running in basic mode without self-improvement.",
                suggestions=["What can you do?", "Scan my storage"],
            )

        summary = self.brain.get_brain_summary()
        details = self.brain.get_modification_details()

        total_mods = summary.get("total_modifications", 0)
        new_intents = summary.get("new_intents", [])
        active_count = summary.get("active_intent_count", 0)
        base_count = summary.get("base_intent_count", 0)
        templates = summary.get("response_templates", 0)
        fallback_hints = summary.get("fallback_hints", 0)
        has_personality = summary.get("has_personality_notes", False)
        last_mod = summary.get("last_modified", 0)

        # Build the status report
        lines = ["**Brain Status Report**\n"]

        # Core stats
        lines.append(
            f"**Intents:** {active_count} active ({base_count} built-in + {len(new_intents)} learned)"
        )
        lines.append(f"**Modifications:** {total_mods} total changes applied")
        lines.append(f"**Response Templates:** {templates} custom templates")
        lines.append(f"**Fallback Hints:** {fallback_hints} learned hints")
        lines.append(
            f"**Personality:** {'Customized' if has_personality else 'Default'}"
        )

        if last_mod:
            from datetime import datetime

            ts = datetime.fromtimestamp(last_mod).strftime("%Y-%m-%d %H:%M")
            lines.append(f"**Last Brain Update:** {ts}")

        # Show learned intents if any
        if new_intents:
            lines.append(f"\n**Learned Intent Categories:** {', '.join(new_intents)}")

        # Show recent modifications summary
        mods = details.get("modifications", {})
        if mods:
            lines.append("\n**Recent Modifications:**")
            count = 0
            for intent_name, mod_list in mods.items():
                for mod in mod_list[-2:]:  # Last 2 per intent
                    action = mod.get("action", "?")
                    reason = mod.get("reason", "")
                    lines.append(
                        f"  - *{intent_name}*: {action}"
                        + (f" — {reason}" if reason else "")
                    )
                    count += 1
                    if count >= 8:
                        break
                if count >= 8:
                    remaining = total_mods - count
                    if remaining > 0:
                        lines.append(f"  - *...and {remaining} more*")
                    break

        # Memory stats if available
        if self.memory:
            try:
                usage = self.memory.get_usage_stats()
                total_interactions = sum(s.get("count", 0) for s in usage.values())
                if total_interactions > 0:
                    lines.append(f"\n**Total Interactions:** {total_interactions}")
                    top_intents = sorted(
                        usage.items(), key=lambda x: x[1].get("count", 0), reverse=True
                    )[:3]
                    top_str = ", ".join(f"{k} ({v['count']})" for k, v in top_intents)
                    lines.append(f"**Most Used:** {top_str}")
            except Exception:
                pass

        return CopilotResponse(
            text="\n".join(lines),
            suggestions=["What can you do?", "Search something", "Scan my storage"],
        )

    def _handle_fallback(self, query, entities, intents) -> CopilotResponse:
        """Intelligent fallback that tries to be helpful even when intent is unclear."""
        q = query.lower()

        # If the user mentions a drive letter, show its usage
        drive = entities.get("drive")
        if drive:
            return self._handle_disk_usage(query, entities, intents)

        # If they mention a path, analyze it
        if entities.get("path"):
            return self._handle_specific_path(query, entities, intents)

        # If there's a tab reference, navigate
        if entities.get("tab"):
            return self._handle_navigate(query, entities, intents)

        # ── Try LLM Generation ───────────────────────────────────────────
        if getattr(self, "llm_available", False):
            llm_text = self._generate_llm_response(query)
            if llm_text and len(llm_text) > 5:
                return CopilotResponse(
                    text=f"[AI Generated] {llm_text}",
                    suggestions=["Scan my storage", "Help menu"]
                )

        # ── Try web search as a smart fallback ────────────────────────
        # If the query looks like a real question (not just gibberish),
        # try searching the web before giving up.
        if self.brain and len(q.split()) >= 3:
            try:
                web_result = self.brain.web_search(query, memory=self.memory)
                if web_result and web_result.get("abstract"):
                    source = web_result.get("source", "DuckDuckGo")
                    url = web_result.get("url", "")
                    abstract = web_result["abstract"]
                    link_text = f"\n\n*Source: [{source}]({url})*" if url else ""
                    return CopilotResponse(
                        text=f"I wasn't sure about that locally, so I searched the web:\n\n{abstract}{link_text}",
                        suggestions=[
                            "Search something else",
                            "What can you do?",
                            "Scan my storage",
                        ],
                    )
            except Exception:
                pass  # Web search failed — fall through to generic fallback

        # ── Check brain's custom fallback hints ───────────────────────
        extra_hints = ""
        if self.brain:
            hints = self.brain.get_custom_fallback_hints()
            if hints:
                extra_hints = "\n\nYou could also try:\n" + "\n".join(
                    f'  - "{h}"' for h in hints[:3]
                )

        # Generic smart fallback
        c_usage = self.telemetry.get_disk_usage("C:\\")
        status = ""
        if "error" not in c_usage:
            status = f" (Your C: drive is currently at {c_usage['percent']}% usage)"

        return CopilotResponse(
            text=f"I'm not sure I understood that perfectly, but I'm here to help!{status}\n\nHere are some things you can ask me:\n"
            '  - "Why is my disk full?"\n'
            '  - "Scan my storage"\n'
            '  - "Show disk usage"\n'
            '  - "Show system info"\n'
            '  - "Clean up my PC"\n'
            '  - "Give me advice"\n'
            '  - "Open the AI Advisor tab"\n'
            '  - "Switch to dark mode"\n'
            '  - "Search [anything]" — I can look it up online!\n\n'
            f"Or just type what you need in plain English — I'll figure it out!{extra_hints}",
            suggestions=["Scan storage", "Show disk usage", "Search the web"],
        )
