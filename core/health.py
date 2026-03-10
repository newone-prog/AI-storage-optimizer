import subprocess
from utils.logger import get_logger

logger = get_logger("HealthCheck")


class SystemHealth:
    @staticmethod
    def run_sfc():
        logger.info("Running SFC (System File Checker)...")
        try:
            cmd = "sfc /scannow"
            # It's a blocking call
            process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, shell=True)
            for line in process.stdout:
                logger.info(line.strip())
            process.wait()
            
            if process.returncode == 0:
                logger.info("SFC completed successfully.")
            else:
                logger.warning(f"SFC completed with code {process.returncode}.")
            return process.returncode
        except Exception as e:
            logger.error(f"SFC failed: {e}")
            return -1

    @staticmethod
    def run_dism():
        logger.info("Running DISM Health Check...")
        try:
            cmd = "DISM /Online /Cleanup-Image /ScanHealth"
            process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, shell=True)
            for line in process.stdout:
                logger.info(line.strip())
            process.wait()
            
            if process.returncode == 0:
                logger.info("DISM ScanHealth completed successfully.")
            else:
                logger.warning(f"DISM finished with code {process.returncode}")
            return process.returncode
        except Exception as e:
            logger.error(f"DISM failed: {e}")
            return -1
