"""
Handlers d'événements supplémentaires pour le bot Discord.
Le handler principal on_message est dans bot.py.
"""
import discord
import structlog

log = structlog.get_logger()


async def on_command_error(ctx, error):
    if isinstance(error, discord.ext.commands.CommandNotFound):
        return
    log.error("discord_command_error", error=str(error))
    await ctx.send(f"Erreur : {error}")
