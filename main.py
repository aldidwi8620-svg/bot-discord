import logging
import sys

import discord
from discord import app_commands
from discord.ext import commands

import config

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("bot")

EXTENSIONS = (
    "cogs.voice",
    "cogs.moderation",
    "cogs.utility",
)


class NilouBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.guilds = True
        intents.voice_states = True
        intents.members = True
        super().__init__(command_prefix=config.COMMAND_PREFIX, intents=intents)

    async def setup_hook(self) -> None:
        for ext in EXTENSIONS:
            await self.load_extension(ext)
            logger.info("Loaded extension: %s", ext)
        synced = await self.tree.sync()
        logger.info("Synced %d slash commands.", len(synced))

    async def on_ready(self) -> None:
        logger.info("Bot %s is online!", self.user)


bot = NilouBot()


@bot.tree.error
async def on_app_command_error(
    interaction: discord.Interaction, error: app_commands.AppCommandError
) -> None:
    if isinstance(error, app_commands.MissingPermissions):
        message = "Kamu tidak memiliki izin untuk menggunakan perintah ini."
    else:
        logger.error("App command error: %s", error)
        message = f"Terjadi kesalahan: {error}"

    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)


def main() -> None:
    if not config.DISCORD_TOKEN:
        logger.error(
            "DISCORD_TOKEN belum diatur. Salin .env.example menjadi .env lalu isi token bot."
        )
        sys.exit(1)
    bot.run(config.DISCORD_TOKEN)


if __name__ == "__main__":
    main()
