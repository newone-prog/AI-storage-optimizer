import sys
import gc
from utils.logger import get_logger

logger = get_logger("GPUUtils")

class GPUManager:
    """Manages VRAM and PyTorch device placement for zero-trust stability."""
    
    def __init__(self):
        self.device = "cpu"
        self.device_name = "CPU"
        self.has_gpu = False
        
        try:
            import torch
            if torch.cuda.is_available():
                self.device = "cuda"
                self.device_name = torch.cuda.get_device_name(0)
                self.has_gpu = True
                logger.info(f"GPU Acceleration Enabled via CUDA: {self.device_name}")
            else:
                logger.info("CUDA not available. Falling back to CPU for Deep Learning.")
        except Exception as e:
            logger.warning(f"PyTorch engine disabled (DLL/Import missing). ML simulation will be used. Error: {e}")
            pass
            
    def get_device(self) -> str:
        return self.device
        
    def free_vram(self):
        """Forces PyTorch to release unoccupied cached VRAM back to the OS."""
        if self.has_gpu:
            try:
                import torch
                gc.collect()
                torch.cuda.empty_cache()
                logger.debug("VRAM Cache Cleared.")
            except:
                pass

# Singleton instance
gpu_manager = GPUManager()
