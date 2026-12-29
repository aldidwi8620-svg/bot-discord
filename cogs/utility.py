import discord
from discord import app_commands
from discord.ext import commands

import config


class UtilityCog(commands.Cog):
    """Member information and help commands."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(
        name="userinfo",
        description="Menampilkan informasi detail tentang seorang member.",
    )
    @app_commands.describe(member="Member yang ingin dilihat informasinya.")
    async def userinfo(
        self, interaction: discord.Interaction, member: discord.Member
    ) -> None:
        await interaction.response.defer(ephemeral=True)
        log_channel = self.bot.get_channel(config.USERINFO_LOG_CHANNEL_ID)
        if not log_channel:
            await interaction.followup.send(
                "Channel log tidak ditemukan. Cek `USERINFO_LOG_CHANNEL_ID` di `.env`.",
                ephemeral=True,
            )
            return

        embed = discord.Embed(
            title=f"Informasi Member: {member.name}",
            description=f"Detail dari {member.mention}",
            color=member.top_role.color if member.roles else discord.Color.default(),
            timestamp=discord.utils.utcnow(),
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.add_field(name="Nama Panggilan", value=member.display_name, inline=True)
        embed.add_field(name="ID Pengguna", value=str(member.id), inline=True)
        embed.add_field(
            name="Akun Dibuat",
            value=f"<t:{int(member.created_at.timestamp())}:f>",
            inline=False,
        )
        if member.joined_at:
            embed.add_field(
                name="Bergabung ke Server",
                value=f"<t:{int(member.joined_at.timestamp())}:f>",
                inline=False,
            )
        roles = [role.mention for role in member.roles if role.name != "@everyone"]
        embed.add_field(
            name=f"Role ({len(roles)})" if roles else "Role",
            value=" ".join(roles) if roles else "Tidak memiliki role.",
            inline=False,
        )
        embed.set_footer(text=f"Diminta oleh: {interaction.user.name}")

        try:
            await log_channel.send(embed=embed)
            await interaction.followup.send(
                f"Informasi **{member.name}** telah dikirim ke {log_channel.mention}.",
                ephemeral=True,
            )
        except Exception as exc:
            await interaction.followup.send(
                f"Gagal mengirim informasi: {exc}", ephemeral=True
            )

    @app_commands.command(
        name="help", description="Menampilkan semua perintah dan fitur bot."
    )
    async def help_command(self, interaction: discord.Interaction) -> None:
        reset_minutes = config.VC_SPAM_RESET_SECONDS / 60
        timeout_minutes = config.VC_SPAM_TIMEOUT_SECONDS / 60
        afk_minutes = config.MUTE_MOVE_DELAY / 60

        embed = discord.Embed(
            title="Daftar Perintah & Fitur Bot",
            description="Berikut seluruh fitur yang tersedia:",
            color=discord.Color.from_rgb(255, 173, 192),
        )
        embed.add_field(
            name="Voice Channel Sementara",
            value="`/createvc [nama]` - Membuat voice channel sementara yang terhapus otomatis saat kosong.",
            inline=False,
        )
        embed.add_field(
            name="Manajemen & Moderasi",
            value=(
                "`/timeout @member <detik>` - Timeout satu member.\n"
                "`/timeoutcategory #kategori <detik>` - Timeout semua member di satu kategori.\n"
                "`/moveall #dari_channel #ke_channel` - Memindahkan semua member antar voice channel.\n"
                "`/disconnectall #channel` - Disconnect semua member dari voice channel.\n"
                "`/server lockdown` & `/server unlock` - Mengunci/membuka semua channel teks."
            ),
            inline=False,
        )
        embed.add_field(
            name="Utilitas",
            value=(
                "`/userinfo @member` - Melihat informasi detail member.\n"
                "`/modlog @member` - Melihat riwayat moderasi member.\n"
                "`/summon #voice_channel @target` - Mengundang member/role ke voice channel."
            ),
            inline=False,
        )
        embed.add_field(
            name="Sistem Otomatis",
            value=(
                f"- **Anti-spam VC:** timeout {timeout_minutes:.1f} menit jika keluar-masuk "
                f"lebih dari {config.VC_SPAM_THRESHOLD} kali dalam {reset_minutes:.1f} menit.\n"
                f"- **Auto-AFK:** memindahkan member yang mute/self-mute selama "
                f"{afk_minutes:.0f} menit ke channel AFK."
            ),
            inline=False,
        )
        embed.set_footer(text="Bot Nilou")
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(UtilityCog(bot))
