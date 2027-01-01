"""The Hong Kong market bar above a person's cases."""
from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from .deps import CurrentOwner

router = APIRouter(prefix="/api/market", tags=["market"])


class MarketShare(BaseModel):
    code: str  # Such as 0700
    name: str
    sector: Literal["technology", "finance", "other"]
    day: date  # Of this closing price
    price: str
    currency: str
    change: float | None = Field(description="In percent, against the trading day before. Null if that day isn't known")
    history: list[float]  # Closing prices of the last weeks, oldest first


class MarketBoard(BaseModel):
    """The ten largest shares of the Hang Seng Index, largest first. Closing prices, not prices of this minute."""
    shares: list[MarketShare]  # Empty: leave the bar out
    day: date | None
    updating: bool  # A newer day is being fetched. Ask again in some seconds


@router.get("")
def market_board(owner: CurrentOwner, request: Request) -> MarketBoard:
    return MarketBoard(**request.app.state.board.view())
