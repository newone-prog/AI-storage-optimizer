"""
Core backend engine for AI Storage Optimizer.

Modules:
    scanner         - StorageScanner: 100+ safe cache/temp targets
    cleaner         - StorageCleaner, RAMCleaner, RestorePointManager
    copilot         - AICopilot: conversational AI engine
    copilot_brain   - CopilotBrain: self-improving knowledge engine
    copilot_memory  - CopilotMemory: SQLite-backed persistent memory
    ml_models       - StoragePredictor, FileSafetyClassifier, StorageAnomalyDetector
    ai_advisor      - StorageAIAdvisor: orchestrates ML models
    lstm_predictor  - TimeSeriesPredictor: PyTorch LSTM forecasting
    semantic_search - SemanticSearchEngine: FAISS + SentenceTransformers
    slm_processor   - SLMProcessor: Flan-T5-Small NLP
    planner         - AutonomousOptimizationPlanner
    relocator       - StorageRelocator: NTFS junction relocation
    deep_scanner    - DeepScanner: large file + duplicate detection
    dev_analyzer    - DevEnvironmentAnalyzer
    digital_twin    - PCStateTwin: system state tracking
    time_machine    - StorageTimeMachine: historical analysis
    db_tracker      - StorageTelemetryDB: SQLite telemetry
    security_scanner- SecurityScanner: startup anomaly detection
    cloud_intelligence - CloudIntelligence: VirusTotal lookup
    health          - SystemHealth: SFC/DISM wrappers
    gpu_utils       - GPUManager: CUDA device management
    app_settings    - JSON-persisted application settings
    updater         - OTA updater via GitHub API
    version         - APP_VERSION, APP_NAME, GITHUB_REPO
"""
