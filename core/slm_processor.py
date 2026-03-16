import os
import gc

try:
    import torch

    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False

from core.gpu_utils import gpu_manager
from utils.logger import get_logger

logger = get_logger("SLMProcessor")


class SLMProcessor:
    """Provides natural language explanations for storage anomalies using a local Small Language Model."""

    def __init__(self):
        self.device = "cuda:0" if (TORCH_AVAILABLE and gpu_manager.has_gpu) else "cpu"
        self.model = None
        self.tokenizer = None
        self.is_loaded = False

    def _load_model(self):
        if self.is_loaded:
            return
        logger.info("Initializing Local SLM Engine (Flan-T5-Small) for reasoning...")
        try:
            from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

            # We use a very tiny model (~308MB) to prevent OOM and massive downloads,
            # while still proving out the concept of neural text generation for the user.
            # NOTE: The "text2text-generation" pipeline was removed in transformers v5.x,
            # so we load the seq2seq model directly.
            model_name = "google/flan-t5-small"
            self.tokenizer = AutoTokenizer.from_pretrained(model_name)
            if "cuda" in self.device:
                try:
                    self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name, device_map="balanced")
                except ValueError:
                    self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name).to(self.device)
            else:
                self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name).to(self.device)
            self.is_loaded = True
            logger.info("SLM Engine loaded and ready.")
        except ImportError:
            logger.warning("transformers package not available for SLM.")
            self.is_loaded = False
        except Exception as e:
            logger.error(f"Failed to load SLM: {e}")
            self.is_loaded = False

    def generate_explanation(
        self, anomaly_type: str, item_path: str, size_gb: float
    ) -> str:
        """Translates technical storage telemetry into human-readable advice."""
        if not TORCH_AVAILABLE:
            return f"These {anomaly_type} files are consuming {size_gb:.2f} GB at {os.path.basename(item_path)}. Safely removable."

        if not self.is_loaded:
            try:
                self._load_model()
            except Exception:
                pass

        # If the local model refuses to load (no RAM, bad install), fallback to strong template heuristic
        if not self.is_loaded or not self.model:
            return f"These {anomaly_type} files are consuming {size_gb:.2f} GB at {os.path.basename(item_path)}. Safely removable."

        prompt = f"Briefly explain why it is safe for a Windows user to delete {size_gb:.2f} GB of {anomaly_type} files located at {os.path.basename(item_path)}."

        try:
            inputs = self.tokenizer(prompt, return_tensors="pt").to(self.device)
            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs, max_new_tokens=60, do_sample=True, temperature=0.7
                )
            response = self.tokenizer.decode(
                outputs[0], skip_special_tokens=True
            ).strip()

            # Formatting and fallback check
            if len(response) < 15:
                response = f"Deleting these {anomaly_type} files ({size_gb:.2f} GB) will safely free up space."

            # Capitalize first letter
            return response[0].upper() + response[1:]
        except Exception as e:
            logger.error(f"SLM text generation failed: {e}")
            return f"These {anomaly_type} files are consuming {size_gb:.2f} GB at {os.path.basename(item_path)}. Safe to erase."

    def release_model(self):
        del self.model
        del self.tokenizer
        self.model = None
        self.tokenizer = None
        self.is_loaded = False
        gc.collect()
        gpu_manager.free_vram()
