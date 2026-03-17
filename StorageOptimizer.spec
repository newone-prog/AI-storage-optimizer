# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for AI Storage Optimizer
Builds a single-folder release with all dependencies bundled.
"""

import sys
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# ── Collect data files for key packages ────────────────────────────────
datas = []
datas += collect_data_files('PySide6', include_py_files=False)
datas += collect_data_files('qfluentwidgets', include_py_files=False)
datas += collect_data_files('pyqtgraph', include_py_files=False)
datas += collect_data_files('sentence_transformers', include_py_files=True)
datas += collect_data_files('transformers', include_py_files=True)
datas += collect_data_files('tokenizers', include_py_files=False)

# ── Hidden imports that PyInstaller can't auto-detect ──────────────────
hiddenimports = [
    # PySide6 core
    'PySide6.QtCore',
    'PySide6.QtGui',
    'PySide6.QtWidgets',
    'PySide6.QtSvg',
    'PySide6.QtNetwork',

    # Third-party
    'psutil',
    'send2trash',
    'xxhash',
    'numpy',
    'pyqtgraph',
    'PIL',
    'PIL.Image',
    'sklearn',
    'sklearn.ensemble',
    'sklearn.ensemble._iforest',
    'sklearn.utils._typedefs',
    'sklearn.neighbors._typedefs',
    'faiss',
    'torch',
    'transformers',
    'sentence_transformers',
    'tokenizers',
    'requests',
    'win32com',
    'win32com.client',
    'packaging',
    'packaging.version',

    # qfluentwidgets
    'qfluentwidgets',
    'qfluentwidgets.window',
    'qfluentwidgets.common',

    # Local project modules
    'core',
    'core.scanner',
    'core.cleaner',
    'core.health',
    'core.relocator',
    'core.ai_advisor',
    'core.deep_scanner',
    'core.security_scanner',
    'core.dev_analyzer',
    'core.db_tracker',
    'core.semantic_search',
    'core.digital_twin',
    'core.planner',
    'core.copilot',
    'core.copilot_memory',
    'core.copilot_brain',
    'core.ml_models',
    'core.lstm_predictor',
    'core.gpu_utils',
    'core.slm_processor',
    'core.cloud_intelligence',
    'core.time_machine',
    'core.app_settings',
    'core.dev_mode',
    'core.version',
    'core.updater',
    'gui',
    'gui.fluent_app',
    'gui.apple_theme',
    'gui.apple_widgets',
    'gui.apple_icons',
    'gui.common.terminal_widget',
    'gui.views.dashboard_interface',
    'gui.views.cleanup_interface',
    'gui.views.health_interface',
    'gui.views.relocation_interface',
    'gui.views.advisor_interface',
    'gui.views.timeline_interface',
    'gui.views.planner_interface',
    'gui.views.chat_interface',
    'gui.views.settings_interface',
    'utils',
    'utils.logger',
]

# Collect sklearn submodules, excluding tests and datasets (saves ~310 modules)
hiddenimports += [
    m for m in collect_submodules('sklearn')
    if '.tests' not in m and '.test_' not in m and '.datasets' not in m
]

a = Analysis(
    ['main.py'],
    pathex=['.'],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter',
        'customtkinter',
        'matplotlib',
        'IPython',
        'notebook',
        'pytest',
        'sphinx',
        'docutils',
        'unittest',
        'setuptools',
        'distutils',
        'pip',
        'dask',
        'pandas',
        'scipy.io',
        'scipy.signal',
        'scipy.integrate',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=True,       # Extract .pyc as individual files so OTA can update them
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='AIStorageOptimizer',
    icon='icon.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,          # No console window — GUI app
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    uac_admin=True,         # Request admin elevation on launch
    manifest=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='AIStorageOptimizer',
)
