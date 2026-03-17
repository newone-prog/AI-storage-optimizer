import re
with open("core/copilot.py", "r", encoding="utf-8") as f:
    code = f.read()

# 1. Update __init__ to call _init_llm()
init_pattern = r'logger\.info\("AI Copilot v3 initialized \(self-improving reasoning engine\)"\)'
init_replacement = """logger.info("AI Copilot v3 initialized (self-improving reasoning engine)")
        self._init_llm()"""
code = code.replace(init_pattern, init_replacement)

# 2. Add _init_llm() method
llm_method = """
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
                self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name, device_map="balanced")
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
"""

# Insert right before generate_response
api_pattern = r'    # ── Public API ────────────────────────────────────────────────────'
code = code.replace(api_pattern, llm_method + "\n    # ── Public API ────────────────────────────────────────────────────")

# 3. Use it in fallback
fallback_pattern = r'        # ── Try web search as a smart fallback ────────────────────────'
fallback_replacement = """        # ── Try LLM Generation ───────────────────────────────────────────
        if getattr(self, "llm_available", False):
            llm_text = self._generate_llm_response(query)
            if llm_text and len(llm_text) > 5:
                return CopilotResponse(
                    text=f"[AI Generated] {llm_text}",
                    suggestions=["Scan my storage", "Help menu"]
                )

        # ── Try web search as a smart fallback ────────────────────────"""
code = code.replace(fallback_pattern, fallback_replacement)

with open("core/copilot.py", "w", encoding="utf-8") as f:
    f.write(code)
