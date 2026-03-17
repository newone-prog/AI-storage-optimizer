import logging
import sys

logging.basicConfig(level=logging.DEBUG, stream=sys.stdout)
from transformers.utils import logging as hf_logging
hf_logging.set_verbosity_debug()

print("Importing transformers...")
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

print("Loading tokenizer...")
model_name = "google/flan-t5-small"
tokenizer = AutoTokenizer.from_pretrained(model_name)

print("Loading model...")
model = AutoModelForSeq2SeqLM.from_pretrained(model_name)
print("Done")
