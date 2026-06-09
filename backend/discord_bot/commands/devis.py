import io

import discord

from agents.commercial_agent import handle_devis
from discord_bot.pending import pending_devis


def _build_devis_embed(quote_number: str, devis_data: dict, drive_url: str | None) -> discord.Embed:
    total_ttc = devis_data.get("total_ttc", 0)
    embed = discord.Embed(
        title=f"Devis {quote_number}",
        color=0x1A1A2E,
    )

    # Lignes du devis
    items = devis_data.get("items", [])
    if items:
        lines = []
        for item in items:
            lines.append(
                f"`{item.get('service')}` — {item.get('quantity')} {item.get('unit', '')} "
                f"× {item.get('unit_price', 0):.2f} € = **{item.get('total', 0):.2f} €**"
            )
        embed.add_field(name="Prestations", value="\n".join(lines), inline=False)

    # Totaux
    total_ht = devis_data.get("total_ht", 0)
    tva = devis_data.get("tva", 0)
    embed.add_field(
        name="Totaux",
        value=f"HT : {total_ht:.2f} €\nTVA (20%) : {tva:.2f} €\n**TTC : {total_ttc:.2f} €**",
        inline=True,
    )

    # Délai
    delivery = devis_data.get("delivery_delay")
    if delivery:
        embed.add_field(name="Délai de livraison", value=delivery, inline=True)

    if drive_url:
        embed.add_field(name="Google Drive", value=f"[Ouvrir le PDF]({drive_url})", inline=False)

    embed.set_footer(text='Répondez "valide" pour générer la facture · "modifie [instruction]" pour ajuster')
    return embed


async def handle_devis_message(message: discord.Message, routing: dict):
    async with message.channel.typing():
        result = await handle_devis(
            message=message.content,
            extracted_data=routing.get("extracted_data", {}),
            discord_user=str(message.author),
        )

    if result["status"] == "error":
        await message.reply(f"❌ {result['message']}")
        return

    await _send_devis_result(message.channel, result, reply_to=message)


async def handle_devis_interaction(interaction: discord.Interaction, description: str):
    result = await handle_devis(
        message=description,
        extracted_data={},
        discord_user=str(interaction.user),
    )

    if result["status"] == "error":
        await interaction.followup.send(f"❌ {result['message']}")
        return

    await _send_devis_result(interaction.channel, result, followup=interaction)


async def _send_devis_result(
    channel,
    result: dict,
    reply_to: discord.Message | None = None,
    followup: discord.Interaction | None = None,
):
    quote_number = result["quote_number"]
    devis_data = result["devis_data"]
    pdf_bytes = result["pdf_bytes"]
    drive_url = result.get("drive_url")

    embed = _build_devis_embed(quote_number, devis_data, drive_url)
    total_ttc = devis_data.get("total_ttc", 0)
    content = f"✅ Devis **{quote_number}** généré — **{total_ttc:.2f} € TTC**"

    pdf_file = discord.File(io.BytesIO(pdf_bytes), filename=f"{quote_number}.pdf")

    if reply_to:
        await reply_to.reply(content=content, embed=embed, file=pdf_file)
    elif followup:
        await followup.followup.send(content=content, embed=embed, file=pdf_file)
    else:
        await channel.send(content=content, embed=embed, file=pdf_file)

    # Enregistrer le devis en attente de validation pour ce channel
    pending_devis[channel.id] = quote_number
