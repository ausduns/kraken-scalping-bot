import pytest
from bot.execution.sim import SimExecution

@pytest.fixture
def sim():
    return SimExecution()

def test_execution_buy(sim):
    initial = sim.balance
    book = {"asks": [{"price": 100.0, "volume": 1.0}], "bids": []}
    
    sim.execute_order("BTC/USD", "buy", 0.1, book)
    
    # Cost roughly 10.0 + fee
    assert sim.balance < initial - 10.0
    assert sim.get_position("BTC/USD") == 0.1

def test_execution_sell(sim):
    sim.positions["BTC/USD"] = 0.5
    initial = sim.balance
    book = {"bids": [{"price": 100.0, "volume": 1.0}], "asks": []}
    
    sim.execute_order("BTC/USD", "sell", 0.1, book)
    
    assert sim.balance > initial # Received cash
    assert sim.get_position("BTC/USD") == 0.4

def test_slippage_logic(sim):
    # Shallow book
    book = {"asks": [{"price": 100.0, "volume": 0.01}], "bids": []}
    # Trying to buy 0.1 (10x depth)
    # Slippage should be significant
    
    trade = sim.execute_order("BTC/USD", "buy", 0.1, book)
    assert trade['price'] > 100.0 # Price impact up
