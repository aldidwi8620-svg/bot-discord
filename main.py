import discord
from discord.ext import commands
from discord import app_commands
import asyncio
from collections import defaultdict
from datetime import timedelta
import typing

# --- 📜 KONFIGURASI 📜 ---
category_id = 1414966986936684654
threshold = 4
reset_time = 120
timeout_duration = 120
warning_channel_id = 1399447089850748968     # log untuk timeout spam & modlog
moveall_log_channel_id = 1399447089850748968 # log untuk /moveall, /disconnectall, /summon & auto move
userinfo_log_channel_id = 1399447089850748968  # log untuk /userinfo
lockdown_log_channel_id = 1399447089850748968 # log untuk /server lockdown & unlock

# konfigurasi untuk auto move
mute_move_delay = 120  # 2 menit untuk self-mute
afk_channel_id = 1481262764524699699

# daftar channel & kategori yang tidak akan di-unlock
unlock_exclusion_ids = [
    1402677084987457657, 1413763564480630805,
    141570349126307228, 1410599443472056320,
]

# --- 🤖 SETUP BOT 🤖 ---
intents = discord.Intents.default()
intents.guilds = True
intents.voice_states = True
intents.members = True
bot = commands.Bot(command_prefix="!", intents=intents)

# --- 📦 VARIABEL GLOBAL 📦 ---
temporary_channels = set()
vc_activity_counter = defaultdict(int)
reset_tasks = {}
mute_tasks = {}
self_mute_tasks = {}

# --- ⚙️ FUNGSI BANTUAN ⚙️ ---
# ✅ fungsi ini diperbaiki sesuai permintaanmu
async def move_if_still_muted(member: discord.Member):
    try:
        await asyncio.sleep(mute_move_delay)
        if member.voice and member.voice.mute and member.voice.channel.id != afk_channel_id:
            if member.bot:
                print(f"[info] bot '{member.display_name}' terdeteksi server mute, tapi tidak dipindahkan.")
                return
            afk_channel = member.guild.get_channel(afk_channel_id)
            if afk_channel:
                await member.move_to(afk_channel, reason="terlalu lama dalam kondisi server mute.")
                print(f"[info] member {member.display_name} dipindahkan ke afk karena server mute.")
                
                log_channel = bot.get_channel(moveall_log_channel_id)
                if log_channel:
                    embed = discord.Embed(
                        title="📢 laporan auto move (server mute)",
                        description=f"{member.mention} telah dipindahkan ke channel afk.",
                        color=discord.Color.dark_grey(),
                        timestamp=discord.utils.utcnow()
                    )
                    embed.add_field(
                        name="alasan",
                        value=f"server mute lebih dari {mute_move_delay // 60} menit."
                    )
                    embed.set_footer(text=f"id: {member.id}")
                    await log_channel.send(embed=embed)
    except asyncio.CancelledError:
        print(f"[info] timer server mute untuk {member.display_name} dibatalkan.")
    except Exception as e:
        print(f"[error] gagal memindahkan {member.display_name} karena server mute: {e}")
    finally:
        if member.id in mute_tasks:
            del mute_tasks[member.id]

async def move_if_still_self_muted(member: discord.Member):
    try:
        await asyncio.sleep(mute_move_delay)
        if member.voice and member.voice.self_mute and member.voice.channel.id != afk_channel_id:
            if member.bot:
                print(f"[info] bot '{member.display_name}' terdeteksi self-mute, tapi tidak dipindahkan.")
                return
            afk_channel = member.guild.get_channel(afk_channel_id)
            if afk_channel:
                await member.move_to(afk_channel, reason="terlalu lama mematikan mic (self-mute).")
                print(f"[info] member {member.display_name} dipindahkan ke afk karena self-mute.")
                
                log_channel = bot.get_channel(moveall_log_channel_id)
                if log_channel:
                    embed = discord.Embed(
                        title="📢 laporan auto move (self-mute)",
                        description=f"{member.mention} telah dipindahkan ke channel afk.",
                        color=discord.Color.dark_grey(),
                        timestamp=discord.utils.utcnow()
                    )
                    embed.add_field(
                        name="alasan",
                        value=f"self-mute (mematikan mic) lebih dari {mute_move_delay // 60} menit."
                    )
                    embed.set_footer(text=f"id: {member.id}")
                    await log_channel.send(embed=embed)
    except asyncio.CancelledError:
        print(f"[info] timer self-mute untuk {member.display_name} dibatalkan.")
    except Exception as e:
        print(f"[error] gagal memindahkan {member.display_name} karena self-mute: {e}")
    finally:
        if member.id in self_mute_tasks:
            del self_mute_tasks[member.id]

async def reset_counter(uid):
    await asyncio.sleep(reset_time)
    if uid in reset_tasks:
        vc_activity_counter[uid] = 0
        reset_tasks.pop(uid, None)
        print(f"[reset] counter spam direset untuk user id {uid}")

# --- 🚀 EVENT BOT 🚀 ---
@bot.event
async def on_ready():
    print(f"✅ bot {bot.user} (nilou) is online!")
    try:
        synced = await bot.tree.sync()
        print(f"📌 {len(synced)} slash command telah disinkronkan.")
    except Exception as e:
        print(f"[error] gagal sinkronisasi command: {e}")

@bot.event
async def on_voice_state_update(member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
    if before.channel and before.channel.id in temporary_channels and len(before.channel.members) == 0:
        await before.channel.delete(); temporary_channels.remove(before.channel.id)
        print(f"[info] vc {before.channel.name} dihapus.")

    # Server mute detection
    if not before.mute and after.mute:
        task = asyncio.create_task(move_if_still_muted(member))
        mute_tasks[member.id] = task
    if (before.mute and not after.mute) or (after.channel is None):
        if member.id in mute_tasks:
            mute_tasks[member.id].cancel()
    
    # Self-mute detection (member mematikan mic sendiri)
    if not before.self_mute and after.self_mute:
        task = asyncio.create_task(move_if_still_self_muted(member))
        self_mute_tasks[member.id] = task
    if (before.self_mute and not after.self_mute) or (after.channel is None):
        if member.id in self_mute_tasks:
            self_mute_tasks[member.id].cancel()

    if before.channel != after.channel:
        user_id = member.id
        vc_activity_counter[user_id] += 1
        print(f"[debug] {member.display_name} spam count = {vc_activity_counter[user_id]}")
        if user_id not in reset_tasks:
            task = asyncio.create_task(reset_counter(user_id))
            reset_tasks[user_id] = task
        if vc_activity_counter[user_id] >= threshold:
            try:
                if member.bot: return
                until = discord.utils.utcnow() + timedelta(seconds=timeout_duration)
                await member.timeout(until, reason="spam keluar-masuk voice channel")
                warning_channel = bot.get_channel(warning_channel_id)
                if warning_channel:
                    embed = discord.Embed(title="🚨 peringatan otomatis: timeout", description=f"anda **{member.display_name}** telah di karena kan melakukan spam keluar-masuk voice channel, don't do that again or u will get surat cinta dari admin.", color=discord.Color.orange(), timestamp=discord.utils.utcnow())
                    embed.add_field(name="member", value=member.mention, inline=True)
                    embed.add_field(name="durasi timeout", value=f"{timeout_duration} detik", inline=True)
                    embed.set_thumbnail(url=member.display_avatar.url)
                    embed.set_footer(text=f"sistem moderasi otomatis | id: {member.id}")
                    await warning_channel.send(embed=embed)
                vc_activity_counter[user_id] = 0
                if user_id in reset_tasks: reset_tasks[user_id].cancel()
            except Exception as e:
                print(f"[error] gagal memberikan timeout kepada {member.display_name}: {e}")

# --- 💻 SLASH COMMANDS 💻 ---
server_group = app_commands.Group(name="server", description="perintah untuk manajemen server.")
@server_group.command(name="lockdown", description="mengunci semua channel teks di server.")
@app_commands.checks.has_permissions(administrator=True)
async def server_lockdown(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True, thinking=True)
    everyone_role = interaction.guild.default_role
    locked_channels = 0
    for channel in interaction.guild.text_channels:
        try:
            overwrite = channel.overwrites_for(everyone_role)
            overwrite.send_messages = False
            await channel.set_permissions(everyone_role, overwrite=overwrite, reason=f"server lockdown oleh {interaction.user}")
            locked_channels += 1; await asyncio.sleep(0.5)
        except Exception: continue
    await interaction.followup.send(f"🔒 **{locked_channels}** channel teks telah dikunci.", ephemeral=True)
    log_channel = bot.get_channel(lockdown_log_channel_id)
    if log_channel:
        embed = discord.Embed(title="🚨 laporan lockdown server", description="semua channel teks telah dikunci.", color=discord.Color.red(), timestamp=discord.utils.utcnow())
        embed.add_field(name="admin/moderator", value=interaction.user.mention, inline=False)
        embed.set_footer(text=f"id: {interaction.user.id}")
        await log_channel.send(embed=embed)

@server_group.command(name="unlock", description="membuka kunci semua channel teks, kecuali yang di daftar pengecualian.")
@app_commands.checks.has_permissions(administrator=True)
async def server_unlock(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True, thinking=True)
    everyone_role, unlocked_channels, skipped_channels = interaction.guild.default_role, 0, 0
    for channel in interaction.guild.text_channels:
        if channel.id in unlock_exclusion_ids or (channel.category and channel.category.id in unlock_exclusion_ids):
            skipped_channels += 1; continue
        try:
            overwrite = channel.overwrites_for(everyone_role)
            overwrite.send_messages = None
            await channel.set_permissions(everyone_role, overwrite=overwrite, reason=f"server unlock oleh {interaction.user}")
            unlocked_channels += 1; await asyncio.sleep(0.5)
        except Exception: continue
    await interaction.followup.send(f"🔓 **{unlocked_channels}** channel teks telah dibuka.\n⏭️ **{skipped_channels}** channel dilewati.", ephemeral=True)
    log_channel = bot.get_channel(lockdown_log_channel_id)
    if log_channel:
        embed = discord.Embed(title="✅ laporan unlock server", description="semua channel teks (kecuali yang dikecualikan) telah dibuka.", color=discord.Color.green(), timestamp=discord.utils.utcnow())
        embed.add_field(name="admin/moderator", value=interaction.user.mention, inline=False)
        embed.add_field(name="info", value=f"{unlocked_channels} dibuka, {skipped_channels} dilewati.", inline=False)
        embed.set_footer(text=f"id: {interaction.user.id}")
        await log_channel.send(embed=embed)
bot.tree.add_command(server_group)

@bot.tree.command(name="createvc", description="membuat voice channel sementara.")
@app_commands.describe(nama="nama tambahan untuk voice channel (opsional)")
async def createvc(interaction: discord.Interaction, nama: str = None):
    guild = interaction.guild
    category = guild.get_channel(category_id)
    if not category: return await interaction.response.send_message("❌ kategori tidak ditemukan.", ephemeral=True)
    channel_name = f"{interaction.user.display_name}'s {nama}" if nama else f"{interaction.user.display_name}'s room"
    channel = await guild.create_voice_channel(name=channel_name, category=category)
    temporary_channels.add(channel.id)
    await interaction.response.send_message(f"✅ voice channel **{channel_name}** berhasil dibuat di kategori **{category.name}**!\n👉 akan otomatis terhapus jika kosong.", ephemeral=True)

@bot.tree.command(name="disconnectall", description="disconnect semua member dari sebuah voice channel.")
@app_commands.describe(channel="pilih voice channel target.", reason="alasan disconnect (opsional).")
@app_commands.checks.has_permissions(move_members=True)
async def disconnectall(interaction: discord.Interaction, channel: discord.VoiceChannel, reason: str = "dikeluarkan oleh admin."):
    await interaction.response.defer(ephemeral=True)
    if not channel.members: return await interaction.followup.send(f"❌ tidak ada member di voice channel {channel.mention}.", ephemeral=True)
    disconnected_count, skipped_members = 0, []
    members_to_disconnect = list(channel.members)
    for member in members_to_disconnect:
        if member.id == interaction.user.id or member.bot or member.guild_permissions.administrator or interaction.guild.me.top_role <= member.top_role:
            skipped_members.append(member.mention); continue
        try:
            await member.move_to(None, reason=reason); disconnected_count += 1; await asyncio.sleep(0.5)
        except Exception: skipped_members.append(member.mention)
    report_embed = discord.Embed(title="laporan disconnect massal", color=discord.Color.green())
    report_embed.add_field(name="channel target", value=channel.mention, inline=False)
    report_embed.add_field(name="hasil", value=f"✅ **{disconnected_count}** member berhasil di-disconnect.", inline=False)
    if skipped_members:
        report_embed.add_field(name="gagal / dilewati", value=", ".join(skipped_members), inline=False); report_embed.color = discord.Color.orange()
    await interaction.followup.send(embed=report_embed, ephemeral=True)
    log_channel = bot.get_channel(moveall_log_channel_id)
    if log_channel:
        log_embed = discord.Embed(title="laporan penggunaan /disconnectall", description="sebuah tindakan disconnect massal telah dilakukan.", color=discord.Color.red(), timestamp=discord.utils.utcnow())
        log_embed.add_field(name="admin/moderator", value=interaction.user.mention, inline=True)
        log_embed.add_field(name="channel target", value=channel.mention, inline=True)
        log_embed.add_field(name="jumlah", value=f"{disconnected_count} member", inline=False)
        log_embed.set_footer(text=f"id: {interaction.user.id}")
        await log_channel.send(embed=log_embed)

@bot.tree.command(name="modlog", description="melihat riwayat moderasi seorang member.")
@app_commands.describe(member="pilih member yang akan diperiksa.")
@app_commands.checks.has_permissions(moderate_members=True)
async def modlog(interaction: discord.Interaction, member: discord.Member):
    await interaction.response.defer(ephemeral=True)
    log_channel = bot.get_channel(warning_channel_id)
    if not log_channel: return await interaction.followup.send("❌ channel log tidak ditemukan.", ephemeral=True)
    history = []
    async for message in log_channel.history(limit=200):
        if message.author.id == bot.user.id and message.embeds:
            embed = message.embeds[0]
            if str(member.id) in (embed.footer.text or "") or f"<@{member.id}>" in (embed.fields[0].value if embed.fields else ""):
                 history.append(f"- **{embed.title}** (<t:{int(message.created_at.timestamp())}:R>)")
    if not history: return await interaction.followup.send(f"tidak ditemukan riwayat moderasi untuk **{member.display_name}**.", ephemeral=True)
    embed = discord.Embed(title=f"riwayat moderasi untuk {member.display_name}", description="\n".join(history), color=discord.Color.yellow())
    await interaction.followup.send(embed=embed, ephemeral=True)

@bot.tree.command(name="moveall", description="memindahkan semua member dari satu voice channel ke channel lain.")
@app_commands.describe(dari_channel="pilih voice channel asal.", ke_channel="pilih voice channel tujuan.")
@app_commands.checks.has_permissions(move_members=True)
async def moveall(interaction: discord.Interaction, dari_channel: discord.VoiceChannel, ke_channel: discord.VoiceChannel):
    await interaction.response.defer(ephemeral=True)
    if dari_channel.id == ke_channel.id: return await interaction.followup.send("❌ channel asal dan tujuan tidak boleh sama.", ephemeral=True)
    if not dari_channel.members: return await interaction.followup.send(f"❌ tidak ada member di voice channel {dari_channel.mention}.", ephemeral=True)
    moved_count, failed_members = 0, []
    members_to_move = list(dari_channel.members)
    for member in members_to_move:
        try:
            await member.move_to(ke_channel); moved_count += 1; await asyncio.sleep(0.5)
        except Exception: failed_members.append(member.mention)
    report_embed = discord.Embed(title="laporan pemindahan member", color=discord.Color.green())
    report_embed.add_field(name="dari channel", value=dari_channel.mention, inline=True)
    report_embed.add_field(name="ke channel", value=ke_channel.mention, inline=True)
    report_embed.add_field(name="hasil", value=f"✅ **{moved_count}** member berhasil dipindahkan.", inline=False)
    if failed_members:
        report_embed.add_field(name="gagal dipindahkan", value=", ".join(failed_members), inline=False); report_embed.color = discord.Color.orange()
    await interaction.followup.send(embed=report_embed, ephemeral=True)
    log_channel = bot.get_channel(moveall_log_channel_id)
    if log_channel:
        log_embed = discord.Embed(title="laporan penggunaan /moveall", description="sebuah tindakan pemindahan massal telah dilakukan.", color=discord.Color.blue(), timestamp=discord.utils.utcnow())
        log_embed.add_field(name="admin/moderator", value=interaction.user.mention, inline=False)
        log_embed.add_field(name="dari channel", value=dari_channel.mention, inline=True)
        log_embed.add_field(name="ke channel", value=ke_channel.mention, inline=True)
        log_embed.add_field(name="jumlah dipindahkan", value=f"{moved_count} member", inline=False)
        log_embed.set_footer(text=f"id: {interaction.user.id}")
        await log_channel.send(embed=log_embed)

@bot.tree.command(name="summon", description="mengirim undangan ke member atau role untuk bergabung ke voice channel.")
@app_commands.describe(voice_channel="pilih voice channel tujuan.", target="pilih member atau role yang akan diundang.", pesan="pesan undangan (opsional).")
@app_commands.checks.has_permissions(mention_everyone=True)
async def summon(interaction: discord.Interaction, voice_channel: discord.VoiceChannel, target: typing.Union[discord.Member, discord.Role], pesan: str = None):
    await interaction.response.defer(ephemeral=True)
    mention_text = target.mention
    embed = discord.Embed(title="🔔 panggilan berkumpul!", description=f"{mention_text}, anda dipanggil oleh {interaction.user.mention} untuk bergabung ke voice channel.", color=discord.Color.blue())
    if pesan: embed.add_field(name="pesan", value=pesan, inline=False)
    embed.add_field(name="klik untuk bergabung", value=voice_channel.mention, inline=False)
    embed.set_footer(text=f"panggilan dari: {interaction.user.name}")
    try:
        await interaction.channel.send(content=mention_text, embed=embed)
        await interaction.followup.send(f"✅ undangan summon telah dikirim ke {interaction.channel.mention}.", ephemeral=True)
        log_channel = bot.get_channel(moveall_log_channel_id)
        if log_channel:
            log_embed = discord.Embed(title="laporan penggunaan /summon", description="sebuah panggilan /summon telah dilakukan.", color=discord.Color.cyan(), timestamp=discord.utils.utcnow())
            log_embed.add_field(name="admin/moderator", value=interaction.user.mention, inline=True)
            log_embed.add_field(name="target summon", value=target.mention, inline=True)
            log_embed.add_field(name="tujuan voice channel", value=voice_channel.mention, inline=False)
            log_embed.set_footer(text=f"id: {interaction.user.id}")
            await log_channel.send(embed=log_embed)
    except Exception as e: await interaction.followup.send(f"❌ gagal mengirim undangan: {e}", ephemeral=True)

@bot.tree.command(name="timeout", description="memberikan timeout kepada member.")
@app_commands.describe(user="pilih member yang akan di-timeout", seconds="durasi dalam detik")
@app_commands.checks.has_permissions(moderate_members=True)
async def timeout(interaction: discord.Interaction, user: discord.Member, seconds: int):
    try:
        until = discord.utils.utcnow() + timedelta(seconds=seconds)
        await user.timeout(until, reason=f"timeout manual oleh {interaction.user.display_name}")
        await interaction.response.send_message(f"⏳ **{user.display_name}** telah di-timeout selama **{seconds} detik**.", ephemeral=True)
    except Exception as e: await interaction.response.send_message(f"❌ gagal memberikan timeout: {e}", ephemeral=True)

@bot.tree.command(name="timeoutcategory", description="memberikan timeout ke semua member di sebuah kategori.")
@app_commands.describe(category="pilih kategori yang akan di-timeout.", seconds="durasi timeout dalam satuan detik.", reason="alasan timeout (opsional).")
@app_commands.checks.has_permissions(moderate_members=True)
async def timeoutcategory(interaction: discord.Interaction, category: discord.CategoryChannel, seconds: int, reason: str = "timeout massal oleh admin."):
    await interaction.response.defer(ephemeral=True)
    all_members = [member for channel in category.voice_channels for member in channel.members]
    members_to_timeout = list(set(all_members))
    if not members_to_timeout: return await interaction.followup.send(f"❌ tidak ada member di kategori **{category.name}**.")
    timed_out_members, skipped_members = [], []
    until = discord.utils.utcnow() + timedelta(seconds=seconds)
    for member in members_to_timeout:
        if member.id == interaction.user.id or member.bot or member.guild_permissions.administrator or interaction.guild.me.top_role <= member.top_role:
            skipped_members.append(member); continue
        try:
            await member.timeout(until, reason=reason); timed_out_members.append(member); await asyncio.sleep(0.5)
        except Exception: skipped_members.append(member)
    report_embed = discord.Embed(title="laporan timeout kategori", description=f"tindakan telah selesai dijalankan di kategori **{category.name}**.", color=discord.Color.green() if timed_out_members else discord.Color.red())
    report_embed.add_field(name="hasil", value=f"✅ **{len(timed_out_members)}** member berhasil di-timeout.\n⏭️ **{len(skipped_members)}** member dilewati.", inline=False)
    await interaction.followup.send(embed=report_embed)
    info_channel = bot.get_channel(warning_channel_id)
    if info_channel:
        info_embed = discord.Embed(title="laporan penggunaan /timeoutcategory", description=f"sebuah tindakan timeout massal telah dilakukan.", color=discord.Color.yellow(), timestamp=discord.utils.utcnow())
        info_embed.add_field(name="admin/moderator", value=interaction.user.mention, inline=True)
        info_embed.add_field(name="kategori target", value=category.name, inline=True)
        info_embed.add_field(name="durasi", value=f"{seconds} detik", inline=True)
        info_embed.add_field(name="hasil", value=f"**{len(timed_out_members)}** di-timeout, **{len(skipped_members)}** dilewati.", inline=False)
        info_embed.set_footer(text=f"id: {interaction.user.id}")
        await info_channel.send(embed=info_embed)

@bot.tree.command(name="userinfo", description="menampilkan informasi detail tentang seorang member.")
@app_commands.describe(member="pilih member yang ingin dilihat informasinya.")
async def userinfo(interaction: discord.Interaction, member: discord.Member):
    await interaction.response.defer(ephemeral=True)
    log_channel = bot.get_channel(userinfo_log_channel_id)
    if not log_channel: return await interaction.followup.send("❌ channel log tidak ditemukan. periksa `userinfo_log_channel_id`.", ephemeral=True)
    embed = discord.Embed(title=f"informasi untuk {member.name}", description=f"berikut adalah detail dari {member.mention}", color=member.top_role.color if member.roles else discord.Color.default(), timestamp=discord.utils.utcnow())
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.add_field(name="nama panggilan", value=member.display_name, inline=True)
    embed.add_field(name="id pengguna", value=member.id, inline=True)
    embed.add_field(name="akun dibuat pada", value=f"<t:{int(member.created_at.timestamp())}:f>", inline=False)
    if member.joined_at: embed.add_field(name="bergabung pada server", value=f"<t:{int(member.joined_at.timestamp())}:f>", inline=False)
    roles = [role.mention for role in member.roles if role.name != "@everyone"]
    if roles: embed.add_field(name=f"role ({len(roles)})", value=" ".join(roles), inline=False)
    else: embed.add_field(name="role", value="tidak memiliki role.", inline=False)
    embed.set_footer(text=f"info diminta oleh: {interaction.user.name}")
    try:
        await log_channel.send(embed=embed)
        await interaction.followup.send(f"✅ informasi untuk **{member.name}** telah dikirim ke {log_channel.mention}.", ephemeral=True)
    except Exception as e: await interaction.followup.send(f"❌ gagal mengirim informasi: {e}", ephemeral=True)

@bot.tree.command(name="help", description="tampilkan semua perintah dan fitur bot.")
async def help_command(interaction: discord.Interaction):
    reset_minutes, timeout_minutes, afk_minutes = reset_time / 60, timeout_duration / 60, mute_move_delay / 60
    embed = discord.Embed(title="📜 daftar perintah & fitur bot", description="berikut adalah semua fitur yang tersedia:", color=discord.Color.from_rgb(255, 173, 192))
    embed.add_field(name="🛠️ voice channel sementara", value="`/createvc [nama]` → membuat voice channel sementara.", inline=False)
    embed.add_field(name="🛡️ manajemen & moderasi", value=("`/timeout @member <detik>` → timeout satu member.\n"
                                                                  "`/timeoutcategory #kategori <detik>` → timeout semua member di satu kategori.\n"
                                                                  "`/moveall #dari_channel #ke_channel` → memindahkan semua member dari satu vc ke vc lain.\n"
                                                                  "`/disconnectall #channel` → disconnect semua member dari sebuah voice channel.\n"
                                                                  "`/server lockdown` & `/server unlock` → mengunci/membuka semua channel teks."), inline=False)
    embed.add_field(name="ℹ️ utilitas", value="`/userinfo @member` → melihat informasi detail tentang member.\n"
                                           "`/modlog @member` → melihat riwayat moderasi seorang member.\n"
                                           "`/summon #voice_channel @target` → mengundang member/role ke voice channel.", inline=False)
    embed.add_field(name="⚙️ sistem otomatis", value=f"• **anti-spam**: timeout **{timeout_minutes:.1f} menit** jika member keluar-masuk vc lebih dari **{threshold}** kali dalam **{reset_minutes:.1f} menit**.\n"
                                                    f"• **anti-afk (self-mute)**: memindahkan member yang *mematikan mic* selama **{afk_minutes:.0f} menit** ke channel afk.", inline=False)
    embed.set_footer(text="bot nilou")
    await interaction.response.send_message(embed=embed, ephemeral=True)

# --- JALANKAN BOT ---
bot.run("MTQzNjYzMDA3NzM4NjM5NTc2OQ.GtCDvt.lD7FGLPdWCpODwffpkJQfr6nKy6U4NFvvTy5O4")
