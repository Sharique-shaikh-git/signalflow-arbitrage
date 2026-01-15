#!/usr/bin/env python3
"""
SignalFlow Real-Time Crypto Arbitrage Monitor
==============================================
Production-grade arbitrage detection system using order book depth analysis.

This module implements a high-frequency arbitrage monitor that:
- Fetches real-time order book data from multiple exchanges
- Calculates fee-adjusted spread opportunities
- Executes concurrent API calls for minimal latency
- Provides comprehensive logging and error handling

Uses ccxt.async_support with aiohttp.ThreadedResolver to use system DNS.

Author: Senior Quantitative Developer
Version: 2.1.1
License: MIT
"""

from __future__ import annotations

import asyncio
import logging
import os
import socket
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional, Dict, List, Tuple, Any

import aiohttp
import ccxt.async_support as ccxt
from dotenv import load_dotenv

# Force UTF-8 for Windows console
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

# =============================================================================
# Environment Configuration
# =============================================================================
load_dotenv()


# =============================================================================
# Type Definitions & Constants
# =============================================================================
@dataclass(frozen=True)
class ArbitrageConfig:
    """Immutable configuration for the arbitrage bot."""
    symbol: str = "BTC/USDT"
    order_book_depth: int = 5
    trading_fee_pct: Decimal = Decimal("0.1")  # 0.1% per trade
    min_spread_threshold: Decimal = Decimal("0.05")  # Minimum spread % to alert
    poll_interval_ms: int = 2000  # Milliseconds between cycles
    max_retries: int = 3
    retry_delay_ms: int = 1000
    request_timeout: float = 10.0


@dataclass
class OrderBookSnapshot:
    """Represents a point-in-time order book snapshot."""
    exchange: str
    symbol: str
    timestamp: datetime
    best_bid: Decimal
    best_ask: Decimal
    bid_volume: Decimal
    ask_volume: Decimal
    latency_ms: float


@dataclass
class ArbitrageOpportunity:
    """Represents a detected arbitrage opportunity."""
    timestamp: datetime
    buy_exchange: str
    sell_exchange: str
    buy_price: Decimal
    sell_price: Decimal
    gross_spread_pct: Decimal
    net_spread_pct: Decimal
    potential_profit_per_unit: Decimal
    is_profitable: bool


# =============================================================================
# Logging Configuration
# =============================================================================
def configure_logging(log_file: str = "arbitrage.log") -> logging.Logger:
    """
    Configure professional-grade logging with both file and console handlers.
    """
    logger = logging.getLogger("SignalFlow")
    logger.setLevel(logging.DEBUG)
    
    if logger.handlers:
        return logger
    
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    
    # File handler
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger


logger = configure_logging()


# =============================================================================
# Core Arbitrage Bot
# =============================================================================
class CryptoArbitrageBot:
    """
    Production-grade cryptocurrency arbitrage monitoring system using CCXT.
    """
    
    def __init__(self, config: Optional[ArbitrageConfig] = None):
        """Initialize the arbitrage bot."""
        self.config = config or ArbitrageConfig()
        self.exchanges: Dict[str, ccxt.Exchange] = {}
        self.is_running = False
        self._cycle_count = 0
        self._session: Optional[aiohttp.ClientSession] = None
        
    async def _create_session(self) -> aiohttp.ClientSession:
        """
        Create a customized aiohttp session using ThreadedResolver.
        This forces use of system DNS (getaddrinfo) instead of aiodns.
        """
        # Use ThreadedResolver to bypass aiodns and use system DNS
        resolver = aiohttp.ThreadedResolver()
        
        connector = aiohttp.TCPConnector(
            resolver=resolver,
            family=socket.AF_INET, # Force IPv4
            ssl=False,
            limit_per_host=10
        )
        return aiohttp.ClientSession(connector=connector, trust_env=True)

    async def initialize(self) -> None:
        """Initialize exchange connections and validate configuration."""
        logger.info("=" * 70)
        logger.info("SignalFlow Arbitrage Monitor v2.1.1 (CCXT + System DNS)")
        logger.info("=" * 70)
        
        # Create custom session for DNS fix
        self._session = await self._create_session()
        
        common_config = {
            'enableRateLimit': True,
            'session': self._session,  # Inject custom session
            'timeout': self.config.request_timeout * 1000,
            'options': {
                'defaultType': 'spot',
                'adjustForTimeDifference': True,
            }
        }

        # Initialize Bybit
        self.exchanges['bybit'] = ccxt.bybit({
            **common_config,
            'apiKey': os.getenv('BYBIT_API_KEY'),
            'secret': os.getenv('BYBIT_SECRET'),
        })

        # Initialize Bitget
        self.exchanges['bitget'] = ccxt.bitget({
            **common_config,
            'apiKey': os.getenv('BITGET_API_KEY'),
            'secret': os.getenv('BITGET_SECRET'),
            'password': os.getenv('BITGET_PASSPHRASE'),
        })
        
        # Validate connections
        logger.info("Initializing exchanges...")
        init_tasks = []
        for name, exchange in self.exchanges.items():
            init_tasks.append(self._init_exchange(name, exchange))
            
        await asyncio.gather(*init_tasks)
        
        logger.info(f"Trading Pair:       {self.config.symbol}")
        logger.info(f"Order Book Depth:   {self.config.order_book_depth}")
        logger.info(f"Trading Fee:        {self.config.trading_fee_pct}%")
        logger.info(f"Min Spread Alert:   {self.config.min_spread_threshold}%")
        logger.info("=" * 70)

    async def _init_exchange(self, name: str, exchange: ccxt.Exchange) -> None:
        """Load markets for an exchange."""
        try:
            await exchange.load_markets()
            if self.config.symbol not in exchange.symbols:
                 logger.error(f"{name.upper()}: Symbol {self.config.symbol} not found")
            else:
                logger.info(f"{name.upper()}: Connected & Ready")
        except Exception as e:
             logger.error(f"{name.upper()}: Initialization failed: {e}")

    async def shutdown(self) -> None:
        """Gracefully shutdown all exchange connections."""
        logger.info("Shutting down exchange connections...")
        close_tasks = [ex.close() for ex in self.exchanges.values()]
        await asyncio.gather(*close_tasks, return_exceptions=True)
        if self._session:
            await self._session.close()
        logger.info("Shutdown complete")
    
    async def _fetch_book(self, name: str, exchange: ccxt.Exchange) -> Optional[OrderBookSnapshot]:
        """Fetch single order book with error handling."""
        start_time = asyncio.get_event_loop().time()
        
        try:
            # Add implicit retry loop here for robustness? No, relying on higher frequency
            order_book = await exchange.fetch_order_book(
                self.config.symbol, 
                limit=self.config.order_book_depth
            )
            
            latency = (asyncio.get_event_loop().time() - start_time) * 1000
            
            bids = order_book.get('bids', [])
            asks = order_book.get('asks', [])
            
            if not bids or not asks:
                return None
            
            return OrderBookSnapshot(
                exchange=name,
                symbol=self.config.symbol,
                timestamp=datetime.now(timezone.utc),
                best_bid=Decimal(str(bids[0][0])),
                best_ask=Decimal(str(asks[0][0])),
                bid_volume=Decimal(str(bids[0][1])),
                ask_volume=Decimal(str(asks[0][1])),
                latency_ms=latency
            )
            
        except ccxt.NetworkError as e:
            logger.warning(f"{name.upper()} NetworkError: {e}")
        except ccxt.ExchangeNotAvailable as e:
            logger.warning(f"{name.upper()} Unavailable: {e}")
        except Exception as e:
            logger.error(f"{name.upper()} Error: {e}")
            
        return None

    def get_spread(self, book_a: OrderBookSnapshot, book_b: OrderBookSnapshot) -> ArbitrageOpportunity:
        """Calculate fee-adjusted spread."""
        # Check both directions
        # 1. Buy A, Sell B
        spread_ab = book_b.best_bid - book_a.best_ask
        # 2. Buy B, Sell A
        spread_ba = book_a.best_bid - book_b.best_ask
        
        if spread_ab > spread_ba:
            buy_book, sell_book = book_a, book_b
            gross = spread_ab
        else:
            buy_book, sell_book = book_b, book_a
            gross = spread_ba
            
        gross_pct = (gross / buy_book.best_ask) * 100
        total_fee = self.config.trading_fee_pct * 2
        net_pct = gross_pct - total_fee
        
        fee_cost = buy_book.best_ask * (total_fee / 100)
        profit = gross - fee_cost
        
        return ArbitrageOpportunity(
            timestamp=datetime.now(timezone.utc),
            buy_exchange=buy_book.exchange,
            sell_exchange=sell_book.exchange,
            buy_price=buy_book.best_ask,
            sell_price=sell_book.best_bid,
            gross_spread_pct=gross_pct,
            net_spread_pct=net_pct,
            potential_profit_per_unit=profit,
            is_profitable=net_pct > 0
        )

    def _format_log(self, opp: ArbitrageOpportunity) -> str:
        """Format the log message."""
        status = "🟢 PROFITABLE" if opp.is_profitable else "🔴 UNPROFITABLE"
        return (
            f"{status} | "
            f"Buy {opp.buy_exchange.upper()} @ ${opp.buy_price:,.2f} → "
            f"Sell {opp.sell_exchange.upper()} @ ${opp.sell_price:,.2f} | "
            f"Net: {opp.net_spread_pct:.4f}% | "
            f"Profit/BTC: ${opp.potential_profit_per_unit:,.2f}"
        )

    async def run(self) -> None:
        """Main execution loop."""
        await self.initialize()
        self.is_running = True
        
        logger.info("Starting polling loop...")
        
        try:
            while self.is_running:
                start_ts = asyncio.get_event_loop().time()
                
                # Concurrent fetch
                tasks = [
                    self._fetch_book(name, ex) 
                    for name, ex in self.exchanges.items()
                ]
                results = await asyncio.gather(*tasks)
                
                # Filter valid results
                books = [r for r in results if r]
                
                if len(books) >= 2:
                    opp = self.get_spread(books[0], books[1])
                    
                    msg = self._format_log(opp)
                    if opp.net_spread_pct >= self.config.min_spread_threshold:
                        logger.info(f"🚨 ALERT | {msg}")
                    else:
                        logger.info(msg)
                else:
                    logger.warning("Incomplete data - skipping cycle")

                # Timing
                elapsed = (asyncio.get_event_loop().time() - start_ts) * 1000
                sleep_ms = max(0, self.config.poll_interval_ms - elapsed)
                if sleep_ms > 0:
                    await asyncio.sleep(sleep_ms / 1000)
                    
        except KeyboardInterrupt:
            logger.info("Interrupted by user")
        finally:
            self.is_running = False
            await self.shutdown()

    def stop(self) -> None:
        self.is_running = False


async def main() -> None:
    bot = CryptoArbitrageBot()
    try:
        await bot.run()
    except KeyboardInterrupt:
        bot.stop()

if __name__ == "__main__":
    try:
        if sys.platform == 'win32':
             asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
