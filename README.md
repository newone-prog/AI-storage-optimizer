# AI Storage Optimizer

A secure, intelligent Windows storage management tool with integrated machine learning. Scans, analyzes, and cleans cache/temp files across 100+ locations with defense-in-depth safety guarantees.

## Core Features

1. **Safe Cache Scanner** -- Targets 100+ cache/temp locations across 13 categories (browser, developer, gaming, system, etc.) with process-aware scanning and vendor detection.
2. **Safe Cleaner** -- Multi-layer safety: Windows path blocking, critical extension guard (.exe/.dll/.sys), file-lock detection, 72h age gating, send2trash quarantine, and restore point management.
3. **RAM Cleaner** -- Reclaims memory via Windows kernel API (EmptyWorkingSet, NtSetSystemInformation).
4. **AI Co-Pilot** -- Conversational AI assistant with intent classification, entity extraction, action dispatch, web search integration, and persistent memory.
5. **ML Advisor** -- RandomForest staleness prediction, IsolationForest anomaly detection, file safety classification, and prioritized recommendations.
6. **Semantic Duplicate Finder** -- FAISS + SentenceTransformers + CLIP for conceptual duplicate detection by file name/content similarity.
7. **Storage Forecasting** -- PyTorch LSTM model for storage growth prediction.
8. **Digital Twin** -- Real-time system state tracking with behavioral "calmness" scoring.
9. **Storage Relocation** -- NTFS junction-based cache relocation to secondary drives with rollback.
10. **Time Machine** -- Historical storage growth analysis and charting.
11. **Autonomous Planner** -- Multi-step optimization plan generation with user approval workflow.
12. **Health Checks** -- Embedded SFC/DISM system integrity routines.

## Project Structure

```
AI-Storage-Optimizer/
  main.py                  # Entry point (admin elevation, Qt app init)
  requirements.txt         # Python dependencies
  pyproject.toml           # Project metadata
  StorageOptimizer.spec    # PyInstaller build config
  setup.iss                # Inno Setup Windows installer
  core/                    # Backend engine
    scanner.py             #   100+ target safe cache scanner
    cleaner.py             #   Multi-safety cleaner + RAM cleaner
    copilot.py             #   Conversational AI engine
    copilot_brain.py       #   Self-improving knowledge engine
    copilot_memory.py      #   SQLite persistent memory
    ml_models.py           #   RandomForest + IsolationForest models
    ai_advisor.py          #   ML recommendation orchestrator
    lstm_predictor.py      #   PyTorch LSTM time-series forecaster
    semantic_search.py     #   FAISS + SentenceTransformers search
    slm_processor.py       #   Flan-T5-Small NLP processor
    planner.py             #   Autonomous optimization planner
    relocator.py           #   NTFS junction cache relocator
    deep_scanner.py        #   Large file + duplicate detector
    dev_analyzer.py        #   Dev environment analyzer
    digital_twin.py        #   System state tracker
    time_machine.py        #   Historical storage analysis
    db_tracker.py          #   SQLite telemetry tracker
    security_scanner.py    #   Startup anomaly detector
    cloud_intelligence.py  #   VirusTotal file reputation
    health.py              #   SFC/DISM wrappers
    gpu_utils.py           #   CUDA device management
    app_settings.py        #   JSON settings persistence
    updater.py             #   OTA GitHub updater
    version.py             #   Version constants
  gui/                     # PySide6 frontend (Apple design system)
    fluent_app.py          #   MainWindow + QThread workers
    apple_theme.py         #   Dark/light theme manager
    apple_widgets.py       #   Custom widget library
    apple_icons.py         #   Segoe Fluent Icons renderer
    views/                 #   Interface pages
      dashboard_interface.py
      cleanup_interface.py
      chat_interface.py
      settings_interface.py
      advisor_interface.py
      timeline_interface.py
      relocation_interface.py
      planner_interface.py
      health_interface.py
    common/                #   Shared widgets
      terminal_widget.py
  utils/                   # Utilities
    logger.py              #   File + console logging
  tests/                   # Test scripts
  scripts/                 # Migration/update scripts
```

## Technical Requirements

- **Python**: 3.10+
- **OS**: Windows 10/11 (requires NTFS, WinAPI)
- **Administrator Privileges**: Required for SFC, DISM, RAM cleaning, and Windows temp modifications
- **GPU (Optional)**: CUDA-capable GPU for accelerated ML inference

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/newone-prog/AI-storage-optimizer.git
   cd AI-storage-optimizer
   ```

2. Create a virtual environment (recommended):
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Run the application:
   ```bash
   python main.py
   ```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Language | Python 3.13 |
| GUI | PySide6 with custom Apple-inspired design system |
| ML/AI | PyTorch (LSTM), scikit-learn (RandomForest, IsolationForest), SentenceTransformers, CLIP, FAISS, Flan-T5-Small |
| Charts | pyqtgraph + NumPy |
| Storage | SQLite, JSON |
| Build | PyInstaller, Inno Setup |
| System | psutil, ctypes/WinAPI, Send2Trash |

## Safety Architecture

- **Error Boundaries**: Nested exception handling with file-based rolling log captures.
- **Data Safeguard**: Hardcoded safe path allowlist only -- never recursively deletes profiles or system directories.
- **Critical Extension Guard**: Blocks deletion of `.exe`, `.dll`, `.sys`, and other critical file types.
- **Age Gating**: Only targets files older than 72 hours by default.
- **Restore Points**: Automatic restore point creation before destructive operations.

## License

MIT License - see [LICENSE](LICENSE) for details.

*Note: For maximum effectiveness, running as Administrator is critical for system-level cleanup operations.*
