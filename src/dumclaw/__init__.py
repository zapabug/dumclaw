"""
Dumclaw v2 - Main Package
"""

__version__ = "2.0.0"
__author__ = "Dumclaw Team"

from dumclaw.config import Config
from dumclaw.runtime.agent import DumclawAgent

__all__ = ["Config", "DumclawAgent", "__version__"]
