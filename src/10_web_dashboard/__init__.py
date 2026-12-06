"""Module 10: Lakehouse Data & Model Gateway powering the FastAPI service."""

from .data_gateway import PlatformDataGateway, get_gateway

__all__ = ["PlatformDataGateway", "get_gateway"]
