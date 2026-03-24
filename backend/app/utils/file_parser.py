"""
Beemint.ai — File Parser (PDF, Markdown, TXT)
"""
import os
from typing import List, Optional


class FileParser:
    ALLOWED = {'.pdf', '.md', '.txt', '.markdown'}

    @classmethod
    def extract_text(cls, file_path: str) -> str:
        ext = os.path.splitext(file_path)[1].lower()
        if ext not in cls.ALLOWED:
            raise ValueError(f"Unsupported file type: {ext}")
        if ext == '.pdf':
            return cls._extract_pdf(file_path)
        return cls._extract_text_file(file_path)

    @classmethod
    def _extract_pdf(cls, path: str) -> str:
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(path)
            return '\n'.join(page.get_text() for page in doc)
        except Exception as e:
            raise RuntimeError(f"PDF extraction failed: {e}")

    @classmethod
    def _extract_text_file(cls, path: str) -> str:
        # Try UTF-8 first, then auto-detect encoding
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return f.read()
        except UnicodeDecodeError:
            pass
        try:
            from charset_normalizer import from_path
            result = from_path(path).best()
            if result:
                return str(result)
        except ImportError:
            pass
        try:
            import chardet
            with open(path, 'rb') as f:
                raw = f.read()
            enc = chardet.detect(raw).get('encoding') or 'utf-8'
            return raw.decode(enc, errors='replace')
        except Exception:
            with open(path, 'r', encoding='utf-8', errors='replace') as f:
                return f.read()

    @classmethod
    def extract_multiple(cls, file_paths: List[str]) -> str:
        parts = []
        for fp in file_paths:
            try:
                text = cls.extract_text(fp)
                parts.append(text)
            except Exception as e:
                parts.append(f'[Error reading {fp}: {e}]')
        return '\n\n---\n\n'.join(parts)


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
    """Split text into overlapping chunks at natural boundaries."""
    if len(text) <= chunk_size:
        return [text]

    chunks = []
    start = 0
    endings = {'.', '。', '!', '！', '?', '？', '\n\n'}

    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            # Find natural boundary
            for i in range(end, max(start + chunk_size // 2, start), -1):
                if text[i] in endings:
                    end = i + 1
                    break
        chunks.append(text[start:end].strip())
        start = max(start + 1, end - overlap)

    return [c for c in chunks if c]
