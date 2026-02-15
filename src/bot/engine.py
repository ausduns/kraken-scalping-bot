import asyncio
import logging
import signal
import pandas as pd
from datetime import datetime
from bot.config import get_config
from bot.data.ws_client import KrakenWSClient
from bot.signals.core import SignalEngine
from bot.regimes.detector import RegimeDetector
from bot.execution.sim import SimExecution
from bot.risk.manager import RiskManager

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("KrakenBot")

class BotEngine:
    def __init__(self):
        self.config = get_config()
        self.ws_client = KrakenWSClient()
        self.signals = SignalEngine()
        self.regimes = RegimeDetector()
        self.execution = SimExecution()
        self.risk = RiskManager()
        
        self.running = False
        self.trade_log = []
        
        # State per pair
        self.pairs = self.config.get("trading.pairs")
        self.latest_updates = {p: 0 for p in self.pairs}

    async def start(self):
        self.running = True
        
        # Setup signals
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(self.stop()))
            
        # Connect WS
        self.ws_client.add_callback(self.on_market_update)
        await self.ws_client.connect()
        
        logger.info("Bot started. Press Ctrl+C to stop.")
        
        # Main loop (could be just waiting, or periodic tasks)
        while self.running:
            await asyncio.sleep(1)
            self.report_status()

    async def stop(self):
        logger.info("Stopping bot...")
        self.running = False
        await self.ws_client.close()
        self.save_logs()
        asyncio.get_running_loop().stop()

    async def on_market_update(self, data):
        # Dispatch updates to processing logic
        # For simplicity, we trigger logic on book updates for now, or throttle it.
        # This function calls the core logic pipeline.
        
        if not self.running: 
            return

        channel = data.get("channel")
        if channel == "book":
            # Identify symbol
            # (Simplified parsing)
            if "data" in data:
                for item in data["data"]:
                    symbol = item.get("symbol")
                    if symbol:
                        await self.process_tick(symbol)

    async def process_tick(self, symbol):
        # 1. Get Data
        book = self.ws_client.get_latest_book(symbol)
        trades = self.ws_client.get_recent_trades(symbol)
        
        if not book['bids'] or not book['asks']:
            return

        # 2. Compute Signals
        sig_data = self.signals.calculate_signals(book, trades)
        s_score = sig_data['s_score']
        mp_score = sig_data['mp_score']
        mid = sig_data['mid_price']
        spread = sig_data['spread']
        
        # 3. Detect Regime
        # Need history for volatility/avg_spread. 
        # For now, use instantaneous or simple buffer in SignalEngine if extended.
        # Simplified: Use current spread and depth. Volatility from signal engine optional.
        # We'll pass dummy volatility 0.01 if not calculated yet.
        regime, multiplier = self.regimes.classify(0.01, spread, 100000) # Placeholder metrics
        
        # 4. Risk / Position Sizing
        equity = self.execution.get_equity({symbol: mid})
        if not self.risk.check_drawdown(equity):
            logger.warning("Trading halted due to Max DD")
            return

        current_pos = self.execution.get_position(symbol)
        
        # 5. Execution Logic
        # Entry Thresholds
        entry_thresh = self.config.get("signals.thresholds.entry", 0.25)
        exit_thresh = self.config.get("signals.thresholds.exit", 0.1)
        
        # Long Entry
        if s_score > entry_thresh and current_pos <= 0:
            # Check if we should flip or open
            # Calc size
            size = self.risk.calculate_size(equity, multiplier, mid)
            if size > 0:
                if current_pos < 0: # Close short first
                    self.execution.execute_order(symbol, 'buy', abs(current_pos), book)
                # Open long
                self.execution.execute_order(symbol, 'buy', size, book)

        # Short Entry
        elif s_score < -entry_thresh and current_pos >= 0:
            size = self.risk.calculate_size(equity, multiplier, mid)
            if size > 0:
                if current_pos > 0: # Close long first
                    self.execution.execute_order(symbol, 'sell', abs(current_pos), book)
                # Open short
                self.execution.execute_order(symbol, 'sell', size, book)
                
        # Exit (take profit / stop loss logic is in RiskManager check_exit, or Signal exit)
        elif abs(s_score) < exit_thresh and current_pos != 0:
             # Signal exit (mean reversion)
             side = 'sell' if current_pos > 0 else 'buy'
             self.execution.execute_order(symbol, side, abs(current_pos), book)
             
        # Check SL/TP (if RiskManager has logic for it)
        # ... logic here ...
        
    def report_status(self):
        # Periodic printing of PnL
        prices = {}
        for p in self.pairs:
             b = self.ws_client.get_latest_book(p)
             if b['bids'] and b['asks']:
                 prices[p] = (float(b['bids'][0]['price']) + float(b['asks'][0]['price'])) / 2
        
        if prices:
            equity = self.execution.get_equity(prices)
            logger.info(f"Equity: ${equity:.2f} | Positions: {self.execution.positions}")

    def save_logs(self):
        df = pd.DataFrame(self.execution.trades)
        if not df.empty:
            df.to_csv("trade_log.csv", index=False)
            logger.info("Saved trade_log.csv")

if __name__ == "__main__":
    bot = BotEngine()
    try:
        asyncio.run(bot.start())
    except KeyboardInterrupt:
        pass
