import logging
import sys

logging.basicConfig(level=logging.DEBUG, stream=sys.stdout)

from core.slm_processor import SLMProcessor
print("Creating SLMProcessor...")
slm = SLMProcessor()
print("Generating explanation...")
res = slm.generate_explanation("Test Anomaly", "C:\test", 1.5)
print("Result:", res)
