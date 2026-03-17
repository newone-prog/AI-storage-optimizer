import re
with open("core/copilot.py", "r", encoding="utf-8") as f:
    code = f.read()

# Make the device map slightly more robust
old_code = """            if self.device == "cuda":
                self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name, device_map="balanced")
            else:
                self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name)"""
new_code = """            if self.device == "cuda":
                try:
                    self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name, device_map="balanced")
                except ValueError:
                    # Fallback if accelerate is missing
                    self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name).to(self.device)
            else:
                self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name)"""
code = code.replace(old_code, new_code)

with open("core/copilot.py", "w", encoding="utf-8") as f:
    f.write(code)
