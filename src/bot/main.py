import asyncio
import logging
from bot.engine import BotEngine

def main():
    logging.basicConfig(level=logging.INFO)
    bot = BotEngine()
    try:
        asyncio.run(bot.start())
    except KeyboardInterrupt:
        print("Interrupted.")

if __name__ == "__main__":
    main()
