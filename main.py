import asyncio
import logging
import site
import sys

# Harmless on normal machines; lets a root-run VM find user-installed aiogram.
_user_site = site.getusersitepackages()
if _user_site not in sys.path:
    sys.path.insert(0, _user_site)

from app.bot import create_bot, create_dispatcher
from app.config import load_config


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    config = load_config()
    bot = create_bot(config)
    dp = create_dispatcher(config)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
