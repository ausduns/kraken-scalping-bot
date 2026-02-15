import pytest
import numpy as np
from bot.signals.core import SignalEngine

@pytest.fixture
def signal_engine():
    return SignalEngine()

def test_ibook(signal_engine):
    bids = [{"price": 100, "volume": 1}, {"price": 99, "volume": 1}]
    asks = [{"price": 101, "volume": 1}, {"price": 102, "volume": 1}]
    val = signal_engine.compute_ibook(bids, asks)
    assert -1 <= val <= 1
    assert val == 0.0 # Symmetric

    bids_heavy = [{"price": 100, "volume": 10}]
    asks_light = [{"price": 101, "volume": 1}]
    val = signal_engine.compute_ibook(bids_heavy, asks_light)
    assert val > 0 # Positive imbalance

def test_microprice(signal_engine):
    bids = [{"price": 100, "volume": 10}]
    asks = [{"price": 101, "volume": 1}]
    mp = signal_engine.compute_microprice(bids, asks)
    # Price should be closer to ask (since bid volume is high, pushing price up? No, high bid vol means buying pressure, mp calc puts it higher)
    # Mp = (10*101 + 1*100) / 11 = (1010 + 100)/11 = 1110/11 = 100.909
    assert 100 < mp < 101
    assert mp > 100.5

def test_signals_composite(signal_engine):
    bids = [{"price": 100, "volume": 10}]
    asks = [{"price": 101, "volume": 1}]
    trades = [{"price": 100.5, "volume": 5, "side": "buy"}]
    
    res = signal_engine.calculate_signals(
        {"bids": bids, "asks": asks},
        trades
    )
    assert "s_score" in res
    assert -1 <= res["s_score"] <= 1
