from bot.config import get_config
import logging

logger = logging.getLogger(__name__)

class RiskManager:
    def __init__(self):
        self.config = get_config()
        self.max_dd = self.config.get("risk.max_drawdown", 0.04)
        self.base_risk = self.config.get("risk.position_sizing.base_risk", 0.15)
        self.max_pos_usd = self.config.get("risk.position_sizing.max_position_usd", 50.0)
        
        self.initial_equity = self.config.get("simulation.initial_capital", 100.0)
        self.peak_equity = self.initial_equity
        self.trading_halted = False

    def check_drawdown(self, current_equity):
        """Check if max drawdown is breached."""
        if current_equity > self.peak_equity:
            self.peak_equity = current_equity
            
        dd = (self.peak_equity - current_equity) / self.peak_equity
        if dd > self.max_dd:
            self.trading_halted = True
            logger.critical(f"Max DD breached: {dd*100:.2f}% > {self.max_dd*100:.2f}%")
            return False
            
        return True

    def calculate_size(self, equity, regime_multiplier, price):
        """
        Calculate position size in base currency.
        Size = (Equity * BaseRisk * RegimeMult) / Price
        Capped by MaxPosUSD.
        """
        if self.trading_halted:
            return 0.0
            
        target_usd = equity * self.base_risk * regime_multiplier
        target_usd = min(target_usd, self.max_pos_usd)
        
        if target_usd <= 0:
            return 0.0
            
        size = target_usd / price
        return size

    def check_exit(self, position_side, entry_price, current_price, current_spread):
        """
        Check for SL/TP.
        Returns 'sl', 'tp', or None.
        """
        # Configurable SL/TP
        # TP = 2-3 spreads
        tp_dist = self.config.get("risk.take_profit_spreads", 2.0) * current_spread
        sl_dist = tp_dist / 1.5 # SL 1.5 TP ??? Wait, request said "SL 1.5TP". 
        # Actually request said: "TP2-3spread, SL1.5TP". So SL is 1.5 times the TP distance? Or 1.5 spread?
        # Re-reading: "SL1.5TP" implies SL distance is 1.5 * TP distance. That's a *negative* R:R ratio (Risking 1.5 to make 1).
        # Scalping often has wide stops and tight targets (high winrate). I'll stick to the interpretation.
        
        sl_dist = tp_dist * 1.5
        
        if position_side == 'long':
            pnl = current_price - entry_price
            if pnl >= tp_dist:
                return 'tp'
            if pnl <= -sl_dist:
                return 'sl'
                
        elif position_side == 'short':
            pnl = entry_price - current_price
            if pnl >= tp_dist:
                return 'tp'
            if pnl <= -sl_dist:
                return 'sl'
                
        return None
