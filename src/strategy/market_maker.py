
from __future__ import annotations

from src.market.market_data import MarketObservation
from src.strategy.pricing import AdaptivePricingModel, Quote


class AdaptiveMarketMaker:
    """Converts market observations and inventory into two-sided quotes."""

    def __init__(self, pricing_model: AdaptivePricingModel | None = None):
        self.pricing_model = pricing_model or AdaptivePricingModel()
        self.last_quote: Quote | None = None

    def generate_quote(
        self,
        observation: MarketObservation,
        inventory: int,
        best_bid: int | None = None,
        best_ask: int | None = None,
    ) -> Quote:
        if observation.mid_price is None:
            raise ValueError("Cannot quote without a valid market mid-price.")

        quote = self.pricing_model.calculate_quote(
            mid_price=observation.mid_price,
            inventory=inventory,
            volatility=observation.volatility,
            book_imbalance=observation.order_book_imbalance,
            trade_imbalance=observation.trade_imbalance,
            best_bid=best_bid,
            best_ask=best_ask,
        )

        self.last_quote = quote
        return quote
