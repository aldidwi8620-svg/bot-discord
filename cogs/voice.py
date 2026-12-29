import asyncio
import logging
import typing
from collections import defaultdict
from datetime import timedelta

import discord
from discord import app_commands
from discord.ext import commands

import config

logger = logging.getLogger("bot.voice")


class VoiceCog(commands.Cog):
    """Temporary voice channels, voice management, anti-spam, and auto-AFK."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.temporary_channels: set[int] = set()
        self.vc_activity_counter: defaultdict[int, int] = defaultdict(int)
        self.reset_tasks: dict[int, asyncio.Task] = {}
        self.mute_tasks: dict[int, asyncio.Task] = {}
        self.self_mute_tasks: dict[int, asyncio.Task] = {}

    def cog_unload(self) -> None:
        for task_map in (self.reset_tasks, self.mute_tasks, self.self_mute_tasks):
            for task in task_map.values():
                task.cancel()
            task_map.clear()

    async def _move_if_still_muted(self, member: discord.Member, *, self_mute: bool) -> None:
        task_map = self.self_mute_tasks if self_mute else self.mute_tasks
        label = "self-mute" if self_mute else "server mute"
        try:
            await asyncio.sleep(config.MUTE_MOVE_DELAY)
            if not member.voice or not member.voice.channel:
                return
            is_muted = member.voice.self_mute if self_mute else member.voice.mute
            if not is_muted or member.voice.channel.id == config.AFK_CHANNEL_ID:
                return
            if member.bot:
                return

            afk_channel = member.guild.get_channel(config.AFK_CHANNEL_ID)
            if not afk_channel:
                return

            await member.move_to(
                afk_channel,
                reason=f"Terlalu lama dalam kondisi {label}.",
            )
            logger.info("Moved %s to AFK (%s).", member.display_name, label)

            log_channel = self.bot.get_channel(config.VOICE_LOG_CHANNEL_ID)
            if log_channel:
                embed = discord.Embed(
                    title=f"Auto Move ({label})",
                    description=f"{member.mention} dipindahkan ke channel AFK.",
                    color=discord.Color.dark_grey(),
                    timestamp=discord.utils.utcnow(),
                )
                embed.add_field(
                    name="Alasan",
                    value=f"{label.capitalize()} lebih dari {config.MUTE_MOVE_DELAY // 60} menit.",
                )
                embed.set_footer(text=f"ID: {member.id}")
                await log_channel.send(embed=embed)
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            logger.error("Failed to move %s (%s): %s", member.display_name, label, exc)
        finally:
            task_map.pop(member.id, None)

    async def _reset_counter(self, user_id: int) -> None:
        try:
            await asyncio.sleep(config.VC_SPAM_RESET_SECONDS)
            self.vc_activity_counter[user_id] = 0
        except asyncio.CancelledError:
            pass
        finally:
            self.reset_tasks.pop(user_id, None)

    @commands.Cog.listener()
    async def on_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ) -> None:
        # Delete empty temporary voice channels
        if (
            before.channel
            and before.channel.id in self.temporary_channels
            and len(before.channel.members) == 0
        ):
            try:
                await before.channel.delete(reason="Temporary voice channel kosong.")
                logger.info("Deleted empty temporary VC: %s", before.channel.name)
            finally:
                self.temporary_channels.discard(before.channel.id)

        # Server mute timer
        if config.AFK_CHANNEL_ID:
            if not before.mute and after.mute:
                self.mute_tasks[member.id] = asyncio.create_task(
                    self._move_if_still_muted(member, self_mute=False)
                )
            elif (before.mute and not after.mute) or after.channel is None:
                task = self.mute_tasks.pop(member.id, None)
                if task:
                    task.cancel()

            # Self-mute timer
            if not before.self_mute and after.self_mute:
                self.self_mute_tasks[member.id] = asyncio.create_task(
                    self._move_if_still_muted(member, self_mute=True)
                )
            elif (before.self_mute and not after.self_mute) or after.channel is None:
                task = self.self_mute_tasks.pop(member.id, None)
                if task:
                    task.cancel()

        # Anti-spam keluar-masuk voice channel
        if before.channel != after.channel and not member.bot:
            uid = member.id
            self.vc_activity_counter[uid] += 1
            if uid not in self.reset_tasks:
                self.reset_tasks[uid] = asyncio.create_task(self._reset_counter(uid))

            if self.vc_activity_counter[uid] >= config.VC_SPAM_THRESHOLD:
                try:
                    until = discord.utils.utcnow() + timedelta(
                        seconds=config.VC_SPAM_TIMEOUT_SECONDS
                    )
                    await member.timeout(until, reason="Spam keluar-masuk voice channel")

                    warning_channel = self.bot.get_channel(config.WARNING_LOG_CHANNEL_ID)
                    if warning_channel:
                        embed = discord.Embed(
                            title="Peringatan Otomatis: Timeout",
                            description=(
                                f"**{member.display_name}** terkena timeout karena "
                                "spam keluar-masuk voice channel."
                            ),
                            color=discord.Color.orange(),
                            timestamp=discord.utils.utcnow(),
                        )
                        embed.add_field(name="Member", value=member.mention, inline=True)
                        embed.add_field(
                            name="Durasi",
                            value=f"{config.VC_SPAM_TIMEOUT_SECONDS} detik",
                            inline=True,
                        )
                        embed.set_thumbnail(url=member.display_avatar.url)
                        embed.set_footer(text=f"Sistem moderasi otomatis | ID: {member.id}")
                        await warning_channel.send(embed=embed)

                    self.vc_activity_counter[uid] = 0
                    task = self.reset_tasks.pop(uid, None)
                    if task:
                        task.cancel()
                except Exception as exc:
                    logger.error("Failed to timeout %s: %s", member.display_name, exc)

    @app_commands.command(name="createvc", description="Membuat voice channel sementara.")
    @app_commands.describe(nama="Nama tambahan untuk voice channel (opsional).")
    async def createvc(
        self, interaction: discord.Interaction, nama: typing.Optional[str] = None
    ) -> None:
        guild = interaction.guild
        if not guild:
            await interaction.response.send_message(
                "Perintah ini hanya bisa dipakai di server.", ephemeral=True
            )
            return

        category = guild.get_channel(config.TEMP_VC_CATEGORY_ID)
        if not category:
            await interaction.response.send_message(
                "Kategori temporary VC tidak ditemukan. Cek `TEMP_VC_CATEGORY_ID` di `.env`.",
                ephemeral=True,
            )
            return

        channel_name = (
            f"{interaction.user.display_name}'s {nama}"
            if nama
            else f"{interaction.user.display_name}'s room"
        )
        channel = await guild.create_voice_channel(name=channel_name, category=category)
        self.temporary_channels.add(channel.id)
        await interaction.response.send_message(
            f"Voice channel **{channel_name}** berhasil dibuat di kategori **{category.name}**.\n"
            "Channel akan otomatis terhapus saat kosong.",
            ephemeral=True,
        )

    @app_commands.command(
        name="moveall",
        description="Memindahkan semua member dari satu voice channel ke channel lain.",
    )
    @app_commands.describe(
        dari_channel="Voice channel asal.",
        ke_channel="Voice channel tujuan.",
    )
    @app_commands.checks.has_permissions(move_members=True)
    async def moveall(
        self,
        interaction: discord.Interaction,
        dari_channel: discord.VoiceChannel,
        ke_channel: discord.VoiceChannel,
    ) -> None:
        await interaction.response.defer(ephemeral=True)
        if dari_channel.id == ke_channel.id:
            await interaction.followup.send(
                "Channel asal dan tujuan tidak boleh sama.", ephemeral=True
            )
            return
        if not dari_channel.members:
            await interaction.followup.send(
                f"Tidak ada member di {dari_channel.mention}.", ephemeral=True
            )
            return

        moved_count = 0
        failed_members: list[str] = []
        for member in list(dari_channel.members):
            try:
                await member.move_to(ke_channel)
                moved_count += 1
                await asyncio.sleep(0.5)
            except Exception:
                failed_members.append(member.mention)

        embed = discord.Embed(
            title="Laporan Pemindahan Member",
            color=discord.Color.orange() if failed_members else discord.Color.green(),
        )
        embed.add_field(name="Dari", value=dari_channel.mention, inline=True)
        embed.add_field(name="Ke", value=ke_channel.mention, inline=True)
        embed.add_field(
            name="Hasil",
            value=f"{moved_count} member berhasil dipindahkan.",
            inline=False,
        )
        if failed_members:
            embed.add_field(
                name="Gagal Dipindahkan", value=", ".join(failed_members), inline=False
            )
        await interaction.followup.send(embed=embed, ephemeral=True)

        log_channel = self.bot.get_channel(config.VOICE_LOG_CHANNEL_ID)
        if log_channel:
            log_embed = discord.Embed(
                title="Log /moveall",
                description="Pemindahan massal voice channel telah dilakukan.",
                color=discord.Color.blue(),
                timestamp=discord.utils.utcnow(),
            )
            log_embed.add_field(name="Admin/Moderator", value=interaction.user.mention, inline=False)
            log_embed.add_field(name="Dari", value=dari_channel.mention, inline=True)
            log_embed.add_field(name="Ke", value=ke_channel.mention, inline=True)
            log_embed.add_field(name="Jumlah", value=f"{moved_count} member", inline=False)
            log_embed.set_footer(text=f"ID: {interaction.user.id}")
            await log_channel.send(embed=log_embed)

    @app_commands.command(
        name="disconnectall",
        description="Disconnect semua member dari sebuah voice channel.",
    )
    @app_commands.describe(
        channel="Voice channel target.",
        reason="Alasan disconnect (opsional).",
    )
    @app_commands.checks.has_permissions(move_members=True)
    async def disconnectall(
        self,
        interaction: discord.Interaction,
        channel: discord.VoiceChannel,
        reason: str = "Dikeluarkan oleh admin.",
    ) -> None:
        await interaction.response.defer(ephemeral=True)
        if not channel.members:
            await interaction.followup.send(
                f"Tidak ada member di {channel.mention}.", ephemeral=True
            )
            return

        disconnected_count = 0
        skipped_members: list[str] = []
        for member in list(channel.members):
            if (
                member.id == interaction.user.id
                or member.bot
                or member.guild_permissions.administrator
                or interaction.guild.me.top_role <= member.top_role
            ):
                skipped_members.append(member.mention)
                continue
            try:
                await member.move_to(None, reason=reason)
                disconnected_count += 1
                await asyncio.sleep(0.5)
            except Exception:
                skipped_members.append(member.mention)

        embed = discord.Embed(
            title="Laporan Disconnect Massal",
            color=discord.Color.orange() if skipped_members else discord.Color.green(),
        )
        embed.add_field(name="Channel Target", value=channel.mention, inline=False)
        embed.add_field(
            name="Hasil",
            value=f"{disconnected_count} member berhasil di-disconnect.",
            inline=False,
        )
        if skipped_members:
            embed.add_field(
                name="Dilewati / Gagal", value=", ".join(skipped_members), inline=False
            )
        await interaction.followup.send(embed=embed, ephemeral=True)

        log_channel = self.bot.get_channel(config.VOICE_LOG_CHANNEL_ID)
        if log_channel:
            log_embed = discord.Embed(
                title="Log /disconnectall",
                description="Disconnect massal telah dilakukan.",
                color=discord.Color.red(),
                timestamp=discord.utils.utcnow(),
            )
            log_embed.add_field(name="Admin/Moderator", value=interaction.user.mention, inline=True)
            log_embed.add_field(name="Channel", value=channel.mention, inline=True)
            log_embed.add_field(name="Jumlah", value=f"{disconnected_count} member", inline=False)
            log_embed.set_footer(text=f"ID: {interaction.user.id}")
            await log_channel.send(embed=log_embed)

    @app_commands.command(
        name="summon",
        description="Mengirim undangan ke member atau role untuk bergabung ke voice channel.",
    )
    @app_commands.describe(
        voice_channel="Voice channel tujuan.",
        target="Member atau role yang akan diundang.",
        pesan="Pesan undangan (opsional).",
    )
    @app_commands.checks.has_permissions(mention_everyone=True)
    async def summon(
        self,
        interaction: discord.Interaction,
        voice_channel: discord.VoiceChannel,
        target: typing.Union[discord.Member, discord.Role],
        pesan: typing.Optional[str] = None,
    ) -> None:
        await interaction.response.defer(ephemeral=True)
        embed = discord.Embed(
            title="Panggilan Berkumpul",
            description=(
                f"{target.mention}, kamu dipanggil oleh {interaction.user.mention} "
                "untuk bergabung ke voice channel."
            ),
            color=discord.Color.blue(),
        )
        if pesan:
            embed.add_field(name="Pesan", value=pesan, inline=False)
        embed.add_field(name="Voice Channel", value=voice_channel.mention, inline=False)
        embed.set_footer(text=f"Panggilan dari: {interaction.user.name}")

        try:
            await interaction.channel.send(content=target.mention, embed=embed)
            await interaction.followup.send(
                f"Undangan summon dikirim ke {interaction.channel.mention}.", ephemeral=True
            )
            log_channel = self.bot.get_channel(config.VOICE_LOG_CHANNEL_ID)
            if log_channel:
                log_embed = discord.Embed(
                    title="Log /summon",
                    description="Panggilan /summon telah dikirim.",
                    color=discord.Color.teal(),
                    timestamp=discord.utils.utcnow(),
                )
                log_embed.add_field(name="Admin/Moderator", value=interaction.user.mention, inline=True)
                log_embed.add_field(name="Target", value=target.mention, inline=True)
                log_embed.add_field(name="Tujuan VC", value=voice_channel.mention, inline=False)
                log_embed.set_footer(text=f"ID: {interaction.user.id}")
                await log_channel.send(embed=log_embed)
        except Exception as exc:
            await interaction.followup.send(f"Gagal mengirim undangan: {exc}", ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(VoiceCog(bot))
