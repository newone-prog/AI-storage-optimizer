import os
import numpy as np
from core.gpu_utils import gpu_manager
from utils.logger import get_logger
from PIL import Image

logger = get_logger("SemanticSearch")

class SemanticSearchEngine:
    """Uses FAISS and SentenceTransformers/CLIP to find duplicated content conceptually."""
    
    def __init__(self):
        self.device = gpu_manager.get_device()
        self.text_model = None
        self.image_model = None
        self.processor = None
        self.index = None
        self.file_map = {} # Maps FAISS ID back to file path
        
        # Lazy load flag
        self.models_loaded = False

    def _lazy_load_models(self):
        """Heavy dependencies are only pulled into VRAM when actually needed."""
        if self.models_loaded: return
        
        try:
            from sentence_transformers import SentenceTransformer
            from transformers import CLIPProcessor, CLIPModel
            import faiss
            
            logger.info(f"Loading Semantic Models into {self.device.upper()}...")
            # Lightweight semantic model for documents
            self.text_model = SentenceTransformer('all-MiniLM-L6-v2', device=self.device)
            
            # CLIP for Image embeddings (cats vs different cats)
            self.image_model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32").to(self.device)
            self.processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
            
            # Initialize L2 FAISS Index (Dim 384 for MiniLM, 512 for CLIP)
            # We'll stick to text documents for the primary search example due to VRAM limits
            self.index = faiss.IndexFlatL2(384)
            self.models_loaded = True
            logger.info("Semantic Models Loaded Successfully.")
        except ImportError as e:
            logger.error(f"Failed to load DL engines. Ensure torch, transformers, and faiss are installed. {e}")
            raise

    def build_text_index(self, directory: str):
        """Embedded all text files (.txt, .md, .py) in a target directory."""
        if not self.models_loaded: self._lazy_load_models()
        
        texts = []
        paths = []
        
        for root, _, files in os.walk(directory):
            for f in files:
                if f.endswith(('.txt', '.md', '.log')):
                    fp = os.path.join(root, f)
                    try:
                        with open(fp, 'r', encoding='utf-8') as file:
                            content = file.read(1000) # Only embed first 1000 chars to avoid memory explosion
                            if len(content) > 50:
                                texts.append(content)
                                paths.append(fp)
                    except:
                        pass
        
        if not texts:
            logger.info("No text files found to index.")
            return

        logger.info(f"Embedding {len(texts)} documents into FAISS vector space...")
        embeddings = self.text_model.encode(texts, convert_to_numpy=True)
        
        self.index.add(embeddings)
        for i, p in enumerate(paths):
            self.file_map[i] = p
            
        logger.info("FAISS Index constructed.")

    def find_conceptual_duplicates(self, threshold=0.1) -> list:
        """Searches FAISS for vectors that are extremely close to one another."""
        if not self.index or self.index.ntotal < 2: return []
        
        duplicates = []
        seen = set()
        
        # Reconstruct all vectors and search against themselves (brute force L2)
        # Using IndexFlatL2, distance 0 is identical.
        for i in range(self.index.ntotal):
            if i in seen: continue
            
            # Reconstruct vector 'i'
            vec = self.index.reconstruct(i)
            vec = np.expand_dims(vec, axis=0) # shape (1, 384)
            
            # Search top 5 closest
            distances, indices = self.index.search(vec, 5)
            
            cluster = []
            for j in range(1, 5): # skip [0] which is self
                if distances[0][j] < threshold and indices[0][j] != -1:
                    match_id = indices[0][j]
                    cluster.append(self.file_map[match_id])
                    seen.add(match_id)
            
            if cluster:
                cluster.append(self.file_map[i]) # add original
                duplicates.append(cluster)
                seen.add(i)
                
        # Free VRAM when done
        gpu_manager.free_vram()
        return duplicates
