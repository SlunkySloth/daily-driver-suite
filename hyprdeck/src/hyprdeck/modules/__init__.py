"""Domain modules for hyprdeck."""

from hyprdeck.modules.display import DisplayManager, DisplayStatus, MonitorInfo
from hyprdeck.modules.doctor import (
    BlockDevice,
    DoctorManager,
    DoctorReport,
    PrinterStatus,
    SystemdFinding,
)
from hyprdeck.modules.recorder import RecorderManager, RecordingFile, RecordingSession
from hyprdeck.modules.storage import (
    BatteryInfo,
    BatteryOverview,
    CacheTarget,
    DiskSummary,
    StorageAndBatteryManager,
)

__all__ = [
    "BatteryInfo",
    "BatteryOverview",
    "BlockDevice",
    "CacheTarget",
    "DiskSummary",
    "DisplayManager",
    "DisplayStatus",
    "DoctorManager",
    "DoctorReport",
    "MonitorInfo",
    "PrinterStatus",
    "RecorderManager",
    "RecordingFile",
    "RecordingSession",
    "StorageAndBatteryManager",
    "SystemdFinding",
]
