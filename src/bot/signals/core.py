import numpy as np
import pandas as pd
from collections import deque
import logging
from bot.config import get_config

logger = logging.getLogger(__name__)

class SignalEngine:
    def __init__(self):
        self.config = get_config()
        self.weights = self.config.get("signals.weights")
        self.decay = self.config.get("signals.decay", 0.9)
        
        # State buffers
        self.prices = deque(maxlen=100) # Recent mid prices
        self.volumes = deque(maxlen=100) # Recent trade volumes
        
        # VPIN buffers (simplified time-based bars for simulation)
        self.vpin_bucket_size = self.config.get("signals.window_sizes.vpin", 60)
        self.volume_buckets = deque(maxlen=20) # Store (volume_buy, volume_sell) per bucket

    def compute_ibook(self, bids, asks, depth=10):
        """
        Calculate Order Book Imbalance (I_book).
        I = (V_bid - V_ask) / (V_bid + V_ask)
        Weighted by depth/distance from mid.
        """
        if not bids or not asks:
            return 0.0

        bids = bids[:depth]
        asks = asks[:depth]
        
        # Convert to arrays for faster calc if needed, or simple loop
        # bids format: [[price, volume], ...]
        
        w_bids = 0.0
        w_asks = 0.0
        total_metrics = 0.0
        
        # Mid price for distance weighting
        best_bid = float(bids[0]['price'])
        best_ask = float(asks[0]['price'])
        mid = (best_bid + best_ask) / 2
        
        # Exponential decay weights based on level index
        # w_i = decay^i
        
        for i, b in enumerate(bids):
            price = float(b['price'])
            vol = float(b['volume'])
            weight = (self.decay ** i)
            # Distance penalty could be added: * (1 / (mid - price))
            w_bids += vol * weight
            
        for i, a in enumerate(asks):
            price = float(a['price'])
            vol = float(a['volume'])
            weight = (self.decay ** i)
            w_asks += vol * weight
            
        if (w_bids + w_asks) == 0:
            return 0.0
            
        ibook = (w_bids - w_asks) / (w_bids + w_asks)
        return float(ibook)

    def compute_microprice(self, bids, asks):
        """
        Calculate Microprice.
        Mp = (V_b * P_a + V_a * P_b) / (V_b + V_a)
        Using top of book volumes.
        """
        if not bids or not asks:
            return 0.0
            
        best_bid_p = float(bids[0]['price'])
        best_bid_v = float(bids[0]['volume'])
        best_ask_p = float(asks[0]['price'])
        best_ask_v = float(asks[0]['volume'])
        
        divisor = best_bid_v + best_ask_v
        if divisor == 0:
            return (best_bid_p + best_ask_p) / 2
            
        mp = (best_bid_v * best_ask_p + best_ask_v * best_bid_p) / divisor
        return mp

    def compute_itrade(self, recent_trades):
        """
        Trade Imbalance (I_trade).
        Based on recent buy vs sell volume.
        """
        if not recent_trades:
            return 0.0
            
        buy_vol = sum(float(t['volume']) for t in recent_trades if t['side'] == 'buy')
        sell_vol = sum(float(t['volume']) for t in recent_trades if t['side'] == 'sell')
        
        if (buy_vol + sell_vol) == 0:
            return 0.0
            
        itrade = (buy_vol - sell_vol) / (buy_vol + sell_vol)
        return float(itrade)

    def calculate_signals(self, book_snapshot, recent_trades):
        """
        Compute composite signal S.
        S = tanh(w1 * I_book + w2 * I_trade + w3 * Microprice_Score)
        """
        bids = book_snapshot.get('bids', [])
        asks = book_snapshot.get('asks', [])
        
        i_book = self.compute_ibook(bids, asks)
        i_trade = self.compute_itrade(recent_trades)
        
        # Microprice score: (Microprice - Mid) / Spread
        mp = self.compute_microprice(bids, asks)
        best_bid = float(bids[0]['price']) if bids else 0
        best_ask = float(asks[0]['price']) if asks else 0
        mid = (best_bid + best_ask) / 2
        spread = best_ask - best_bid
        
        mp_score = 0.0
        if spread > 0:
            mp_score = (mp - mid) / (spread / 2) # Normalized to [-1, 1] approx
            
        # Composite S
        w1 = self.weights.get('i_book', 0.4)
        w2 = self.weights.get('i_trade', 0.3)
        w3 = self.weights.get('microprice', 0.3)
        
        raw_s = (w1 * i_book) + (w2 * i_trade) + (w3 * mp_score)
        s_score = np.tanh(raw_s * 3) # Scaling factor to push towards -1/1
        
        return {
            's_score': s_score,
            'i_book': i_book,
            'i_trade': i_trade,
            'mp_score': mp_score,
            'mid_price': mid,
            'spread': spread
        }
