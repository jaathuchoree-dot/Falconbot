import discord
from discord.ext import commands
from datetime import datetime, timedelta
import json
import os
import asyncio

# ---------- Bot Setup ----------
intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)

# ---------- XP / Level Storage ----------
if not os.path.exists("levels.json"):
    with open("levels.json", "w") as f:
        json.dump({}, f)

def get_data():
    with open("levels.json", "r") as f:
        return json.load(f)

def save_data(data):
    with open("levels.json", "w") as f:
        json.dump(data, f, indent=4)

def xp_for_level(level):
    return 100 * level  # XP needed increases per level

# ---------- Bot Ready ----------
@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user}")
    await bot.change_presence(activity=discord.Game(name="FalconBot 💫"))

# ---------- XP per Message ----------
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    data = get_data()
    user_id = str(message.author.id)

    if user_id not in data:
        data[user_id] = {"xp": 0, "level": 1}

    data[user_id]["xp"] += 5  # XP per message

    level = data[user_id]["level"]
    needed_xp = xp_for_level(level)

    while data[user_id]["xp"] >= needed_xp:
        data[user_id]["xp"] -= needed_xp
        data[user_id]["level"] += 1
        await message.channel.send(f"🎉 {message.author.mention} leveled up to **Level {data[user_id]['level']}!**")
        needed_xp = xp_for_level(data[user_id]["level"])

    save_data(data)
    await bot.process_commands(message)

# ---------- Commands ----------
@bot.command()
async def ping(ctx):
    latency = round(bot.latency * 1000)
    await ctx.send(f"🏓 Pong! **{latency}ms**")

@bot.command()
async def say(ctx, *, message):
    await ctx.message.delete()
    await ctx.send(message)

@bot.command()
async def level(ctx, member: discord.Member = None):
    member = member or ctx.author
    data = get_data()
    user_id = str(member.id)

    if user_id not in data:
        await ctx.send(f"{member.display_name} has no XP yet.")
        return

    xp = data[user_id]["xp"]
    level = data[user_id]["level"]
    await ctx.send(f"💠 {member.display_name} — Level **{level}** | XP: **{xp}/{xp_for_level(level)}**")

@bot.command()
async def serverinfo(ctx):
    guild = ctx.guild
    humans = sum(1 for m in guild.members if not m.bot)
    bots = guild.member_count - humans

    embed = discord.Embed(
        title=f"Server Info — {guild.name}",
        color=discord.Color.blue(),
        timestamp=datetime.utcnow()
    )
    embed.set_thumbnail(url=guild.icon.url if guild.icon else None)
    embed.add_field(name="Owner", value=guild.owner, inline=True)
    embed.add_field(name="Members", value=f"👤 {humans} | 🤖 {bots}", inline=True)
    embed.add_field(name="Roles", value=len(guild.roles), inline=True)
    embed.add_field(name="Channels", value=f"💬 {len(guild.text_channels)} | 🔊 {len(guild.voice_channels)}", inline=True)
    embed.add_field(name="Boosts", value=f"{guild.premium_subscription_count}", inline=True)
    await ctx.send(embed=embed)

# ---------- Moderation ----------
@bot.command()
@commands.has_permissions(manage_messages=True)
async def purge(ctx, amount: int):
    if amount < 1:
        await ctx.send("❌ Must delete at least 1 message.")
        return
    deleted = await ctx.channel.purge(limit=amount)
    confirm = await ctx.send(f"🧹 Deleted {len(deleted)} messages.")
    await confirm.delete(delay=3)

@bot.command()
@commands.has_permissions(manage_roles=True)
async def mute(ctx, member: discord.Member, *, reason=None):
    mute_role = discord.utils.get(ctx.guild.roles, name="Muted")
    if not mute_role:
        mute_role = await ctx.guild.create_role(name="Muted")
        for channel in ctx.guild.channels:
            await channel.set_permissions(mute_role, speak=False, send_messages=False, add_reactions=False)
    await member.add_roles(mute_role, reason=reason)
    await ctx.send(f"🔇 {member.mention} has been muted. Reason: {reason}")

@bot.command()
@commands.has_permissions(manage_roles=True)
async def unmute(ctx, member: discord.Member, *, reason=None):
    mute_role = discord.utils.get(ctx.guild.roles, name="Muted")
    if mute_role in member.roles:
        await member.remove_roles(mute_role, reason=reason)
        await ctx.send(f"🔊 {member.mention} has been unmuted.")
    else:
        await ctx.send("❌ That user is not muted.")

@bot.command()
@commands.has_permissions(moderate_members=True)
async def timeout(ctx, member: discord.Member, duration: int, unit: str = "m", *, reason=None):
    unit = unit.lower()
    units = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    if unit not in units:
        await ctx.send("Use s, m, h, or d for time units.")
        return
    seconds = duration * units[unit]
    until = discord.utils.utcnow() + timedelta(seconds=seconds)
    try:
        await member.timeout(until, reason=reason)
        await ctx.send(f"⏳ {member.mention} timed out for {duration}{unit}.")
    except Exception as e:
        await ctx.send(f"⚠️ Failed: {e}")

# ---------- VC Commands ----------
@bot.command()
async def join(ctx):
    if ctx.author.voice:
        channel = ctx.author.voice.channel
        if ctx.voice_client:
            await ctx.voice_client.move_to(channel)
        else:
            await channel.connect()
        await ctx.send(f"✅ Joined {channel.name}.")
    else:
        await ctx.send("❌ You’re not in a VC!")

@bot.command()
async def leave(ctx):
    if ctx.voice_client:
        await ctx.voice_client.disconnect()
        await ctx.send("👋 Left the voice channel.")
    else:
        await ctx.send("❌ I’m not in a VC.")

@bot.command()
@commands.has_permissions(moderate_members=True)
async def vctimeout(ctx, member: discord.Member, duration: int, unit: str = "m", *, reason=None):
    units = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    if unit not in units:
        await ctx.send("Use s, m, h, or d.")
        return
    try:
        await member.edit(mute=True)
        await ctx.send(f"🔇 Muted {member.mention} in VC for {duration}{unit}.")
        await asyncio.sleep(duration * units[unit])
        await member.edit(mute=False)
        await ctx.send(f"🔊 {member.mention} unmuted in VC.")
    except Exception as e:
        await ctx.send(f"Error: {e}")

# ---------- Error Handling ----------
@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("🚫 You don’t have permission for that.")
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("⚠️ Missing arguments.")
    else:
        await ctx.send(f"⚠️ Error: {error}")

# ---------- Run ----------
bot.run(os.getenv("MTQzMTU0Nzk3MzAwMjcyMzQwMA.GD-t4P.2mYrzWzDRYI5KPhsdGjyOfTjFp9R5zvbePZ6Fc"))
