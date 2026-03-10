# Windows Storage Optimizer

A secure, defense-in-depth system optimization tool written in Python. Guarantees safety over aggressive cleanup algorithms to ensure system stability.

## Core Features
1. **Safe Cache Cleaner**: Specifically targets `%TEMP%`, `Windows\Temp`, NVIDIA caches, npm/pip caches, Windows Update stray downloads, without touching registry, ProgramData, or core AppData configs.
2. **Restore Point Guarantee**: Employs PowerShell scripts to automatically attempt system restore point creation before making mutations.
3. **Advanced Dry-Run**: Preview mode provides an exact report of files & spaces targetted. 
4. **Health Check Pipeline**: Embedded `sfc /scannow` and `dism` routines.

## Technical Requirements
- Python 3.10+
- OS: Windows 10/11
- Administrator Privileges (Highly recommended for DISM, SFC, and Windows temp modifications)

## Installation Guide
1. Clone or download project.
2. Run `pip install -r requirements.txt` to grab `customtkinter` and `psutil`.
3. Start the application:
   ```bash
   python main.py
   ```

## Development & Safety Architecture
- **Error Boundaries**: Uses nested exception handling with file-based rolling log captures preventing silent crash/deletion vectors.
- **Data Safeguard**: Does not recursively nuke profiles. Hardcoded list of safe paths only.

*Note: For maximum effectiveness and reaching the 10GB threshold, ensuring Administrator mode is critical.*
