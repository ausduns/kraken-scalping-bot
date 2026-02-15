import asyncio
import json
import logging
from typing import Dict, List, Optional, Callable
import websockets
from bot.config import get_config

logger = logging.getLogger(__name__)

class KrakenWSClient:
    def __init__(self):
        self.config = get_config()
        self.pairs = self.config.get("trading.pairs", ["BTC/USD", "ETH/USD"])
        self.uri = "wss://ws.kraken.com/v2"
        self.websocket = None
        self.running = False
        self.callbacks: List[Callable] = []
        
        # Local storage
        self.books: Dict[str, Dict] = {}  # symbol -> {bids: [], asks: []}
        self.trades: Dict[str, List] = {} # symbol -> [trades]

    def add_callback(self, callback: Callable):
        """Register a callback to be called on new messages."""
        self.callbacks.append(callback)

    async def connect(self):
        """Establish WebSocket connection."""
        try:
            self.websocket = await websockets.connect(self.uri)
            logger.info(f"Connected to {self.uri}")
            await self.subscribe()
            self.running = True
            asyncio.create_task(self._listen())
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            raise

    async def subscribe(self):
        """Subscribe to book and trade channels."""
        if not self.websocket:
            return

        # Subscribe to book
        subscribe_msg_book = {
            "method": "subscribe",
            "params": {
                "channel": "book",
                "symbol": self.pairs,
                "depth": 10
            }
        }
        await self.websocket.send(json.dumps(subscribe_msg_book))
        logger.info(f"Subscribed to book for {self.pairs}")

        # Subscribe to trades
        subscribe_msg_trade = {
            "method": "subscribe",
            "params": {
                "channel": "trade",
                "symbol": self.pairs
            }
        }
        await self.websocket.send(json.dumps(subscribe_msg_trade))
        logger.info(f"Subscribed to trades for {self.pairs}")

    async def _listen(self):
        """Listen for messages."""
        while self.running:
            try:
                msg = await self.websocket.recv()
                data = json.loads(msg)
                
                # Handle heartbeats and system messages
                if data.get("channel") == "heartbeat":
                    continue
                if data.get("channel") == "status":
                    continue
                
                self._process_message(data)
                
                # Notify callbacks
                for cb in self.callbacks:
                    if asyncio.iscoroutinefunction(cb):
                        await cb(data)
                    else:
                        cb(data)
                        
            except websockets.exceptions.ConnectionClosed:
                logger.warning("Connection closed, reconnecting...")
                self.running = False
                await asyncio.sleep(1)
                await self.connect()
                break
            except Exception as e:
                logger.error(f"Error in listen loop: {e}")
                await asyncio.sleep(1)

    def _process_message(self, data):
        """Update local book and trade storage."""
        channel = data.get("channel")
        type_ = data.get("type")
        
        if channel == "book":
            # Kraken v2 book payload handling
            # Assuming 'snapshot' or 'update'
            # For this simple bot, we might just store the latest snapshot if provided,
            # or apply updates. v2 book updates can be complex.
            # For depth=10, let's assume we get snapshots or easy updates.
            # Simplified for now: just store data if it looks like a snapshot/data
            if "data" in data:
                 for item in data["data"]:
                    symbol = item.get("symbol")
                    if symbol:
                        self.books[symbol] = {
                            "bids": item.get("bids", []),
                            "asks": item.get("asks", [])
                        }

        elif channel == "trade":
            if "data" in data:
                for item in data["data"]:
                    symbol = item.get("symbol")
                    if symbol:
                        if symbol not in self.trades:
                            self.trades[symbol] = []
                        # Append new trades
                        self.trades[symbol].extend(item.get("trades", []))
                        # Keep buffer size manageable (e.g., last 1000)
                        self.trades[symbol] = self.trades[symbol][-1000:]

    async def close(self):
        self.running = False
        if self.websocket:
            await self.websocket.close()

    def get_latest_book(self, symbol):
        return self.books.get(symbol, {"bids": [], "asks": []})

    def get_recent_trades(self, symbol):
        return self.trades.get(symbol, [])
