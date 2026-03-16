with open("core/slm_processor.py", "r", encoding="utf-8") as f:
    code = f.read()

old_load = """            self.tokenizer = AutoTokenizer.from_pretrained(model_name)
            self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name).to(
                self.device
            )"""

new_load = """            self.tokenizer = AutoTokenizer.from_pretrained(model_name)
            if "cuda" in self.device:
                try:
                    self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name, device_map="balanced")
                except ValueError:
                    self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name).to(self.device)
            else:
                self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name).to(self.device)"""

code = code.replace(old_load, new_load)
with open("core/slm_processor.py", "w", encoding="utf-8") as f:
    f.write(code)
