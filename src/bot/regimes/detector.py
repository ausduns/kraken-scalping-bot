from bot.config import get_config
import numpy as np
import logging

logger = logging.getLogger(__name__)

class RegimeDetector:
    def __init__(self):
        self.config = get_config()
        self.thresholds = self.config.get("regimes.thresholds")
        self.multipliers = self.config.get("regimes.multipliers")
        
        # Thresholds
        self.high_vol = self.thresholds.get("volatility_high", 0.02)
        self.wide_spread = self.thresholds.get("spread_wide", 0.0005)
        self.low_depth = self.thresholds.get("depth_low", 10000.0)

    def classify(self, volatility, avg_spread, avg_depth):
        """
        Classify market regime based on metrics.
        Returns (regime_name, multiplier).
        """
        # Check for STRESS first (e.g. extremest volatility or zero depth)
        if avg_depth < (self.low_depth * 0.5) or volatility > (self.high_vol * 2):
            return "STRESS", self.multipliers.get("stress", 0.0)
            
        # Check for TOXIC (high vol OR very low depth OR wide spread)
        if (volatility > self.high_vol or 
            avg_depth < self.low_depth or 
            avg_spread > self.wide_spread):
            return "TOXIC", self.multipliers.get("toxic", 0.3)
            
        # Check for IDEAL (low vol AND high depth AND tight spread)
        if (volatility < (self.high_vol * 0.5) and 
            avg_depth > (self.low_depth * 1.5) and 
            avg_spread < (self.wide_spread * 0.8)):
            return "IDEAL", self.multipliers.get("ideal", 1.0)
            
        # Default to NORMAL
        return "NORMAL", self.multipliers.get("normal", 0.7)
