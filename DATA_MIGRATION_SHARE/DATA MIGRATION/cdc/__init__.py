"""
Change Data Capture (CDC) Package (R2).
Provides high-watermark state tracking, delta extraction, and incremental synchronization.
"""
from .watermark_store import WatermarkStore
from .delta_extractor import DeltaExtractor
from .delta_applier import DeltaApplier
from .cdc_engine import CDCEngine

__all__ = [
    "WatermarkStore",
    "DeltaExtractor",
    "DeltaApplier",
    "CDCEngine",
]
