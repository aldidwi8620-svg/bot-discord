import discord
from discord.ext import commands
from discord import app_commands
import asyncio
from collections import defaultdict
from datetime import timedelta

# ================== CONFIG ==================
CATEGORY_ID = 1378355159746351144  # kategori untuk Furina VC
THRESHOLD = 5           # berapa kali join/leave untuk Nilou
RESET_TIME = 60         # hitung dalam detik (reset counter)
TIMEOUT_DURATION = 60   # berapa lama timeout (detik)
# ============================================

# ========== BOT FURINA ==========
intents_furina = discord.Intents.default()
intents_furina.guilds = True
intents_furina.voice_states = True
intents_furina.members = True

furina = commands.Bot(command_prefix="!", intents=intents_furina)
temporary_channels = set()

@furina.event
async def on_ready():
    print(f"✅ Furina {furina.user} is online!")
    try:
        synced = await furina.tree.sync()
        print(f"📌 Furina slash command sinkron: {len(synced)}")
    except Exception as e:
        print(f"[ERROR] Furina gagal sync command: {e}")

@furina.tree.command(name="createvc", description="Create a temporary voice channel")
@app_commands.describe(nama="Additional name for voice channel (opsional)")
async def createvc(interaction: discord.Interaction, nama: str = None):
    guild = interaction.guild
    category = guild.get_channel(CATEGORY_ID)

    if category is None:
        await interaction.response.send_message("❌ Category not found.", ephemeral=True)
        return

    if nama:
        channel_name = f"{interaction.user.display_name}'s {nama}"
    else:
        channel_name = f"{interaction.user.display_name}'s Room"

    channel = await guild.create_voice_channel(name=channel_name, category=category)
    temporary_channels.add(channel.id)

    await interaction.response.send_message(
        f"✅ Voice channel **{channel_name}** sudah dibuat di kategori **{category.name}**!\n"
        f"👉 Akan otomatis dihapus jika kosong.",
        ephemeral=True
    )

@furina.event
async def on_voice_state_update(member, before, after):
    if before.channel and before.channel.id in temporary_channels:
        if len(before.channel.members) == 0:
            await before.channel.delete()
            temporary_channels.remove(before.channel.id)

@furina.tree.command(name="helpfurina", description="Show all available Furina bot commands")
async def helpfurina(interaction: discord.Interaction):
    help_text = (
        "**🎶 Furina Bot Command List 🎶**\n\n"
        "📌 `/createvc [name]` → Create a temporary voice channel. "
        "Channel akan dihapus otomatis saat kosong.\n\n"
        "ℹ️ Gunakan `/helpfurina` untuk melihat menu ini lagi."
    )
    await interaction.response.send_message(help_text, ephemeral=True)

# ========== BOT NILOU ==========
intents_nilou = discord.Intents.default()
intents_nilou.guilds = True
intents_nilou.voice_states = True
intents_nilou.members = True

nilou = commands.Bot(command_prefix="!", intents=intents_nilou)
vc_activity_counter = defaultdict(int)
reset_tasks = {}

@nilou.event
async def on_ready():
    print(f"✅ Nilou {nilou.user} is online!")
    try:
        synced = await nilou.tree.sync()
        print(f"📌 Nilou slash commands synced: {len(synced)}")
    except Exception as e:
        print(f"[ERROR] Nilou gagal sync commands: {e}")

@nilou.event
async def on_voice_state_update(member, before, after):
    if before.channel != after.channel:
        vc_activity_counter[member.id] += 1

        if member.id not in reset_tasks:
            async def reset_counter(user_id):
                await asyncio.sleep(RESET_TIME)
                vc_activity_counter[user_id] = 0
                reset_tasks.pop(user_id, None)
            task = nilou.loop.create_task(reset_counter(member.id))
            reset_tasks[member.id] = task

        if vc_activity_counter[member.id] >= THRESHOLD:
            try:
                until = discord.utils.utcnow() + timedelta(seconds=TIMEOUT_DURATION)
                await member.timeout(until, reason="Excessive VC join/leave spam")
                vc_activity_counter[member.id] = 0
            except Exception as e:
                print(f"[ERROR] Gagal timeout {member.display_name}: {e}")

@nilou.tree.command(name="helpvc", description="Show the available voice moderation commands")
async def helpvc(interaction: discord.Interaction):
    help_text = (
        "**Voice Moderation Commands**\n"
        "📌 `/helpvc` → Show this command list.\n"
        "🔨 `/timeout @user <seconds>` → Timeout a member manually.\n\n"
        f"👁️ Otomatis: Jika user join/leave lebih dari {THRESHOLD} kali dalam {RESET_TIME} detik, "
        f"akan di-timeout selama {TIMEOUT_DURATION} detik.\n"
    )
    await interaction.response.send_message(help_text, ephemeral=True)

@nilou.tree.command(name="timeout", description="Timeout a member manually")
@app_commands.describe(user="Select the member to timeout", seconds="Duration in seconds")
async def timeout(interaction: discord.Interaction, user: discord.Member, seconds: int):
    try:
        until = discord.utils.utcnow() + timedelta(seconds=seconds)
        await user.timeout(until, reason=f"Manual timeout by {interaction.user.display_name}")
        await interaction.response.send_message(
            f"⏳ {user.display_name} sudah di-timeout selama {seconds} detik.",
            ephemeral=True
        )
    except Exception as e:
        await interaction.response.send_message(
            f"❌ Gagal timeout {user.display_name}: {e}",
            ephemeral=True
        )

# ========== JALANKAN KEDUA BOT ==========
async def main():
    await asyncio.gather(
        furina.start("MTQxNDE4MjY5NDIyMDQ2NDIwOQ.GPll9q.1hIN4JbtFgYnFrJN91JS6wNgCaZG9yKzYPPwOE"),  # ganti dengan env var di Render
        nilou.start("MTQxNDI0MDE0OTUzNzAzNDMzMA.GsaOrC.4AjeoePa2QzUpfxERq1scOIXcYEnKCxPsG9S1A")
    )

if __name__ == "__main__":
    asyncio.run(main())