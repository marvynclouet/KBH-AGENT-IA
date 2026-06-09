import sys
import os

# Ensure backend/ is on the path when running as module
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import discord
from discord.ext import commands
from discord import app_commands
import structlog

from config import settings
from agents.orchestrator import route_message
from discord_bot.pending import pending_devis

log = structlog.get_logger()

# Intents
intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)

GUILD = discord.Object(id=settings.discord_guild_id)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def channel_hint_from_id(channel_id: int) -> str | None:
    mapping = {
        settings.discord_channel_commercial: "commercial",
        settings.discord_channel_drive: "drive",
        settings.discord_channel_social: "social",
    }
    return mapping.get(channel_id)


async def log_to_discord(message: str):
    try:
        channel = bot.get_channel(settings.discord_channel_logs)
        if channel:
            await channel.send(f"🤖 {message}")
    except Exception as e:
        log.error("discord_log_error", error=str(e))


def build_status_embed() -> discord.Embed:
    embed = discord.Embed(
        title="KBH Agent System — Statut",
        color=0x1A1A2E,
    )
    embed.add_field(name="Orchestrateur", value="✅ Operationnel", inline=False)
    embed.add_field(name="Agent Commercial", value="✅ Operationnel\nDevis + Factures PDF", inline=True)
    embed.add_field(name="Agent Drive", value="✅ Operationnel\nClassement auto À_Classer", inline=True)
    embed.add_field(name="Agent Social", value="✅ Operationnel\nCaptions + Metricool", inline=True)
    embed.add_field(
        name="Commandes disponibles",
        value="`/devis` `/facture` `/classe` `/post` `/tarifs` `/status`",
        inline=False,
    )
    embed.set_footer(text="KBH · Systeme multi-agents IA")
    return embed


# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------

@bot.event
async def on_ready():
    log.info("discord_bot_ready", user=str(bot.user), guilds=len(bot.guilds))
    try:
        synced = await bot.tree.sync(guild=GUILD)
        log.info("slash_commands_synced", count=len(synced))
    except Exception as e:
        log.error("slash_sync_error", error=str(e))
    await log_to_discord(f"KBH Agent System demarre — connecte en tant que **{bot.user}**")


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    hint = channel_hint_from_id(message.channel.id)
    if hint is None:
        await bot.process_commands(message)
        return

    # Slash commands are handled separately; ignore /xxx text in channels
    if message.content.startswith("/"):
        await bot.process_commands(message)
        return

    # ── Réponse "valide" → convertir le devis en attente en facture ──
    content_lower = message.content.strip().lower()
    if content_lower == "valide":
        quote_number = pending_devis.pop(message.channel.id, None)
        if quote_number:
            from discord_bot.commands.facture import handle_facture_from_validation
            await handle_facture_from_validation(
                channel=message.channel,
                quote_number=quote_number,
                discord_user=str(message.author),
            )
            return
        else:
            await message.reply("Aucun devis en attente de validation dans ce channel.")
            return

    # ── Réponse "modifie [instruction]" → relancer un nouveau devis modifié ──
    if content_lower.startswith("modifie "):
        pending_devis.pop(message.channel.id, None)
        instruction = message.content[len("modifie "):].strip()
        if instruction:
            from discord_bot.commands.devis import _send_devis_result
            from agents.commercial_agent import handle_devis
            async with message.channel.typing():
                result = await handle_devis(
                    message=instruction,
                    extracted_data={},
                    discord_user=str(message.author),
                )
            if result["status"] == "error":
                await message.reply(f"❌ {result['message']}")
            else:
                await _send_devis_result(message.channel, result, reply_to=message)
            return

    async with message.channel.typing():
        routing = await route_message(
            message=message.content,
            channel_hint=hint,
            discord_user=str(message.author),
        )

    agent = routing.get("agent", "unknown")
    intent = routing.get("intent", "autre")
    confidence = routing.get("confidence", 0.0)

    if intent == "status":
        await message.channel.send(embed=build_status_embed())
        return

    if agent == "unknown" or confidence < 0.5:
        await message.reply(
            "Je n'ai pas compris votre demande. "
            "Utilisez `/status` pour voir les commandes disponibles."
        )
        return

    await dispatch(message, routing)
    await bot.process_commands(message)


async def dispatch(message: discord.Message, routing: dict):
    agent = routing["agent"]
    intent = routing["intent"]

    if agent == "commercial":
        from discord_bot.commands.devis import handle_devis_message
        from discord_bot.commands.facture import handle_facture_message
        if intent == "devis":
            await handle_devis_message(message, routing)
        elif intent == "facture":
            await handle_facture_message(message, routing)
        else:
            await message.reply(f"Agent Commercial — intention `{intent}` non reconnue.")
    elif agent == "drive":
        from discord_bot.commands.classe import handle_classe_message
        await handle_classe_message(message, routing)
    elif agent == "social":
        from discord_bot.commands.post import handle_post_message
        await handle_post_message(message, routing)
    else:
        await message.reply(
            f"Demande reçue (agent: `{agent}`, intention: `{intent}`). "
            "Utilisez les commandes `/devis`, `/facture`, `/classe`, `/post` pour plus de précision."
        )


# ---------------------------------------------------------------------------
# Slash Commands
# ---------------------------------------------------------------------------

@bot.tree.command(name="status", description="Affiche le statut de tous les agents KBH", guild=GUILD)
async def slash_status(interaction: discord.Interaction):
    await interaction.response.send_message(embed=build_status_embed())


@bot.tree.command(
    name="devis",
    description="Genere un devis depuis une description en langage naturel",
    guild=GUILD,
)
@app_commands.describe(description="Decrivez la prestation (ex: mariage 6h photos + montage video 2min)")
async def slash_devis(interaction: discord.Interaction, description: str):
    await interaction.response.defer()
    from discord_bot.commands.devis import handle_devis_interaction
    await handle_devis_interaction(interaction, description)


@bot.tree.command(
    name="facture",
    description="Transforme un devis accepte en facture",
    guild=GUILD,
)
@app_commands.describe(numero_devis="Numero du devis (ex: KBH-2026-001)")
async def slash_facture(interaction: discord.Interaction, numero_devis: str):
    await interaction.response.defer()
    from discord_bot.commands.facture import handle_facture_interaction
    await handle_facture_interaction(interaction, numero_devis)


@bot.tree.command(
    name="classe",
    description="Lance le tri du dossier A_Classer dans Google Drive",
    guild=GUILD,
)
async def slash_classe(interaction: discord.Interaction):
    await interaction.response.defer()
    from discord_bot.commands.classe import handle_classe_interaction
    await handle_classe_interaction(interaction)


@bot.tree.command(
    name="post",
    description="Programme un post sur les reseaux sociaux d'un client",
    guild=GUILD,
)
@app_commands.describe(
    client="Nom du client",
    brief="Description du contenu du post",
    plateforme="instagram | tiktok | linkedin",
    media="Lien Google Drive vers le media (optionnel)",
    date_heure="Date et heure de publication ex: 2026-06-05 18:30 (optionnel)",
)
async def slash_post(
    interaction: discord.Interaction,
    client: str,
    brief: str,
    plateforme: str,
    media: str = "",
    date_heure: str = "",
):
    await interaction.response.defer()
    from discord_bot.commands.post import handle_post_interaction
    await handle_post_interaction(interaction, client, brief, plateforme, media, date_heure)


@bot.tree.command(name="tarifs", description="Affiche la grille tarifaire KBH", guild=GUILD)
async def slash_tarifs(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        from database import AsyncSessionLocal
        from models.pricing import Pricing
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            result = await db.execute(select(Pricing).order_by(Pricing.category, Pricing.service_name))
            items = result.scalars().all()

        if not items:
            await interaction.followup.send("Aucun tarif configuré. Ajoutez-en depuis le dashboard `/config`.")
            return

        embed = discord.Embed(title="Grille tarifaire KBH", color=0x1A1A2E)
        by_category: dict[str, list] = {}
        for p in items:
            by_category.setdefault(p.category, []).append(p)

        for category, services in by_category.items():
            lines = [
                f"`{s.service_name}` — **{float(s.base_price):.0f} €**/{s.unit or 'forfait'}"
                for s in services
            ]
            embed.add_field(name=category.capitalize(), value="\n".join(lines), inline=False)

        await interaction.followup.send(embed=embed)
    except Exception as e:
        await interaction.followup.send(f"❌ Erreur lors de la récupération des tarifs : {e}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def run():
    bot.run(settings.discord_bot_token, log_handler=None)


if __name__ == "__main__":
    run()
