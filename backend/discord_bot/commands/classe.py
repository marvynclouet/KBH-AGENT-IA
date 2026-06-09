import discord

from agents.drive_agent import handle_classement


def _build_classe_embed(result: dict) -> discord.Embed:
    status = result.get("status", "error")
    classified = result.get("classified", 0)
    errors = result.get("errors", 0)
    duration_ms = result.get("duration_ms", 0)

    if status == "error":
        embed = discord.Embed(
            title="Agent Drive — Classement échoué",
            description=result.get("message", "Erreur inconnue"),
            color=0xE74C3C,
        )
        return embed

    color = 0x2ECC71 if status == "success" else 0xF39C12
    title = f"Agent Drive — {classified} fichier(s) classé(s)"
    if errors:
        title += f" · {errors} erreur(s)"

    embed = discord.Embed(title=title, color=color)

    # Détail des fichiers classés
    results_list = result.get("results", [])
    if results_list:
        lines = []
        for r in results_list[:15]:  # max 15 lignes pour ne pas dépasser la limite Discord
            icon = "✅" if r.get("moved") else "⚠️"
            confidence_pct = int(r.get("confidence", 0) * 100)
            lines.append(
                f"{icon} `{r['file']}`\n"
                f"   → `{r['destination']}` ({confidence_pct}%)"
            )
        embed.add_field(name="Fichiers traités", value="\n".join(lines), inline=False)

        if len(results_list) > 15:
            embed.add_field(
                name="",
                value=f"_... et {len(results_list) - 15} autre(s) fichier(s)_",
                inline=False,
            )

    # Erreurs
    error_details = result.get("error_details", [])
    if error_details:
        err_lines = [f"❌ `{e['file']}` — {e['error']}" for e in error_details[:5]]
        embed.add_field(name="Erreurs", value="\n".join(err_lines), inline=False)

    embed.set_footer(text=f"Durée : {duration_ms}ms · Google Drive KBH/À_Classer/")
    return embed


async def handle_classe_message(message: discord.Message, routing: dict):
    await message.reply("⏳ Scan du dossier À_Classer en cours...")
    result = await handle_classement(discord_user=str(message.author))
    embed = _build_classe_embed(result)
    await message.channel.send(embed=embed)


async def handle_classe_interaction(interaction: discord.Interaction):
    await interaction.followup.send("⏳ Scan du dossier À_Classer en cours...")
    result = await handle_classement(discord_user=str(interaction.user))
    embed = _build_classe_embed(result)
    await interaction.channel.send(embed=embed)
