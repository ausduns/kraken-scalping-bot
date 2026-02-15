import time
import logging
import uuid
from bot.config import get_config

logger = logging.getLogger(__name__)

class SimExecution:
    def __init__(self):
        self.config = get_config()
        self.initial_capital = self.config.get("simulation.initial_capital", 100.0)
        self.fee_rate = self.config.get("simulation.fee_rate", 0.002)
        self.slippage_factor = self.config.get("simulation.slippage_factor", 0.5)
        self.latency_ms = self.config.get("simulation.latency_ms", 50)
        
        self.balance = self.initial_capital
        self.positions = {} # symbol -> size (positive=long, negative=short)
        self.trades = []
        self.realized_pnl = 0.0
        
    def get_position(self, symbol):
        return self.positions.get(symbol, 0.0)

    def execute_order(self, symbol, side, size, current_book):
        """
        Simulate order execution.
        side: 'buy' or 'sell'
        size: quantity in base currency (e.g., BTC)
        current_book: {'bids': [...], 'asks': [...]}
        """
        # Simulate latency
        # In a real event loop, we might await sleep, but for pure logic test we just calc price.
        
        # Determine price based on book and slippage
        # Buy -> lift Asks
        # Sell -> hit Bids
        
        fills = []
        remaining = size
        avg_price = 0.0
        total_cost = 0.0
        
        if side == 'buy':
            book_side = current_book.get('asks', [])
        else:
            book_side = current_book.get('bids', [])
            
        if not book_side:
            logger.warning(f"No liquidity to {side} {symbol}")
            return None
            
        # Simple slippage model based on top of book price and depth
        # Real sim would walk the book.
        # Here we use the formula: Price = Best +/- (SlippageFactor * Size / BestDepth)
        
        best_price = float(book_side[0]['price'])
        best_vol = float(book_side[0]['volume'])
        
        # Dynamic slippage
        impact = self.slippage_factor * (size / max(best_vol, 0.0001))
        # Cap impact to reasonable % (e.g. 1%)
        impact = min(impact, best_price * 0.01) 
        
        if side == 'buy':
            exec_price = best_price + impact
        else:
            exec_price = best_price - impact
            
        # Fee
        fee = exec_price * size * self.fee_rate
        cost = exec_price * size
        
        # Update Balance and Position
        if side == 'buy':
            self.balance -= (cost + fee) # Spending quote currency
            new_pos = self.get_position(symbol) + size
            self.positions[symbol] = new_pos
        else: # sell
            self.balance += (cost - fee) # Receiving quote currency
            new_pos = self.get_position(symbol) - size
            self.positions[symbol] = new_pos
            
        trade_record = {
            "id": str(uuid.uuid4()),
            "timestamp": time.time(),
            "symbol": symbol,
            "side": side,
            "size": size,
            "price": exec_price,
            "fee": fee,
            "pnl": 0.0 # Calc realized pnl if closing
        }
        
        self.trades.append(trade_record)
        logger.info(f"SIM EXEC: {side.upper()} {size} {symbol} @ {exec_price:.2f} (Fee: {fee:.4f})")
        
        return trade_record

    def get_equity(self, current_prices):
        """
        Calculate Total Equity (Balance + Unrealized PnL of positions).
        current_prices: {symbol: mid_price}
        """
        equity = self.balance
        for symbol, size in self.positions.items():
            if size == 0: continue
            price = current_prices.get(symbol)
            if price:
                position_value = size * price
                # approximate exit fee
                exit_fee = position_value * self.fee_rate
                equity += (position_value - exit_fee)
        return equity
