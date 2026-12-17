"""Roshi: a Zen-master Discord bot for RadioSpiral who replies only in 5-7-5 haiku."""

from __future__ import annotations

import logging
import os
import random
from pathlib import Path

import discord
from dotenv import load_dotenv

from haiku.generator import HaikuGenerator, build_default
from haiku.mix import Mix, load_mix
from triggers import asks_for_strategy, classify, is_at_mention, should_reply

logger = logging.getLogger("roshi")

DATA_DIR = Path(__file__).parent / "data"
DEFAULT_NAME = "roshi"
# Nothing Roshi says pings anyone, even if a reply file contains @everyone or a mention.
SEND_MENTIONS = discord.AllowedMentions.none()


def log_level() -> int:
    """LOG_LEVEL from the environment, default INFO. DEBUG also logs every chat message."""
    name = os.getenv("LOG_LEVEL", "INFO").strip().upper()
    level = logging.getLevelName(name)
    return level if isinstance(level, int) else logging.INFO


def respond(text: str, *, bot_name: str, at_mentioned: bool, is_dm: bool, author_is_bot: bool,
            generator: HaikuGenerator, rng: random.Random, mix: Mix | None = None) -> str | None:
    """What to send in reply to a message, or None to stay silent.

    Strategy requests always get a generated haiku; anything else draws from the mix
    (None means generated haiku only).
    """
    address = classify(text, bot_name=bot_name, at_mentioned=at_mentioned, is_dm=is_dm,
                       author_is_bot=author_is_bot)
    if not should_reply(address, rng):
        return None
    if asks_for_strategy(text):
        label, reply = "generated", generator.compose(text, want_strategy=True).text
    else:
        src = (mix or Mix.generated_only()).pick(rng)
        label = src.label
        reply = generator.compose(text).text if src.kind == "generated" else src.deal()
    logger.info(f"RESPOND [{label}]: {reply!r}")
    return reply


intents = discord.Intents.default()
intents.message_content = True

client = discord.Client(intents=intents)
generator: HaikuGenerator | None = None
mix: Mix | None = None
rng = random.Random()


@client.event
async def on_ready():
    logger.info(f"Roshi is sitting as {client.user}")
    if client.user and DEFAULT_NAME not in client.user.display_name.lower():
        logger.warning(f"logged in as {client.user.display_name!r}, not Roshi: "
                       "does .env hold another bot's token?")


@client.event
async def on_message(message: discord.Message):
    if generator is None:
        return
    me = client.user
    guild = message.guild
    bot_roles = [guild.self_role.id] if guild and guild.self_role else []
    reply = respond(
        message.content,
        bot_name=me.display_name.lower() if me else DEFAULT_NAME,
        at_mentioned=bool(me) and is_at_mention(message.raw_mentions, message.raw_role_mentions,
                                                me.id, bot_roles),
        is_dm=isinstance(message.channel, discord.DMChannel),
        author_is_bot=message.author == me or message.author.bot,
        generator=generator,
        rng=rng,
        mix=mix,
    )
    logger.debug(f"MSG [{message.channel}] {message.author}: {message.content!r}")
    if reply:
        await message.channel.send(reply, allowed_mentions=SEND_MENTIONS)


def main():
    global generator, mix
    load_dotenv()
    token = os.getenv("DISCORD_BOT_TOKEN")
    if not token:
        print("Error: DISCORD_BOT_TOKEN not set in .env")
        raise SystemExit(1)
    logging.basicConfig(level=log_level(), format="%(asctime)s %(levelname)-8s %(name)s %(message)s")
    generator = build_default(DATA_DIR)  # a bad lexicon fails here, not mid-chat
    mix = load_mix(DATA_DIR / "mix.yml", DATA_DIR, generator.lex.counter, rng)  # never raises
    client.run(token)


if __name__ == "__main__":
    main()
