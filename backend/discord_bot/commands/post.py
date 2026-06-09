import discord

from agents.social_agent import handle_post

PLATFORM_EMOJI = {
    "instagram": "📷",
    "tiktok": "🎵",
    "linkedin": "💼",
    "facebook": "👥",
    "twitter": "🐦",
    "x": "🐦",
}

PLATFORM_COLOR = {
    "instagram": 0xE1306C,
    "tiktok": 0x010101,
    "linkedin": 0x0A66C2,
    "facebook": 0x1877F2,
    "twitter": 0x1DA1F2,
    "x": 0x1DA1F2,
}


def _build_post_embed(result: dict) -> discord.Embed:
    platform = result.get("platform", "instagram")
    client_name = result.get("client_name", "Client")
    caption = result.get("caption", "")
    hashtags = result.get("hashtags", "")
    scheduled_at = result.get("scheduled_at")
    metricool_synced = result.get("metricool_synced", False)

    color = PLATFORM_COLOR.get(platform, 0x1A1A2E)
    emoji = PLATFORM_EMOJI.get(platform, "📱")

    embed = discord.Embed(
        title=f"{emoji} Post programmé — {client_name}",
        color=color,
    )

    # Caption
    if caption:
        # Tronquer si trop long pour Discord (max 1024 chars par field)
        caption_display = caption if len(caption) <= 800 else caption[:800] + "…"
        embed.add_field(name="Caption", value=caption_display, inline=False)

    # Hashtags
    if hashtags:
        hashtags_display = hashtags if len(hashtags) <= 500 else hashtags[:500] + "…"
        embed.add_field(name="Hashtags", value=f"`{hashtags_display}`", inline=False)

    # Infos programmation
    if scheduled_at:
        date_str = scheduled_at.strftime("%d/%m/%Y à %H:%M")
        embed.add_field(name="Programmé pour", value=f"📅 {date_str}", inline=True)

    embed.add_field(name="Plateforme", value=f"{emoji} {platform.capitalize()}", inline=True)

    # Statut Metricool
    if metricool_synced:
        metricool_id = result.get("metricool_post_id", "")
        embed.add_field(
            name="Metricool",
            value=f"✅ Synchronisé (`{metricool_id}`)",
            inline=True,
        )
    else:
        embed.add_field(
            name="Metricool",
            value="⚠️ Non synchronisé (configurer METRICOOL_API_KEY)",
            inline=True,
        )

    embed.set_footer(text=f"Post enregistré · ID: {result.get('post_id', '')[:8]}…")
    return embed


async def handle_post_message(message: discord.Message, routing: dict):
    data = routing.get("extracted_data", {})
    client_name = data.get("client") or data.get("client_name", "")
    platform = data.get("platform", "instagram")
    media_url = data.get("media_url") or data.get("media")
    scheduled_at = data.get("scheduled_at")

    if not client_name:
        await message.reply(
            "❌ Nom du client manquant. Utilisez `/post` avec les paramètres ou précisez "
            "le client dans votre message."
        )
        return

    async with message.channel.typing():
        result = await handle_post(
            client_name=client_name,
            brief=message.content,
            media_url=media_url,
            platform=platform,
            scheduled_at=scheduled_at,
            discord_user=str(message.author),
        )

    if result["status"] == "error":
        await message.reply(f"❌ {result['message']}")
        return

    embed = _build_post_embed(result)
    scheduled_at_dt = result.get("scheduled_at")
    date_str = scheduled_at_dt.strftime("%d/%m/%Y à %H:%M") if scheduled_at_dt else ""
    content = (
        f"✅ Post programmé pour **{result['client_name']}**\n"
        f"📅 {date_str} · {PLATFORM_EMOJI.get(result['platform'], '📱')} {result['platform'].capitalize()}"
    )
    await message.reply(content=content, embed=embed)


async def handle_post_interaction(
    interaction: discord.Interaction,
    client: str,
    brief: str,
    plateforme: str,
    media: str,
    date_heure: str,
):
    result = await handle_post(
        client_name=client,
        brief=brief,
        media_url=media or None,
        platform=plateforme,
        scheduled_at=date_heure or None,
        discord_user=str(interaction.user),
    )

    if result["status"] == "error":
        await interaction.followup.send(f"❌ {result['message']}")
        return

    embed = _build_post_embed(result)
    scheduled_at_dt = result.get("scheduled_at")
    date_str = scheduled_at_dt.strftime("%d/%m/%Y à %H:%M") if scheduled_at_dt else ""
    content = (
        f"✅ Post programmé pour **{result['client_name']}**\n"
        f"📅 {date_str} · {PLATFORM_EMOJI.get(result['platform'], '📱')} {result['platform'].capitalize()}"
    )
    await interaction.followup.send(content=content, embed=embed)
