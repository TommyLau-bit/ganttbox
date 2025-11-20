from __future__ import annotations

from datetime import datetime
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import String, Integer, Float, DateTime
from .db import Base, get_session  # re-export for easy import elsewhere


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    timeframe: Mapped[str] = mapped_column(String(8))
    direction: Mapped[str] = mapped_column(String(8))  # long / short
    bias: Mapped[str] = mapped_column(String(16))  # premium / discount
    zone_type: Mapped[str] = mapped_column(String(16))  # supply / demand / fvg
    zone_low: Mapped[float] = mapped_column(Float)
    zone_high: Mapped[float] = mapped_column(Float)
    tp: Mapped[float] = mapped_column(Float)
    sl: Mapped[float] = mapped_column(Float)
    price: Mapped[float] = mapped_column(Float)
    gantt_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    gantt_mid: Mapped[float | None] = mapped_column(Float, nullable=True)
    gantt_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    rationale: Mapped[str] = mapped_column(String(512))
    # Performance tracking fields
    outcome: Mapped[str | None] = mapped_column(String(16), nullable=True)  # "tp_hit", "sl_hit", "open", "closed"
    outcome_price: Mapped[float | None] = mapped_column(Float, nullable=True)  # Price when outcome occurred
    outcome_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # When outcome occurred
    # Alert management fields
    snoozed_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # When to resume alerting for this zone

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "direction": self.direction,
            "bias": self.bias,
            "zone_type": self.zone_type,
            "zone_low": self.zone_low,
            "zone_high": self.zone_high,
            "tp": self.tp,
            "sl": self.sl,
            "price": self.price,
            "created_at": self.created_at.isoformat(),
            "rationale": self.rationale,
            "equilibrium_box": (
                {
                    "high": self.gantt_high,
                    "mid": self.gantt_mid,
                    "low": self.gantt_low,
                }
                if self.gantt_high is not None and self.gantt_low is not None
                else None
            ),
            "outcome": self.outcome,
            "outcome_price": self.outcome_price,
            "outcome_time": self.outcome_time.isoformat() if self.outcome_time else None,
            "snoozed_until": self.snoozed_until.isoformat() if self.snoozed_until else None,
        }


