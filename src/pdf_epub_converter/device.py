"""Detect and configure the best available torch compute device."""
from __future__ import annotations

import logging
import os
from enum import Enum

logger = logging.getLogger(__name__)


class DeviceType(str, Enum):
    CUDA = "cuda"
    MPS = "mps"
    CPU = "cpu"


def detect_device() -> DeviceType:
    """Detect the best available torch compute device.

    Priority: CUDA > MPS > CPU.
    Must be called BEFORE importing marker/surya, as they cache the device
    at module load time.
    """
    try:
        import torch

        if torch.cuda.is_available():
            gpu_name = torch.cuda.get_device_name(0)
            vram_gb = torch.cuda.get_device_properties(0).total_mem / (1024**3)
            logger.info("CUDA GPU detected: %s (%.1f GB VRAM)", gpu_name, vram_gb)
            return DeviceType.CUDA

        if torch.backends.mps.is_available():
            logger.info("Apple Metal (MPS) device available")
            return DeviceType.MPS

    except ImportError:
        logger.warning("PyTorch not installed; falling back to CPU")

    logger.info("No GPU device available; using CPU")
    return DeviceType.CPU


def configure_device(device: str | DeviceType | None = None) -> DeviceType:
    """Configure the torch device before marker imports.

    Args:
        device: Explicit device override ("cuda", "mps", "cpu"), or None to auto-detect.

    Returns:
        The active device type.

    This must be called before any marker/surya imports, as they read
    TORCH_DEVICE at module load time.
    """
    if device is not None:
        if isinstance(device, str):
            device = DeviceType(device.lower())
        os.environ["TORCH_DEVICE"] = device.value
        logger.info("Using torch device: %s (explicit)", device.value)
        return device

    detected = detect_device()
    os.environ["TORCH_DEVICE"] = detected.value
    logger.info("Using torch device: %s (auto-detected)", detected.value)
    return detected


def get_device_info() -> dict[str, str]:
    """Return human-readable device info for display."""
    try:
        import torch

        info: dict[str, str] = {"torch_version": torch.__version__}

        if torch.cuda.is_available():
            info["device"] = "cuda"
            info["gpu"] = torch.cuda.get_device_name(0)
            props = torch.cuda.get_device_properties(0)
            info["vram"] = f"{props.total_mem / (1024**3):.1f} GB"
        elif torch.backends.mps.is_available():
            info["device"] = "mps"
            info["gpu"] = "Apple Metal (MPS)"
            info["vram"] = "unified memory"
        else:
            info["device"] = "cpu"
            info["gpu"] = "CPU"
            info["vram"] = "N/A"

        return info
    except ImportError:
        return {"device": "unknown", "gpu": "PyTorch not installed", "vram": "N/A"}
