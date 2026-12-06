"""M2 validation public Python facade. Other modules import only this file."""

from app.contracts.canonical import MarketDataSource
from app.modules.m2_validation.domain.immutability import ImmutabilityError

__all__ = ["ImmutabilityError", "MarketDataSource"]
