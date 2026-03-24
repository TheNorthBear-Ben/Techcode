"""
Beemint.ai — Logging utilities
"""
import logging


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f'beemint.{name}')
