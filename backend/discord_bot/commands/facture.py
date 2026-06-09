import io

import discord

from agents.commercial_agent import handle_facture


def _build_facture_embed(invoice_number: str, invoice_data: dict, drive_url: str | None) -> discord.Embed:
    total_ttc = invoice_data.get("total_ttc", 0)
    embed = discord.Embed(
        title=f"Facture {invoice_number}",
        color=0x2ECC71,
    )

    items = invoice_data.get("items", [])
    if items:
        lines = []
        for item in items:
            lines.append(
                f"`{item.get('service')}` — {item.get('quantity')} {item.get('unit', '')} "
                f"× {item.get('unit_price', 0):.2f} € = **{item.get('total', 0):.2f} €**"
            )
        embed.add_field(name="Prestations", value="\n".join(lines), inline=False)

    embed.add_field(
        name="Totaux",
        value=(
            f"HT : {invoice_data.get('total_ht', 0):.2f} €\n"
            f"TVA ({invoice_data.get('tva_rate', 20)}%) : {invoice_data.get('tva', 0):.2f} €\n"
            f"**TTC : {total_ttc:.2f} €**"
        ),
        inline=True,
    )

    due_date = invoice_data.get("due_date")
    if due_date:
        embed.add_field(name="Echéance", value=due_date, inline=True)

    ref = invoice_data.get("quote_number")
    if ref:
        embed.add_field(name="Devis d'origine", value=ref, inline=True)

    if drive_url:
        embed.add_field(name="Google Drive", value=f"[Ouvrir le PDF]({drive_url})", inline=False)

    embed.set_footer(text="Facture enregistrée · Statut : en attente de paiement")
    return embed


async def handle_facture_message(message: discord.Message, routing: dict):
    data = routing.get("extracted_data", {})
    quote_number = data.get("quote_number", "")
    if not quote_number:
        await message.reply("❌ Numéro de devis manquant. Exemple : `FACT pour KBH-2026-001`")
        return

    async with message.channel.typing():
        result = await handle_facture(quote_number=quote_number, discord_user=str(message.author))

    await _send_facture_result(result, reply_to=message)


async def handle_facture_interaction(interaction: discord.Interaction, numero_devis: str):
    result = await handle_facture(quote_number=numero_devis, discord_user=str(interaction.user))
    await _send_facture_result(result, followup=interaction)


async def handle_facture_from_validation(channel, quote_number: str, discord_user: str):
    """Appelé depuis bot.py quand l'utilisateur répond 'valide'."""
    async with channel.typing():
        result = await handle_facture(quote_number=quote_number, discord_user=discord_user)
    await _send_facture_result(result, channel=channel)


async def _send_facture_result(
    result: dict,
    reply_to: discord.Message | None = None,
    followup: discord.Interaction | None = None,
    channel=None,
):
    if result["status"] == "error":
        msg = f"❌ {result['message']}"
        if reply_to:
            await reply_to.reply(msg)
        elif followup:
            await followup.followup.send(msg)
        elif channel:
            await channel.send(msg)
        return

    invoice_number = result["invoice_number"]
    invoice_data = result["invoice_data"]
    pdf_bytes = result["pdf_bytes"]
    drive_url = result.get("drive_url")
    total_ttc = invoice_data.get("total_ttc", 0)

    embed = _build_facture_embed(invoice_number, invoice_data, drive_url)
    content = f"✅ Facture **{invoice_number}** générée — **{total_ttc:.2f} € TTC** · Échéance : {invoice_data.get('due_date', '')}"
    pdf_file = discord.File(io.BytesIO(pdf_bytes), filename=f"{invoice_number}.pdf")

    if reply_to:
        await reply_to.reply(content=content, embed=embed, file=pdf_file)
    elif followup:
        await followup.followup.send(content=content, embed=embed, file=pdf_file)
    elif channel:
        await channel.send(content=content, embed=embed, file=pdf_file)
