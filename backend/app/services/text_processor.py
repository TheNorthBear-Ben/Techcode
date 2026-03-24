"""
Beemint.ai — Text Processor (chunking and preprocessing)
"""
from app.utils.file_parser import chunk_text
from app.config import Config


def process_text(text: str) -> list:
    """Chunk text using configured settings."""
    return chunk_text(text, Config.CHUNK_SIZE, Config.CHUNK_OVERLAP)


def preprocess(text: str) -> str:
    """Clean and normalize text."""
    import re
    text = re.sub(r'\s+', ' ', text)
    text = text.strip()
    return text
