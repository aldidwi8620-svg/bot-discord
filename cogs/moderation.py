import asyncio
from datetime import timedelta

import discord
from discord import app_commands
from discord.ext import commands

import config


class ModerationCog(commands.Cog):
    """Server lockdown/unlock, timeout commands, and moderation log lookup."""

    server_group = app_commands.Group(
        name="server", description="Perintah untuk manajemen server."
    )

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @server_group.command(
        name="lockdown", description="Mengunci semua channel teks di server."
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def server_lockdown(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True, thinking=True)
        everyone_role = interaction.guild.default_role
        locked_channels = 0

        for channel in interaction.guild.text_channels:
            try:
                overwrite = channel.overwrites_for(everyone_role)
                overwrite.send_messages = False
                await channel.set_permissions(
                    everyone_role,
                    overwrite=overwrite,
                    reason=f"Server lockdown oleh {interaction.user}",
                )
                locked_channels += 1
                await asyncio.sleep(0.5)
            except Exception:
                continue

        await interaction.followup.send(
            f"**{locked_channels}** channel teks telah dikunci.", ephemeral=True
        )
        log_channel = self.bot.get_channel(config.LOCKDOWN_LOG_CHANNEL_ID)
        if log_channel:
            embed = discord.Embed(
                title="Laporan Lockdown Server",
                description="Semua channel teks telah dikunci.",
                color=discord.Color.red(),
                timestamp=discord.utils.utcnow(),
            )
            embed.add_field(name="Admin/Moderator", value=interaction.user.mention, inline=False)
            embed.set_footer(text=f"ID: {interaction.user.id}")
            await log_channel.send(embed=embed)

    @server_group.command(
        name="unlock",
        description="Membuka kunci semua channel teks kecuali yang dikecualikan.",
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def server_unlock(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True, thinking=True)
        everyone_role = interaction.guild.default_role
        unlocked_channels = 0
        skipped_channels = 0

        for channel in interaction.guild.text_channels:
            if channel.id in config.UNLOCK_EXCLUSION_IDS or (
                channel.category and channel.category.id in config.UNLOCK_EXCLUSION_IDS
            ):
                skipped_channels += 1
                continue
            try:
                overwrite = channel.overwrites_for(everyone_role)
                overwrite.send_messages = None
                await channel.set_permissions(
                    everyone_role,
                    overwrite=overwrite,
                    reason=f"Server unlock oleh {interaction.user}",
                )
                unlocked_channels += 1
                await asyncio.sleep(0.5)
            except Exception:
                continue

        await interaction.followup.send(
            f"**{unlocked_channels}** channel teks dibuka.\n"
            f"**{skipped_channels}** channel dilewati.",
            ephemeral=True,
        )
        log_channel = self.bot.get_channel(config.LOCKDOWN_LOG_CHANNEL_ID)
        if log_channel:
            embed = discord.Embed(
                title="Laporan Unlock Server",
                description="Semua channel teks (kecuali yang dikecualikan) telah dibuka.",
                color=discord.Color.green(),
                timestamp=discord.utils.utcnow(),
            )
            embed.add_field(name="Admin/Moderator", value=interaction.user.mention, inline=False)
            embed.add_field(
                name="Info",
                value=f"{unlocked_channels} dibuka, {skipped_channels} dilewati.",
                inline=False,
            )
            embed.set_footer(text=f"ID: {interaction.user.id}")
            await log_channel.send(embed=embed)

    @app_commands.command(name="timeout", description="Memberikan timeout kepada member.")
    @app_commands.describe(user="Member yang akan di-timeout.", seconds="Durasi dalam detik.")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def timeout(
        self, interaction: discord.Interaction, user: discord.Member, seconds: int
    ) -> None:
        try:
            until = discord.utils.utcnow() + timedelta(seconds=seconds)
            await user.timeout(
                until, reason=f"Timeout manual oleh {interaction.user.display_name}"
            )
            await interaction.response.send_message(
                f"**{user.display_name}** telah di-timeout selama **{seconds} detik**.",
                ephemeral=True,
            )
        except Exception as exc:
            await interaction.response.send_message(
                f"Gagal memberikan timeout: {exc}", ephemeral=True
            )

    @app_commands.command(
        name="timeoutcategory",
        description="Memberikan timeout ke semua member di dalam sebuah kategori.",
    )
    @app_commands.describe(
        category="Kategori target.",
        seconds="Durasi timeout dalam detik.",
        reason="Alasan timeout (opsional).",
    )
    @app_commands.checks.has_permissions(moderate_members=True)
    async def timeoutcategory(
        self,
        interaction: discord.Interaction,
        category: discord.CategoryChannel,
        seconds: int,
        reason: str = "Timeout massal oleh admin.",
    ) -> None:
        await interaction.response.defer(ephemeral=True)
        members_to_timeout = list(
            {member for channel in category.voice_channels for member in channel.members}
        )
        if not members_to_timeout:
            await interaction.followup.send(
                f"Tidak ada member di kategori **{category.name}**.", ephemeral=True
            )
            return

        timed_out: list[discord.Member] = []
        skipped: list[discord.Member] = []
        until = discord.utils.utcnow() + timedelta(seconds=seconds)
        for member in members_to_timeout:
            if (
                member.id == interaction.user.id
                or member.bot
                or member.guild_permissions.administrator
                or interaction.guild.me.top_role <= member.top_role
            ):
                skipped.append(member)
                continue
            try:
                await member.timeout(until, reason=reason)
                timed_out.append(member)
                await asyncio.sleep(0.5)
            except Exception:
                skipped.append(member)

        report_embed = discord.Embed(
            title="Laporan Timeout Kategori",
            description=f"Selesai dijalankan di kategori **{category.name}**.",
            color=discord.Color.green() if timed_out else discord.Color.red(),
        )
        report_embed.add_field(
            name="Hasil",
            value=f"{len(timed_out)} di-timeout, {len(skipped)} dilewati.",
            inline=False,
        )
        await interaction.followup.send(embed=report_embed, ephemeral=True)

        log_channel = self.bot.get_channel(config.WARNING_LOG_CHANNEL_ID)
        if log_channel:
            log_embed = discord.Embed(
                title="Log /timeoutcategory",
                description="Timeout massal kategori telah dilakukan.",
                color=discord.Color.yellow(),
                timestamp=discord.utils.utcnow(),
            )
            log_embed.add_field(name="Admin/Moderator", value=interaction.user.mention, inline=True)
            log_embed.add_field(name="Kategori", value=category.name, inline=True)
            log_embed.add_field(name="Durasi", value=f"{seconds} detik", inline=True)
            log_embed.add_field(
                name="Hasil",
                value=f"{len(timed_out)} di-timeout, {len(skipped)} dilewati.",
                inline=False,
            )
            log_embed.set_footer(text=f"ID: {interaction.user.id}")
            await log_channel.send(embed=log_embed)

    @app_commands.command(
        name="modlog", description="Melihat riwayat moderasi seorang member."
    )
    @app_commands.describe(member="Member yang akan diperiksa.")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def modlog(
        self, interaction: discord.Interaction, member: discord.Member
    ) -> None:
        await interaction.response.defer(ephemeral=True)
        log_channel = self.bot.get_channel(config.WARNING_LOG_CHANNEL_ID)
        if not log_channel:
            await interaction.followup.send(
                "Channel log tidak ditemukan. Cek `WARNING_LOG_CHANNEL_ID` di `.env`.",
                ephemeral=True,
            )
            return

        history: list[str] = []
        async for message in log_channel.history(limit=200):
            if message.author.id == self.bot.user.id and message.embeds:
                embed = message.embeds[0]
                footer_text = embed.footer.text or ""
                first_field = embed.fields[0].value if embed.fields else ""
                if str(member.id) in footer_text or f"<@{member.id}>" in first_field:
                    ts = int(message.created_at.timestamp())
                    history.append(f"- **{embed.title}** (<t:{ts}:R>)")

        if not history:
            await interaction.followup.send(
                f"Tidak ditemukan riwayat moderasi untuk **{member.display_name}**.",
                ephemeral=True,
            )
            return

        embed = discord.Embed(
            title=f"Riwayat Moderasi: {member.display_name}",
            description="\n".join(history),
            color=discord.Color.yellow(),
        )
        await interaction.followup.send(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ModerationCog(bot))
