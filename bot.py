# -*- coding: utf-8 -*-
# ============================================================================
#   SABBIR XYZ GLORY BOT — Premium Telegram Bot
#   Integrates with: guest_generator.py (account creation) + app.py (glory engine)
#   Deploy: Railway | Owner: SABBIR_XYZ
# ============================================================================

import os, sys, time, random, string, asyncio, logging, io, traceback
from datetime import datetime
from typing import Optional, Dict, List, Any

try:
    import uvloop
    uvloop.install()
except Exception:
    pass

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler,
    ContextTypes, filters,
)
from telegram.constants import ParseMode, ChatMemberStatus
import aiosqlite

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("SABBIR")
logging.getLogger("httpx").setLevel(logging.WARNING)

# ============================================================================
# CONFIG
# ============================================================================
BOT_TOKEN   = os.getenv("BOT_TOKEN", "9157705448:AAETgwE3xyBVkLJqtjCmUOw88dK9n4PkUpQ")
BOT_USERNAME = os.getenv("BOT_USERNAME", "ZX_GUILD_GLORY_BOT").lstrip("@")
BUY_COUPON_URL = os.getenv("BUY_COUPON_URL", "https://t.me/SABBIR_XYZ10")

ADMIN_IDS = {8752830051}
for x in os.getenv("EXTRA_ADMIN_IDS", "").split(","):
    if x.strip().isdigit():
        ADMIN_IDS.add(int(x.strip()))

CHANNELS = [
    {"id": "@dev_xyz1",    "name": "DEV XYZ",     "url": "https://t.me/dev_xyz1"},
    {"id": "@sabbirxyz20", "name": "SABBIR XYZ",  "url": "https://t.me/sabbirxyz20"},
    {"id": "@sell_root",   "name": "SELL ROOT",   "url": "https://t.me/sell_root"},
]

CREDITS_PER_LAUNCH = int(os.getenv("CREDITS_PER_LAUNCH", "4"))
REFER_BONUS        = int(os.getenv("REFER_BONUS", "1"))

_data_dir = "/data" if os.path.isdir("/data") else os.path.dirname(os.path.abspath(__file__))
DB_PATH   = os.getenv("DB_PATH", os.path.join(_data_dir, "sabbir_glory.db"))

# ============================================================================
# GLORY ENGINE IMPORT (app.py + br_engine.py) — graceful fallback
# ============================================================================
GLORY_ENGINE_READY = False
glory_bot_state    = None
glory_account_loop = None
try:
    from app import bot_state as glory_bot_state          # noqa
    from app import account_loop_guest as glory_account_loop  # noqa
    GLORY_ENGINE_READY = True
    log.info("[ENGINE] app.py glory engine loaded successfully.")
except Exception as e:
    log.warning(f"[ENGINE] app.py not importable — account creation only mode: {e}")

try:
    from guest_generator import AccountGenerator           # noqa
    GUEST_GEN_READY = True
    log.info("[GEN] guest_generator.py loaded successfully.")
except Exception as e:
    GUEST_GEN_READY = False
    log.error(f"[GEN] guest_generator.py NOT found: {e}")

# ============================================================================
# PREMIUM FONT HELPER
# ============================================================================
_FONT = {
    'A':'𝗔','B':'𝗕','C':'𝗖','D':'𝗗','E':'𝗘','F':'𝗙','G':'𝗚','H':'𝗛','I':'𝗜','J':'𝗝',
    'K':'𝗞','L':'𝗟','M':'𝗠','N':'𝗡','O':'𝗢','P':'𝗣','Q':'𝗤','R':'𝗥','S':'𝗦','T':'𝗧',
    'U':'𝗨','V':'𝗩','W':'𝗪','X':'𝗫','Y':'𝗬','Z':'𝗭',
    'a':'𝗮','b':'𝗯','c':'𝗰','d':'𝗱','e':'𝗲','f':'𝗳','g':'𝗴','h':'𝗵','i':'𝗶','j':'𝗷',
    'k':'𝗸','l':'𝗹','m':'𝗺','n':'𝗻','o':'𝗼','p':'𝗽','q':'𝗾','r':'𝗿','s':'𝘀','t':'𝘁',
    'u':'𝘂','v':'𝘃','w':'𝘄','x':'𝘅','y':'𝘆','z':'𝘇',
    '0':'𝟬','1':'𝟭','2':'𝟮','3':'𝟯','4':'𝟰','5':'𝟱','6':'𝟲','7':'𝟳','8':'𝟴','9':'𝟵',
}
def F(t) -> str: return ''.join(_FONT.get(c, c) for c in str(t))

SEP = "━━━━━━━━━━━━━━━━━━━━"

# ============================================================================
# DATABASE
# ============================================================================
_init_done = False

async def init_db():
    global _init_done
    if _init_done: return
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            tg_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            credits INTEGER DEFAULT 0,
            referrer_id INTEGER,
            referred_count INTEGER DEFAULT 0,
            launched_count INTEGER DEFAULT 0,
            is_banned INTEGER DEFAULT 0,
            is_admin INTEGER DEFAULT 0,
            joined_at INTEGER,
            refer_credited INTEGER DEFAULT 0,
            last_seen INTEGER
        );
        CREATE TABLE IF NOT EXISTS bot_slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tg_id INTEGER,
            slot_num INTEGER,
            guild_id TEXT,
            region TEXT,
            guest_uid TEXT,
            guest_account_id TEXT,
            guest_nickname TEXT,
            guest_password TEXT,
            status TEXT DEFAULT 'STARTING',
            created_at INTEGER,
            updated_at INTEGER
        );
        CREATE TABLE IF NOT EXISTS coupons (
            code TEXT PRIMARY KEY,
            credits INTEGER,
            max_usage INTEGER,
            used_count INTEGER DEFAULT 0,
            unlimited INTEGER DEFAULT 0,
            created_by INTEGER,
            created_at INTEGER,
            expires_at INTEGER
        );
        CREATE TABLE IF NOT EXISTS coupon_uses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT,
            tg_id INTEGER,
            used_at INTEGER
        );
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        );
        CREATE TABLE IF NOT EXISTS broadcast_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_id INTEGER,
            msg_type TEXT,
            recipients INTEGER,
            sent_at INTEGER
        );
        CREATE INDEX IF NOT EXISTS idx_users_ref ON users(referrer_id);
        CREATE INDEX IF NOT EXISTS idx_slots_tg ON bot_slots(tg_id);
        """)
        await db.commit()
    _init_done = True


async def db_get_user(tg_id: int) -> Optional[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE tg_id = ?", (tg_id,)) as c:
            r = await c.fetchone()
            return dict(r) if r else None


async def db_create_user(tg_id, username, first_name, referrer_id=None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (tg_id,username,first_name,referrer_id,joined_at,last_seen) VALUES (?,?,?,?,?,?)",
            (tg_id, username or "", first_name or "", referrer_id, int(time.time()), int(time.time())),
        )
        await db.commit()


async def db_update_user(tg_id, **fields):
    if not fields: return
    cols = ", ".join(f"{k}=?" for k in fields)
    vals = list(fields.values()) + [tg_id]
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f"UPDATE users SET {cols} WHERE tg_id=?", vals)
        await db.commit()


async def db_add_credits(tg_id, amount):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET credits=credits+? WHERE tg_id=?", (amount, tg_id))
        await db.commit()


async def db_deduct_credits(tg_id, amount) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT credits FROM users WHERE tg_id=?", (tg_id,)) as c:
            r = await c.fetchone()
        if not r or r["credits"] < amount:
            return False
        await db.execute("UPDATE users SET credits=credits-? WHERE tg_id=?", (amount, tg_id))
        await db.commit()
        return True


async def db_credit_referral(referrer_id: int, referred_id: int) -> bool:
    if referrer_id == referred_id: return False
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE tg_id=?", (referrer_id,)) as c:
            ref = await c.fetchone()
        if not ref or ref["is_banned"]: return False
        async with db.execute("SELECT refer_credited FROM users WHERE tg_id=?", (referred_id,)) as c:
            r = await c.fetchone()
        if not r or r["refer_credited"]: return False
        await db.execute("UPDATE users SET refer_credited=1 WHERE tg_id=?", (referred_id,))
        await db.execute(
            "UPDATE users SET referred_count=referred_count+1, credits=credits+? WHERE tg_id=?",
            (REFER_BONUS, referrer_id),
        )
        await db.commit()
        return True


async def db_all_users() -> List[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users ORDER BY joined_at DESC") as c:
            return [dict(r) for r in await c.fetchall()]


async def db_all_user_ids() -> List[int]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT tg_id FROM users WHERE is_banned=0") as c:
            return [r[0] for r in await c.fetchall()]


# ---- Slots ----
async def db_create_slot(tg_id, guild_id, region, account) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT COUNT(*) c FROM bot_slots WHERE tg_id=?", (tg_id,)) as c:
            row = await c.fetchone()
        slot_num = (row["c"] or 0) + 1
        cur = await db.execute(
            """INSERT INTO bot_slots
            (tg_id,slot_num,guild_id,region,guest_uid,guest_account_id,guest_nickname,guest_password,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (tg_id, slot_num, guild_id, region,
             str(account.get("uid", "")), str(account.get("account_id", "")),
             str(account.get("name", "")), str(account.get("password", "")),
             int(time.time()), int(time.time())),
        )
        await db.execute("UPDATE users SET launched_count=launched_count+1 WHERE tg_id=?", (tg_id,))
        await db.commit()
        return cur.lastrowid


async def db_get_slots(tg_id) -> List[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM bot_slots WHERE tg_id=? ORDER BY slot_num", (tg_id,)) as c:
            return [dict(r) for r in await c.fetchall()]


async def db_get_slot(slot_id, tg_id=None) -> Optional[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        if tg_id:
            c = await db.execute("SELECT * FROM bot_slots WHERE id=? AND tg_id=?", (slot_id, tg_id))
        else:
            c = await db.execute("SELECT * FROM bot_slots WHERE id=?", (slot_id,))
        r = await c.fetchone()
        return dict(r) if r else None


async def db_update_slot_status(slot_id, status):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE bot_slots SET status=?, updated_at=? WHERE id=?",
                         (status, int(time.time()), slot_id))
        await db.commit()


# ---- Coupons ----
async def db_create_coupon(code, credits, max_usage, unlimited, admin_id):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """INSERT OR REPLACE INTO coupons (code,credits,max_usage,unlimited,created_by,created_at)
            VALUES (?,?,?,?,?,?)""",
            (code.upper(), credits, max_usage, 1 if unlimited else 0, admin_id, int(time.time())),
        )
        await db.commit()


async def db_redeem_coupon(code, tg_id) -> dict:
    code = code.upper().strip()
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM coupons WHERE code=?", (code,)) as c:
            cc = await c.fetchone()
        if not cc:
            return {"ok": False, "error": "❌ Invalid coupon code."}
        if not cc["unlimited"] and cc["used_count"] >= cc["max_usage"]:
            return {"ok": False, "error": "❌ Coupon usage limit reached."}
        async with db.execute("SELECT 1 FROM coupon_uses WHERE code=? AND tg_id=?", (code, tg_id)) as c:
            if await c.fetchone():
                return {"ok": False, "error": "❌ You already used this coupon."}
        await db.execute("UPDATE coupons SET used_count=used_count+1 WHERE code=?", (code,))
        await db.execute("INSERT INTO coupon_uses (code,tg_id,used_at) VALUES (?,?,?)",
                         (code, tg_id, int(time.time())))
        await db.execute("UPDATE users SET credits=credits+? WHERE tg_id=?", (cc["credits"], tg_id))
        await db.commit()
        return {"ok": True, "credits": cc["credits"]}


async def db_coupon_stats() -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT COUNT(*) c FROM coupons") as c:
            total = (await c.fetchone())["c"]
        async with db.execute("SELECT COUNT(*) c FROM coupon_uses") as c:
            uses = (await c.fetchone())["c"]
        async with db.execute("SELECT SUM(credits) c FROM coupons") as c:
            sum_c = (await c.fetchone())["c"] or 0
        return {"total": total, "uses": uses, "credits": sum_c}


# ---- Settings ----
async def db_get_setting(key, default=None):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT value FROM settings WHERE key=?", (key,)) as c:
            r = await c.fetchone()
            return r[0] if r else default


async def db_set_setting(key, value):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR REPLACE INTO settings (key,value) VALUES (?,?)", (key, str(value)))
        await db.commit()


async def db_stats() -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        out = {}
        for name, q in [
            ("total_users",  "SELECT COUNT(*) c FROM users"),
            ("banned",       "SELECT COUNT(*) c FROM users WHERE is_banned=1"),
            ("total_slots",  "SELECT COUNT(*) c FROM bot_slots"),
            ("referrals",    "SELECT SUM(referred_count) c FROM users"),
            ("credits",      "SELECT SUM(credits) c FROM users"),
            ("launches",     "SELECT SUM(launched_count) c FROM users"),
            ("active_slots", "SELECT COUNT(*) c FROM bot_slots WHERE status IN ('ONLINE','IN_MATCH','STARTING')"),
        ]:
            async with db.execute(q) as c:
                r = await c.fetchone()
                out[name] = (r["c"] if r and r["c"] else 0) or 0
        return out


async def db_log_broadcast(admin_id, mtype, recipients):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO broadcast_logs (admin_id,msg_type,recipients,sent_at) VALUES (?,?,?,?)",
                         (admin_id, mtype, recipients, int(time.time())))
        await db.commit()

# ============================================================================
# FORCE JOIN
# ============================================================================
async def is_member(bot, user_id) -> bool:
    for ch in CHANNELS:
        try:
            m = await bot.get_chat_member(ch["id"], user_id)
            if m.status in (ChatMemberStatus.LEFT, ChatMemberStatus.KICKED):
                return False
        except Exception:
            pass  # bot may not be admin — don't block
    return True

# ============================================================================
# KEYBOARDS
# ============================================================================
def kb_force_join():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"📢  {CHANNELS[0]['name']}", url=CHANNELS[0]['url'])],
        [
            InlineKeyboardButton(f"🔥  {CHANNELS[1]['name']}", url=CHANNELS[1]['url']),
            InlineKeyboardButton(f"💬  {CHANNELS[2]['name']}", url=CHANNELS[2]['url']),
        ],
        [InlineKeyboardButton("✅  𝗩𝗘𝗥𝗜𝗙𝗬  &  𝗖𝗢𝗡𝗧𝗜𝗡𝗨𝗘", callback_data="verify")],
    ])


def kb_main(is_admin=False):
    rows = [
        [InlineKeyboardButton("⚡  𝗟𝗔𝗨𝗡𝗖𝗛  𝗕𝗢𝗧", callback_data="launch")],
        [
            InlineKeyboardButton("🎁  𝗥𝗘𝗙𝗘𝗥", callback_data="refer"),
            InlineKeyboardButton("👤  𝗣𝗥𝗢𝗙𝗜𝗟𝗘", callback_data="profile"),
        ],
        [InlineKeyboardButton("🤖  𝗠𝗬  𝗕𝗢𝗧𝗦", callback_data="mybots")],
        [
            InlineKeyboardButton("🎟️  𝗔𝗣𝗣𝗟𝗬  𝗖𝗢𝗨𝗣𝗢𝗡", callback_data="coupon"),
            InlineKeyboardButton("💳  𝗕𝗨𝗬  𝗖𝗢𝗨𝗣𝗢𝗡", callback_data="buy"),
        ],
    ]
    if is_admin:
        rows.append([InlineKeyboardButton("🛡️  𝗔𝗗𝗠𝗜𝗡  𝗣𝗔𝗡𝗘𝗟", callback_data="admin")])
    return InlineKeyboardMarkup(rows)


def kb_back(target="menu"):
    return InlineKeyboardMarkup([[InlineKeyboardButton("🔙  𝗕𝗔𝗖𝗞", callback_data=target)]])


def kb_region():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🇧🇩  𝗕𝗔𝗡𝗚𝗟𝗔𝗗𝗘𝗦𝗛  𝗦𝗘𝗥𝗩𝗘𝗥", callback_data="reg_BD")],
        [InlineKeyboardButton("🇮🇳  𝗜𝗡𝗗𝗜𝗔  𝗦𝗘𝗥𝗩𝗘𝗥", callback_data="reg_IND")],
        [InlineKeyboardButton("🔙  𝗕𝗔𝗖𝗞", callback_data="menu")],
    ])


def kb_buy():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💬  𝗖𝗢𝗡𝗧𝗔𝗖𝗧  𝗔𝗗𝗠𝗜𝗡", url=BUY_COUPON_URL)],
        [InlineKeyboardButton("🔙  𝗕𝗔𝗖𝗞", callback_data="menu")],
    ])


def kb_mybots(slots):
    rows = []
    row = []
    for s in slots:
        row.append(InlineKeyboardButton(f"🤖 𝗦𝗟𝗢𝗧 {s['slot_num']:02d}", callback_data=f"slot_{s['id']}"))
        if len(row) == 2:
            rows.append(row); row = []
    if row: rows.append(row)
    rows.append([InlineKeyboardButton("🔄  𝗥𝗘𝗙𝗥𝗘𝗦𝗛", callback_data="mybots")])
    rows.append([InlineKeyboardButton("🔙  𝗕𝗔𝗖𝗞", callback_data="menu")])
    return InlineKeyboardMarkup(rows)


def kb_slot(slot_id):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔄  𝗥𝗘𝗙𝗥𝗘𝗦𝗛", callback_data=f"slot_{slot_id}")],
        [InlineKeyboardButton("🔙  𝗕𝗔𝗖𝗞", callback_data="mybots")],
    ])


def kb_admin():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("👥  𝗔𝗟𝗟  𝗨𝗦𝗘𝗥𝗦", callback_data="adm_users_0")],
        [InlineKeyboardButton("🎟️  𝗚𝗘𝗡𝗘𝗥𝗔𝗧𝗘  𝗖𝗢𝗨𝗣𝗢𝗡", callback_data="adm_gen_coupon")],
        [InlineKeyboardButton("📊  𝗕𝗢𝗧  𝗦𝗧𝗔𝗧𝗜𝗦𝗧𝗜𝗖𝗦", callback_data="adm_stats")],
        [InlineKeyboardButton("📢  𝗕𝗥𝗢𝗔𝗗𝗖𝗔𝗦𝗧", callback_data="adm_broadcast")],
        [InlineKeyboardButton("⚙️  𝗕𝗢𝗧  𝗦𝗘𝗧𝗧𝗜𝗡𝗚𝗦", callback_data="adm_settings")],
        [InlineKeyboardButton("🧠  𝗚𝗟𝗢𝗥𝗬  𝗘𝗡𝗚𝗜𝗡𝗘", callback_data="adm_engine")],
        [InlineKeyboardButton("🛠️  𝗠𝗔𝗜𝗡𝗧𝗘𝗡𝗔𝗡𝗖𝗘", callback_data="adm_maint")],
        [InlineKeyboardButton("➕  𝗔𝗗𝗗  𝗔𝗗𝗠𝗜𝗡", callback_data="adm_add_admin")],
        [InlineKeyboardButton("🔙  𝗕𝗔𝗖𝗞", callback_data="menu")],
    ])


def kb_admin_user(tg_id, banned):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💎  𝗚𝗶𝗳𝘁 𝗖𝗿𝗲𝗱𝗶𝘁𝘀", callback_data=f"adm_gift_{tg_id}")],
        [InlineKeyboardButton("✅  𝗨𝗻𝗯𝗮𝗻" if banned else "🚫  𝗕𝗮𝗻", callback_data=f"adm_ban_{tg_id}")],
        [InlineKeyboardButton("🤖  𝗩𝗶𝗲𝘄 𝗦𝗹𝗼𝘁𝘀", callback_data=f"adm_slots_{tg_id}")],
        [InlineKeyboardButton("🔙  𝗕𝗔𝗖𝗞", callback_data="adm_users_0")],
    ])


# ============================================================================
# STATUS HELPER — queries app.py's bot_state for LIVE data (no fake)
# ============================================================================
def live_status(guest_uid: str) -> Dict[str, Any]:
    if not GLORY_ENGINE_READY or not glory_bot_state:
        return {"available": False, "status": "ENGINE_OFF", "matches": 0,
                "glory": 0, "level": 0, "exp": 0, "gained_exp": 0}
    acc = None
    try:
        acc = glory_bot_state.get_account(guest_uid)
    except Exception:
        pass
    if not acc:
        try:
            acc = glory_bot_state.accounts.get(str(guest_uid))
        except Exception:
            acc = None
    if not acc:
        return {"available": True, "status": "OFFLINE", "matches": 0,
                "glory": 0, "level": 0, "exp": 0, "gained_exp": 0}
    matches = int(acc.get("matches", acc.get("matches_played", 0)) or 0)
    return {
        "available": True,
        "status": str(acc.get("status", "OFFLINE")),
        "matches": matches,
        "glory": matches,
        "level": int(acc.get("level", 0) or 0),
        "exp": int(acc.get("exp", 0) or 0),
        "gained_exp": int(acc.get("gained_exp", 0) or 0),
        "nickname": acc.get("nickname"),
        "active_matches": int(acc.get("active_matches", 0) or 0),
    }

# ============================================================================
# MESSAGES
# ============================================================================
MSG_WELCOME = (
    f"<b>◈ {F('WELCOME TO')} ◈</b>\n"
    f"<b>◈ {F('SABBIR XYZ GLORY BOT')} ◈</b>\n"
    f"{SEP}\n\n"
    "🔥 <b>Ultimate Free Fire Guild Glory Engine</b>\n"
    "⚡ <i>Real guest accounts • Real matches • Real glory</i>\n\n"
    f"⚠️ <i>Join all channels below to unlock the bot</i>"
)

MSG_VERIFY_OK = f"<b>✅ {F('VERIFIED')} ✅</b>\n{SEP}\n\n🎉 <i>Welcome to SABBIR XYZ GLORY BOT!</i>"

def msg_main(name, credits, bots):
    return (
        f"<b>◈ {F('MAIN MENU')} ◈</b>\n{SEP}\n\n"
        f"👋 <b>Welcome, {name}</b>\n\n"
        f"💎 <b>Credits:</b> <code>{credits}</code>\n"
        f"🤖 <b>Active Bots:</b> <code>{bots}</code>\n\n"
        f"<i>Select an option ⬇️</i>"
    )

MSG_LAUNCH_REGION = (
    f"<b>◈ {F('LAUNCH GLORY BOT')} ◈</b>\n{SEP}\n\n"
    "🌍 <b>Select your region:</b>\n\n"
    "🇧🇩 <b>BD</b> — Bangladesh Server\n"
    "🇮🇳 <b>IND</b> — India Server\n\n"
    f"💰 <b>Cost:</b> <code>{CREDITS_PER_LAUNCH} Credits</code> per launch"
)

def msg_ask_guild(region):
    return (
        f"<b>◈ {F('REGION')}: {region} ◈</b>\n{SEP}\n\n"
        "🆔 <b>Send your Guild / Clan ID:</b>\n\n"
        "<i>Example:</i> <code>3101807266</code>"
    )

MSG_LAUNCH_STARTING = (
    f"<b>⚡ {F('LAUNCHING')} ⚡</b>\n{SEP}\n\n"
    "🔄 <i>Booting up glory engine...</i>"
)

def msg_launch_progress(step, elapsed):
    return (
        f"<b>⚡ {F('LAUNCHING')} ⚡</b>\n{SEP}\n\n"
        f"{step}\n\n"
        f"<i>⏱ Elapsed: {elapsed}s</i>"
    )

def msg_launch_success(acc, guild_id, region, credits):
    return (
        f"<b>✅ {F('LAUNCH SUCCESSFUL')} ✅</b>\n{SEP}\n\n"
        f"👤 <b>Guest Name:</b> <code>{acc.get('name','—')}</code>\n"
        f"🆔 <b>Guest UID:</b> <code>{acc.get('uid','—')}</code>\n"
        f"🏰 <b>Guild ID:</b> <code>{guild_id}</code>\n"
        f"🌍 <b>Region:</b> <code>{region}</code>\n"
        f"💎 <b>Credits Left:</b> <code>{credits}</code>\n\n"
        f"<i>Bot is running now. Check MY BOTS for live status.</i>"
    )

MSG_LAUNCH_FAILED = (
    f"<b>❌ {F('LAUNCH FAILED')} ❌</b>\n{SEP}\n\n"
    "⚠️ <b>Reason:</b>\n<code>{error}</code>\n\n"
    f"💰 <b>Refunded:</b> <code>{CREDITS_PER_LAUNCH} Credits</code>"
)

def msg_refer(count, link):
    return (
        f"<b>◈ {F('REFER & EARN')} ◈</b>\n{SEP}\n\n"
        f"🎁 <b>Earn {REFER_BONUS} credit per friend!</b>\n\n"
        f"👥 <b>Total Referrals:</b> <code>{count}</code>\n"
        f"💰 <b>Credits Earned:</b> <code>{count * REFER_BONUS}</code>\n\n"
        f"🔗 <b>Your Referral Link:</b>\n<code>{link}</code>\n\n"
        f"<i>Share it. Get {REFER_BONUS} credit for each new user.</i>"
    )

def msg_profile(name, tg_id, username, credits, refs, launches, joined, banned, is_admin):
    status = "🚫 Banned" if banned else "✅ Active"
    role   = "👑 Admin" if is_admin else "👤 User"
    return (
        f"<b>◈ {F('YOUR PROFILE')} ◈</b>\n{SEP}\n\n"
        f"👤 <b>Name:</b> <code>{name}</code>\n"
        f"🆔 <b>User ID:</b> <code>{tg_id}</code>\n"
        f"📛 <b>Username:</b> <code>@{username or '—'}</code>\n"
        f"🎖 <b>Role:</b> {role}\n\n"
        f"💎 <b>Credits:</b> <code>{credits}</code>\n"
        f"👥 <b>Referrals:</b> <code>{refs}</code>\n"
        f"🤖 <b>Bots Launched:</b> <code>{launches}</code>\n"
        f"📅 <b>Joined:</b> <code>{joined}</code>\n\n"
        f"⚡ <b>Status:</b> {status}"
    )

MSG_MYBOTS_EMPTY = (
    f"<b>◈ {F('MY BOTS')} ◈</b>\n{SEP}\n\n"
    "😴 <i>You haven't launched any bot yet.</i>\n\n"
    "👉 Use <b>LAUNCH BOT</b> from main menu."
)

MSG_COUPON_ASK = (
    f"<b>◈ {F('APPLY COUPON')} ◈</b>\n{SEP}\n\n"
    "🎟️ <b>Send me your coupon code:</b>\n\n"
    "<i>Example:</i> <code>SABBIR-XYZ-2024</code>"
)

MSG_BUY = (
    f"<b>◈ {F('BUY COUPON')} ◈</b>\n{SEP}\n\n"
    "💳 <b>Purchase credits & premium coupons</b>\n\n"
    "👨‍💼 <b>Contact Admin on Telegram</b>\n\n"
    "👉 <i>Press the button below to open chat.</i>"
)

MSG_BANNED = "🚫 <b>You are banned from using this bot.</b>\n\n<i>Contact admin for support.</i>"

MSG_MAINT = (
    "🛠️ <b>Bot is under maintenance</b>\n"
    f"{SEP}\n\n"
    "<i>We'll be back shortly. Try again later.</i>"
)

def msg_admin_home(stats):
    return (
        f"<b>◈ {F('ADMIN PANEL')} ◈</b>\n{SEP}\n\n"
        f"👥 <b>Users:</b> <code>{stats['total_users']}</code>\n"
        f"🤖 <b>Total Slots:</b> <code>{stats['total_slots']}</code>\n"
        f"🟢 <b>Active Slots:</b> <code>{stats['active_slots']}</code>\n\n"
        "<i>Select an action below:</i>"
    )

# ============================================================================
# START + VERIFY + MAIN MENU
# ============================================================================
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await init_db()
    user = update.effective_user

    ref_id = None
    if context.args and context.args[0].startswith("ref_"):
        try:
            ref_id = int(context.args[0][4:])
            if ref_id == user.id: ref_id = None
        except ValueError:
            ref_id = None

    existing = await db_get_user(user.id)
    if not existing:
        await db_create_user(user.id, user.username, user.first_name, referrer_id=ref_id)
        if ref_id:
            ok = await db_credit_referral(ref_id, user.id)
            if ok:
                try:
                    await context.bot.send_message(
                        ref_id,
                        f"🎉 <b>New Referral!</b>\n\n"
                        f"👤 <code>{user.first_name or 'User'}</code> joined via your link.\n"
                        f"💰 <b>+{REFER_BONUS} Credit</b> added!",
                        parse_mode="HTML",
                    )
                except Exception:
                    pass
    else:
        await db_update_user(user.id, username=user.username or "", first_name=user.first_name or "",
                             last_seen=int(time.time()))

    u = await db_get_user(user.id)
    if u["is_banned"]:
        await update.message.reply_text(MSG_BANNED, parse_mode="HTML")
        return

    if await db_get_setting("maintenance", "0") == "1" and user.id not in ADMIN_IDS and not u["is_admin"]:
        await update.message.reply_text(MSG_MAINT, parse_mode="HTML")
        return

    if not await is_member(context.bot, user.id):
        await update.message.reply_text(MSG_WELCOME, parse_mode="HTML", reply_markup=kb_force_join())
        return

    await show_menu(update, context, edit=False)


async def cb_verify(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await is_member(context.bot, q.from_user.id):
        await q.answer("⚠️ Join all 3 channels first!", show_alert=True)
        return
    await q.edit_message_text(MSG_VERIFY_OK, parse_mode="HTML")
    await asyncio.sleep(0.4)
    await show_menu(update, context, edit=True)


async def show_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, edit=False):
    user = update.effective_user
    u = await db_get_user(user.id)
    if not u:
        return
    slots = await db_get_slots(user.id)
    active = 0
    for s in slots:
        st = live_status(s["guest_uid"])
        if st["status"] in ("ONLINE", "IN_MATCH", "STARTING"):
            active += 1
    is_admin = user.id in ADMIN_IDS or u["is_admin"]
    text = msg_main(user.first_name or "User", u["credits"], active)
    kb = kb_main(is_admin)
    if edit and update.callback_query:
        try:
            await update.callback_query.edit_message_text(text, parse_mode="HTML", reply_markup=kb)
            return
        except Exception:
            pass
    await context.bot.send_message(user.id, text, parse_mode="HTML", reply_markup=kb)


async def cb_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    await show_menu(update, context, edit=True)


# ============================================================================
# REFER
# ============================================================================
async def cb_refer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    u = await db_get_user(q.from_user.id)
    link = f"https://t.me/{BOT_USERNAME}?start=ref_{q.from_user.id}"
    await q.edit_message_text(
        msg_refer(u["referred_count"], link),
        parse_mode="HTML", reply_markup=kb_back(), disable_web_page_preview=True,
    )


# ============================================================================
# PROFILE
# ============================================================================
async def cb_profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    user = q.from_user
    u = await db_get_user(user.id)
    if not u:
        return
    joined = datetime.fromtimestamp(u["joined_at"]).strftime("%d %b %Y") if u["joined_at"] else "—"
    is_admin = user.id in ADMIN_IDS or u["is_admin"]
    await q.edit_message_text(
        msg_profile(user.first_name or "—", user.id, user.username or "—",
                    u["credits"], u["referred_count"], u["launched_count"],
                    joined, u["is_banned"], is_admin),
        parse_mode="HTML", reply_markup=kb_back(),
    )


# ============================================================================
# LAUNCH FLOW
# ============================================================================
async def cb_launch(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    await q.edit_message_text(MSG_LAUNCH_REGION, parse_mode="HTML", reply_markup=kb_region())


async def cb_region(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    region = q.data.split("_")[1]
    context.user_data["launch_region"] = region
    context.user_data["awaiting_guild"] = True
    await q.edit_message_text(msg_ask_guild(region), parse_mode="HTML", reply_markup=kb_back())


async def on_guild_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("awaiting_guild"):
        return
    text = (update.message.text or "").strip()
    if not text.isdigit() or len(text) < 5:
        await update.message.reply_text(
            "❌ <b>Invalid Guild ID.</b>\n<i>Send numbers only (min 5 digits).</i>",
            parse_mode="HTML", reply_markup=kb_back(),
        )
        return

    guild_id = text
    region = context.user_data.get("launch_region", "BD")
    context.user_data["awaiting_guild"] = False
    user = update.effective_user

    u = await db_get_user(user.id)
    if u["is_banned"]:
        await update.message.reply_text(MSG_BANNED, parse_mode="HTML"); return
    if await db_get_setting("maintenance", "0") == "1" and user.id not in ADMIN_IDS:
        await update.message.reply_text(MSG_MAINT, parse_mode="HTML"); return

    if not GUEST_GEN_READY:
        await update.message.reply_text(
            "⚙️ <b>Guest Generator Missing</b>\n\n"
            "<i>Admin must upload <code>guest_generator.py</code>. Contact admin.</i>",
            parse_mode="HTML",
        )
        return
    if not GLORY_ENGINE_READY:
        await update.message.reply_text(
            "⚙️ <b>Glory Engine Not Loaded</b>\n\n"
            "<i>Admin must upload <code>app.py</code> + <code>br_engine.py</code>. Contact admin.</i>",
            parse_mode="HTML",
        )
        return

    if u["credits"] < CREDITS_PER_LAUNCH:
        await update.message.reply_text(
            f"❌ <b>Insufficient Credits</b>\n\n"
            f"💰 <b>Required:</b> <code>{CREDITS_PER_LAUNCH}</code>\n"
            f"💎 <b>You have:</b> <code>{u['credits']}</code>\n\n"
            f"<i>Refer friends or apply a coupon.</i>",
            parse_mode="HTML",
        )
        return

    if not await db_deduct_credits(user.id, CREDITS_PER_LAUNCH):
        await update.message.reply_text("❌ Credit deduction failed. Try again.", parse_mode="HTML")
        return

    status_msg = await update.message.reply_text(MSG_LAUNCH_STARTING, parse_mode="HTML")
    progress_q: asyncio.Queue = asyncio.Queue()
    stop_anim = asyncio.Event()

    async def anim():
        i = 0
        while not stop_anim.is_set():
            try:
                await asyncio.sleep(2.0)
                if stop_anim.is_set(): break
                step = None
                try: step = progress_q.get_nowait()
                except asyncio.QueueEmpty: pass
                step = step or "🔄 <i>Working...</i>"
                await status_msg.edit_text(
                    msg_launch_progress(step, i * 2),
                    parse_mode="HTML",
                )
                i += 1
            except Exception:
                pass

    anim_task = asyncio.create_task(anim())
    account = None
    try:
        def cb(msg):
            try: progress_q.put_nowait(f"🔄 {msg}")
            except Exception: pass

        loop = asyncio.get_event_loop()
        accounts = await loop.run_in_executor(
            None,
            lambda: AccountGenerator.generate_batch(
                count=1, region=region, prefix="SABBIR",
                active_mode=True, callback=cb,
            ),
        )
        if not accounts:
            raise Exception("Guest account generation returned empty — server may be busy")
        account = accounts[0]

        uid_str = str(account["uid"])
        task = asyncio.create_task(glory_account_loop(
            uid_str, account["password"],
            region_override=region,
            clan_override=guild_id,
            group_id=f"guild_{guild_id}",
        ))

        slot_id = await db_create_slot(user.id, guild_id, region, account)
        await asyncio.sleep(6)

        st = live_status(uid_str)
        status_str = st["status"] if st["available"] else "STARTING"
        await db_update_slot_status(slot_id, status_str)

        u2 = await db_get_user(user.id)
        await status_msg.edit_text(
            msg_launch_success(account, guild_id, region, u2["credits"]),
            parse_mode="HTML", reply_markup=kb_back("mybots"),
        )
    except Exception as e:
        log.exception("launch failed")
        await db_add_credits(user.id, CREDITS_PER_LAUNCH)
        try:
            await status_msg.edit_text(
                MSG_LAUNCH_FAILED.format(error=str(e)[:180] or "Unknown error"),
                parse_mode="HTML", reply_markup=kb_back(),
            )
        except Exception:
            await context.bot.send_message(
                user.id, MSG_LAUNCH_FAILED.format(error=str(e)[:180]),
                parse_mode="HTML",
            )
    finally:
        stop_anim.set()
        anim_task.cancel()


# ============================================================================
# MY BOTS + SLOT DETAIL
# ============================================================================
async def cb_mybots(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    slots = await db_get_slots(q.from_user.id)
    if not slots:
        await q.edit_message_text(MSG_MYBOTS_EMPTY, parse_mode="HTML", reply_markup=kb_back())
        return
    active = sum(1 for s in slots if live_status(s["guest_uid"])["status"] in ("ONLINE","IN_MATCH","STARTING"))
    text = (
        f"<b>◈ {F('MY BOTS')} ◈</b>\n{SEP}\n\n"
        f"🤖 <b>Total Slots:</b> <code>{len(slots)}</code>\n"
        f"🟢 <b>Active Now:</b> <code>{active}</code>\n\n"
        "<i>Tap any slot to view live status:</i>"
    )
    await q.edit_message_text(text, parse_mode="HTML", reply_markup=kb_mybots(slots))


async def cb_slot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    slot_id = int(q.data.split("_")[1])
    slot = await db_get_slot(slot_id, tg_id=q.from_user.id)
    if not slot:
        await q.answer("Slot not found", show_alert=True)
        return

    st = live_status(slot["guest_uid"])
    status = st["status"]
    await db_update_slot_status(slot_id, status)

    icons = {
        "ONLINE": "🟢", "IN_MATCH": "🎮", "STARTING": "🟡",
        "OFFLINE": "🔴", "PAUSED": "⏸", "ENGINE_OFF": "⚙️", "ERROR": "⚠️",
    }
    icon = icons.get(status, "❔")
    nickname = st.get("nickname") or slot["guest_nickname"] or "—"
    updated = datetime.fromtimestamp(slot["updated_at"] or slot["created_at"]).strftime("%H:%M:%S")

    text = (
        f"<b>◈ {F('BOT SLOT')} #{slot['slot_num']:02d} ◈</b>\n{SEP}\n\n"
        f"👤 <b>Guest Name:</b> <code>{nickname}</code>\n"
        f"🆔 <b>Guest UID:</b> <code>{slot['guest_uid'] or '—'}</code>\n"
        f"🏰 <b>Guild ID:</b> <code>{slot['guild_id']}</code>\n"
        f"🌍 <b>Region:</b> <code>{slot['region']}</code>\n"
        f"📊 <b>Status:</b> {icon} <code>{status}</code>\n\n"
        f"🎮 <b>Total Matches:</b> <code>{st['matches']}</code>\n"
        f"✅ <b>Matches Completed:</b> <code>{st['matches']}</code>\n"
        f"⭐ <b>Total Glory:</b> <code>{st['glory']}</code>\n"
        f"📈 <b>Level:</b> <code>{st['level']}</code>\n"
        f"💰 <b>Exp Gained:</b> <code>{st['gained_exp']}</code>\n\n"
        f"<i>🕐 Updated: {updated}</i>"
    )
    if not st["available"]:
        text += "\n\n⚠️ <i>Glory engine offline — status will resume when engine is up.</i>"

    await q.edit_message_text(text, parse_mode="HTML", reply_markup=kb_slot(slot_id))


# ============================================================================
# COUPON / BUY
# ============================================================================
async def cb_coupon(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    context.user_data["awaiting_coupon"] = True
    await q.edit_message_text(MSG_COUPON_ASK, parse_mode="HTML", reply_markup=kb_back())


async def on_coupon_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("awaiting_coupon"):
        return
    context.user_data["awaiting_coupon"] = False
    res = await db_redeem_coupon(update.message.text.strip(), update.effective_user.id)
    if res["ok"]:
        u = await db_get_user(update.effective_user.id)
        await update.message.reply_text(
            f"✅ <b>Coupon Redeemed!</b>\n{SEP}\n\n"
            f"💰 <b>+{res['credits']} Credits</b>\n"
            f"💎 <b>New Balance:</b> <code>{u['credits']}</code>",
            parse_mode="HTML", reply_markup=kb_back(),
        )
    else:
        await update.message.reply_text(res["error"], parse_mode="HTML", reply_markup=kb_back())


async def cb_buy(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    await q.edit_message_text(MSG_BUY, parse_mode="HTML", reply_markup=kb_buy(),
                              disable_web_page_preview=True)


# ============================================================================
# ADMIN PANEL
# ============================================================================
async def _require_admin(update: Update) -> bool:
    uid = update.effective_user.id
    if uid in ADMIN_IDS: return True
    u = await db_get_user(uid)
    if u and u["is_admin"]: return True
    if update.callback_query:
        await update.callback_query.answer("❌ Unauthorized", show_alert=True)
    return False


async def cb_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await _require_admin(update): return
    stats = await db_stats()
    await q.edit_message_text(msg_admin_home(stats), parse_mode="HTML", reply_markup=kb_admin())


async def cb_admin_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await _require_admin(update): return
    page = int(q.data.split("_")[2])
    users = await db_all_users()
    if not users:
        await q.edit_message_text("No users yet.", reply_markup=kb_back("admin")); return
    per_page = 8
    total_pages = (len(users) + per_page - 1) // per_page
    page = max(0, min(page, total_pages - 1))
    chunk = users[page * per_page:(page + 1) * per_page]

    rows = []
    for u in chunk:
        name = (u["first_name"] or "User")[:16]
        tag = "🚫" if u["is_banned"] else "✅"
        rows.append([InlineKeyboardButton(
            f"{tag} {name} | {u['credits']}💎",
            callback_data=f"adm_user_{u['tg_id']}",
        )])
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("⬅️", callback_data=f"adm_users_{page-1}"))
    nav.append(InlineKeyboardButton(f"{page+1}/{total_pages}", callback_data="noop"))
    if page < total_pages - 1:
        nav.append(InlineKeyboardButton("➡️", callback_data=f"adm_users_{page+1}"))
    rows.append(nav)
    rows.append([InlineKeyboardButton("🔙 𝗕𝗔𝗖𝗞", callback_data="admin")])
    text = (
        f"<b>◈ {F('ALL USERS')} ◈</b>\n{SEP}\n\n"
        f"👥 <b>Total:</b> <code>{len(users)}</code>\n"
        f"📄 <b>Page:</b> <code>{page+1}/{total_pages}</code>"
    )
    await q.edit_message_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows))


async def cb_admin_user_view(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await _require_admin(update): return
    tg_id = int(q.data.split("_")[2])
    u = await db_get_user(tg_id)
    if not u:
        await q.answer("User not found", show_alert=True); return
    slots = await db_get_slots(tg_id)
    joined = datetime.fromtimestamp(u["joined_at"]).strftime("%d %b %Y") if u["joined_at"] else "—"
    text = (
        f"<b>◈ {F('USER DETAIL')} ◈</b>\n{SEP}\n\n"
        f"👤 <b>Name:</b> <code>{u['first_name'] or '—'}</code>\n"
        f"🆔 <b>ID:</b> <code>{u['tg_id']}</code>\n"
        f"📛 <b>Username:</b> <code>@{u['username'] or '—'}</code>\n"
        f"🎖 <b>Role:</b> {'👑 Admin' if u['is_admin'] else '👤 User'}\n"
        f"⚡ <b>Status:</b> {'🚫 Banned' if u['is_banned'] else '✅ Active'}\n\n"
        f"💎 <b>Credits:</b> <code>{u['credits']}</code>\n"
        f"👥 <b>Referrals:</b> <code>{u['referred_count']}</code>\n"
        f"🤖 <b>Bots Launched:</b> <code>{u['launched_count']}</code>\n"
        f"📅 <b>Joined:</b> <code>{joined}</code>\n"
        f"🎰 <b>Slots:</b> <code>{len(slots)}</code>"
    )
    await q.edit_message_text(text, parse_mode="HTML",
                              reply_markup=kb_admin_user(tg_id, u["is_banned"]))


async def cb_admin_ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await _require_admin(update): return
    tg_id = int(q.data.split("_")[2])
    u = await db_get_user(tg_id)
    if not u: return
    await db_update_user(tg_id, is_banned=0 if u["is_banned"] else 1)
    u2 = await db_get_user(tg_id)
    await q.answer("🚫 Banned" if u2["is_banned"] else "✅ Unbanned", show_alert=False)
    await cb_admin_user_view(update, context)


async def cb_admin_gift(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await _require_admin(update): return
    tg_id = int(q.data.split("_")[2])
    context.user_data["gift_target"] = tg_id
    context.user_data["awaiting_gift"] = True
    await q.edit_message_text(
        f"<b>◈ {F('GIFT CREDITS')} ◈</b>\n{SEP}\n\n"
        f"👤 Target: <code>{tg_id}</code>\n\n"
        "💰 <b>Send credit amount:</b>\n"
        "<i>Send a number (e.g. 50). Prefix -50 to remove.</i>",
        parse_mode="HTML", reply_markup=kb_back(f"adm_user_{tg_id}"),
    )


async def on_gift_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("awaiting_gift"): return
    context.user_data["awaiting_gift"] = False
    try:
        amount = int((update.message.text or "").strip())
    except ValueError:
        await update.message.reply_text("❌ Invalid number.", reply_markup=kb_back())
        return
    target = context.user_data.pop("gift_target", None)
    if not target:
        await update.message.reply_text("❌ Target lost.", reply_markup=kb_back()); return
    await db_add_credits(target, amount)
    u = await db_get_user(target)
    await update.message.reply_text(
        f"✅ <b>Done!</b>\n\n"
        f"👤 <code>{target}</code> → <code>{'+' if amount>=0 else ''}{amount}</code> credits\n"
        f"💎 New balance: <code>{u['credits']}</code>",
        parse_mode="HTML", reply_markup=kb_back(f"adm_user_{target}"),
    )
    try:
        await context.bot.send_message(
            target,
            f"🎁 <b>Credits {'Added' if amount>=0 else 'Removed'}!</b>\n\n"
            f"💰 <code>{'+' if amount>=0 else ''}{amount}</code>\n"
            f"💎 <b>Balance:</b> <code>{u['credits']}</code>",
            parse_mode="HTML",
        )
    except Exception:
        pass


async def cb_admin_user_slots(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await _require_admin(update): return
    tg_id = int(q.data.split("_")[2])
    slots = await db_get_slots(tg_id)
    if not slots:
        await q.edit_message_text(
            f"👤 User <code>{tg_id}</code> — no bot slots.",
            parse_mode="HTML", reply_markup=kb_back(f"adm_user_{tg_id}"),
        ); return
    lines = [f"<b>◈ {F('USER SLOTS')} ◈</b>\n{SEP}\n"]
    for s in slots:
        st = live_status(s["guest_uid"])["status"]
        lines.append(f"• Slot {s['slot_num']:02d} | {s['region']} | <code>{st}</code> | "
                     f"Guild <code>{s['guild_id']}</code>")
    await q.edit_message_text("\n".join(lines), parse_mode="HTML",
                              reply_markup=kb_back(f"adm_user_{tg_id}"))


# ---- Coupon Generation ----
async def cb_admin_gen_coupon(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await _require_admin(update): return
    context.user_data["cp_step"] = "code"
    context.user_data["cp_data"] = {}
    await q.edit_message_text(
        f"<b>◈ {F('GENERATE COUPON')} ◈</b>\n{SEP}\n\n"
        "1️⃣ <b>Send coupon code</b> (letters/numbers/dashes):\n\n"
        "<i>Example:</i> <code>SABBIR-XYZ-2024</code>",
        parse_mode="HTML", reply_markup=kb_back("admin"),
    )


async def on_coupon_create_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    step = context.user_data.get("cp_step")
    if not step: return
    text = (update.message.text or "").strip()
    data = context.user_data.setdefault("cp_data", {})

    if step == "code":
        if not text or any(c in text for c in " \t\n"):
            await update.message.reply_text("❌ Invalid code. Use letters/digits/dashes only.")
            return
        data["code"] = text.upper()
        context.user_data["cp_step"] = "credits"
        await update.message.reply_text(
            f"2️⃣ <b>Credit amount</b> for coupon <code>{data['code']}</code>:\n"
            "<i>e.g. 50</i>", parse_mode="HTML")
        return

    if step == "credits":
        try: data["credits"] = int(text)
        except ValueError:
            await update.message.reply_text("❌ Invalid number."); return
        if data["credits"] <= 0:
            await update.message.reply_text("❌ Must be > 0."); return
        context.user_data["cp_step"] = "usage"
        await update.message.reply_text(
            "3️⃣ <b>Max usage</b> (how many users can use):\n"
            "<i>e.g. 100. Send 0 for UNLIMITED.</i>", parse_mode="HTML")
        return

    if step == "usage":
        try: mu = int(text)
        except ValueError:
            await update.message.reply_text("❌ Invalid number."); return
        unlimited = (mu == 0)
        if not unlimited and mu <= 0:
            await update.message.reply_text("❌ Must be > 0 or 0."); return
        await db_create_coupon(data["code"], data["credits"], mu if not unlimited else 0,
                               unlimited, update.effective_user.id)
        context.user_data["cp_step"] = None
        await update.message.reply_text(
            f"✅ <b>Coupon Created!</b>\n{SEP}\n\n"
            f"🎟️ Code: <code>{data['code']}</code>\n"
            f"💰 Credits: <code>{data['credits']}</code>\n"
            f"👥 Usage: <code>{'UNLIMITED' if unlimited else mu}</code>",
            parse_mode="HTML", reply_markup=kb_back("admin"),
        )


async def cb_admin_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await _require_admin(update): return
    s = await db_stats()
    cs = await db_coupon_stats()
    text = (
        f"<b>◈ {F('BOT STATISTICS')} ◈</b>\n{SEP}\n\n"
        f"👥 <b>Total Users:</b> <code>{s['total_users']}</code>\n"
        f"🚫 <b>Banned:</b> <code>{s['banned']}</code>\n"
        f"🤖 <b>Total Slots:</b> <code>{s['total_slots']}</code>\n"
        f"🟢 <b>Active Slots:</b> <code>{s['active_slots']}</code>\n"
        f"🎁 <b>Total Referrals:</b> <code>{s['referrals']}</code>\n"
        f"💎 <b>Total Credits in System:</b> <code>{s['credits']}</code>\n"
        f"⚡ <b>Total Launches:</b> <code>{s['launches']}</code>\n\n"
        f"<b>🎟️ Coupon Stats</b>\n"
        f"📦 Total Coupons: <code>{cs['total']}</code>\n"
        f"✅ Total Uses: <code>{cs['uses']}</code>\n"
        f"💰 Credits Given: <code>{cs['credits']}</code>"
    )
    await q.edit_message_text(text, parse_mode="HTML", reply_markup=kb_back("admin"))


# ---- Broadcast ----
async def cb_admin_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await _require_admin(update): return
    context.user_data["awaiting_broadcast"] = True
    await q.edit_message_text(
        f"<b>◈ {F('BROADCAST')} ◈</b>\n{SEP}\n\n"
        "📢 <b>Send the message/photo/video to broadcast</b>\n\n"
        "<i>Send /cancel to abort.</i>",
        parse_mode="HTML", reply_markup=kb_back("admin"),
    )


async def on_broadcast_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("awaiting_broadcast"): return
    if (update.message.text or "").strip() == "/cancel":
        context.user_data["awaiting_broadcast"] = False
        await update.message.reply_text("Cancelled.", reply_markup=kb_back("admin")); return
    context.user_data["awaiting_broadcast"] = False

    ids = await db_all_user_ids()
    sent = failed = 0
    m = update.message
    mtype = "text" if m.text else ("photo" if m.photo else ("video" if m.video else "text"))

    stat = await update.message.reply_text(
        f"📢 Broadcasting to {len(ids)} users...", parse_mode="HTML")

    for uid in ids:
        try:
            if m.text:
                await context.bot.send_message(uid, m.text, entities=m.entities)
            elif m.photo:
                await context.bot.send_photo(uid, m.photo[-1].file_id, caption=m.caption or "")
            elif m.video:
                await context.bot.send_video(uid, m.video.file_id, caption=m.caption or "")
            sent += 1
            await asyncio.sleep(0.05)
        except Exception:
            failed += 1
    await db_log_broadcast(update.effective_user.id, mtype, sent)
    await stat.edit_text(
        f"✅ <b>Broadcast Done</b>\n\n"
        f"📤 <b>Sent:</b> <code>{sent}</code>\n"
        f"❌ <b>Failed:</b> <code>{failed}</code>",
        parse_mode="HTML", reply_markup=kb_back("admin"),
    )


# ---- Settings ----
async def cb_admin_settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await _require_admin(update): return
    maint = await db_get_setting("maintenance", "0")
    text = (
        f"<b>◈ {F('BOT SETTINGS')} ◈</b>\n{SEP}\n\n"
        f"🛠️ Maintenance: <code>{'ON' if maint=='1' else 'OFF'}</code>\n"
        f"💰 Credits / Launch: <code>{CREDITS_PER_LAUNCH}</code>\n"
        f"🎁 Refer Bonus: <code>{REFER_BONUS}</code>\n\n"
        "<i>Use Railway env vars to change launch cost / refer bonus.</i>"
    )
    await q.edit_message_text(text, parse_mode="HTML", reply_markup=kb_back("admin"))


# ---- Engine ----
async def cb_admin_engine(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await _require_admin(update): return
    if GLORY_ENGINE_READY and GUEST_GEN_READY:
        status = "🟢 <b>FULLY OPERATIONAL</b>"
        details = (
            f"• app.py: <code>LOADED</code>\n"
            f"• guest_generator.py: <code>LOADED</code>\n"
            f"• br_engine: <code>LOADED</code>"
        )
        if glory_bot_state:
            details += f"\n• Accounts in memory: <code>{len(glory_bot_state.accounts)}</code>"
    elif GUEST_GEN_READY:
        status = "🟡 <b>PARTIAL</b>"
        details = (
            f"• app.py: <code>MISSING</code>\n"
            f"• guest_generator.py: <code>LOADED</code>\n\n"
            "<i>Account creation works, glory bot won't start.</i>"
        )
    else:
        status = "🔴 <b>OFFLINE</b>"
        details = "<i>Neither guest_generator.py nor app.py loaded.</i>"
    text = f"<b>◈ {F('GLORY ENGINE STATUS')} ◈</b>\n{SEP}\n\n{status}\n\n{details}"
    await q.edit_message_text(text, parse_mode="HTML", reply_markup=kb_back("admin"))


# ---- Maintenance ----
async def cb_admin_maint(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await _require_admin(update): return
    maint = await db_get_setting("maintenance", "0")
    text = (
        f"<b>◈ {F('MAINTENANCE MODE')} ◈</b>\n{SEP}\n\n"
        f"<b>Current:</b> <code>{'🟢 ON (Bot locked)' if maint=='1' else '🔴 OFF (Bot open)'}</code>\n\n"
        "<i>When ON, only admins can use the bot.</i>"
    )
    label = "🟢  𝗧𝗨𝗥𝗡 𝗢𝗙𝗙 𝗠𝗔𝗜𝗡𝗧𝗘𝗡𝗔𝗡𝗖𝗘" if maint == "1" else "🔴  𝗧𝗨𝗥𝗡 𝗢𝗡 𝗠𝗔𝗜𝗡𝗧𝗘𝗡𝗔𝗡𝗖𝗘"
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(label, callback_data="adm_toggle_maint")],
        [InlineKeyboardButton("🔙 𝗕𝗔𝗖𝗞", callback_data="admin")],
    ])
    await q.edit_message_text(text, parse_mode="HTML", reply_markup=kb)


async def cb_admin_toggle_maint(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await _require_admin(update): return
    cur = await db_get_setting("maintenance", "0")
    await db_set_setting("maintenance", "0" if cur == "1" else "1")
    await cb_admin_maint(update, context)


# ---- Add Admin ----
async def cb_admin_add_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await _require_admin(update): return
    context.user_data["awaiting_new_admin"] = True
    await q.edit_message_text(
        f"<b>◈ {F('ADD ADMIN')} ◈</b>\n{SEP}\n\n"
        "🆔 <b>Send the Telegram User ID</b> to promote to admin:\n\n"
        "<i>Get ID by forwarding a message to @userinfobot</i>",
        parse_mode="HTML", reply_markup=kb_back("admin"),
    )


async def on_new_admin_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("awaiting_new_admin"): return
    context.user_data["awaiting_new_admin"] = False
    try:
        new_id = int((update.message.text or "").strip())
    except ValueError:
        await update.message.reply_text("❌ Invalid ID.", reply_markup=kb_back("admin")); return
    u = await db_get_user(new_id)
    if not u:
        await update.message.reply_text(
            "❌ User not found in DB. They must /start the bot first.",
            reply_markup=kb_back("admin"))
        return
    await db_update_user(new_id, is_admin=1)
    await update.message.reply_text(
        f"✅ <b>Admin Added!</b>\n\n👤 <code>{new_id}</code> is now an admin.",
        parse_mode="HTML", reply_markup=kb_back("admin"))
    try:
        await context.bot.send_message(
            new_id,
            "👑 <b>You've been promoted to ADMIN!</b>\n\nUse /start to open the panel.",
            parse_mode="HTML")
    except Exception:
        pass


async def cb_noop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.callback_query.answer()


# ============================================================================
# BOOTSTRAP
# ============================================================================
async def post_init(app: Application):
    await init_db()
    await app.bot.set_my_commands([
        BotCommand("start", "Open main menu"),
        BotCommand("menu",  "Show main menu"),
    ])
    me = await app.bot.get_me()
    log.info(f"Bot online: @{me.username} ({me.id})")
    log.info(f"Admins: {ADMIN_IDS}")
    log.info(f"Engine ready: {GLORY_ENGINE_READY} | Guest gen ready: {GUEST_GEN_READY}")


def main():
    if not BOT_TOKEN or ":" not in BOT_TOKEN:
        print("❌ BOT_TOKEN missing or invalid. Set env var BOT_TOKEN.")
        sys.exit(1)

    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()

    # Handlers
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("menu", cmd_menu))

    # Callbacks
    app.add_handler(CallbackQueryHandler(cb_verify, pattern=r"^verify$"))
    app.add_handler(CallbackQueryHandler(cb_menu, pattern=r"^menu$"))
    app.add_handler(CallbackQueryHandler(cb_launch, pattern=r"^launch$"))
    app.add_handler(CallbackQueryHandler(cb_region, pattern=r"^reg_"))
    app.add_handler(CallbackQueryHandler(cb_refer, pattern=r"^refer$"))
    app.add_handler(CallbackQueryHandler(cb_profile, pattern=r"^profile$"))
    app.add_handler(CallbackQueryHandler(cb_mybots, pattern=r"^mybots$"))
    app.add_handler(CallbackQueryHandler(cb_slot, pattern=r"^slot_\d+$"))
    app.add_handler(CallbackQueryHandler(cb_coupon, pattern=r"^coupon$"))
    app.add_handler(CallbackQueryHandler(cb_buy, pattern=r"^buy$"))

    # Admin
    app.add_handler(CallbackQueryHandler(cb_admin, pattern=r"^admin$"))
    app.add_handler(CallbackQueryHandler(cb_admin_users, pattern=r"^adm_users_\d+$"))
    app.add_handler(CallbackQueryHandler(cb_admin_user_view, pattern=r"^adm_user_\d+$"))
    app.add_handler(CallbackQueryHandler(cb_admin_ban, pattern=r"^adm_ban_\d+$"))
    app.add_handler(CallbackQueryHandler(cb_admin_gift, pattern=r"^adm_gift_\d+$"))
    app.add_handler(CallbackQueryHandler(cb_admin_user_slots, pattern=r"^adm_slots_\d+$"))
    app.add_handler(CallbackQueryHandler(cb_admin_gen_coupon, pattern=r"^adm_gen_coupon$"))
    app.add_handler(CallbackQueryHandler(cb_admin_stats, pattern=r"^adm_stats$"))
    app.add_handler(CallbackQueryHandler(cb_admin_broadcast, pattern=r"^adm_broadcast$"))
    app.add_handler(CallbackQueryHandler(cb_admin_settings, pattern=r"^adm_settings$"))
    app.add_handler(CallbackQueryHandler(cb_admin_engine, pattern=r"^adm_engine$"))
    app.add_handler(CallbackQueryHandler(cb_admin_maint, pattern=r"^adm_maint$"))
    app.add_handler(CallbackQueryHandler(cb_admin_toggle_maint, pattern=r"^adm_toggle_maint$"))
    app.add_handler(CallbackQueryHandler(cb_admin_add_admin, pattern=r"^adm_add_admin$"))
    app.add_handler(CallbackQueryHandler(cb_noop, pattern=r"^noop$"))

    # Message handlers (must be last, in priority order)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_guild_input), group=1)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_coupon_input), group=2)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_gift_input), group=3)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_coupon_create_input), group=4)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_new_admin_input), group=5)
    app.add_handler(MessageHandler(
        (filters.TEXT | filters.PHOTO | filters.VIDEO) & ~filters.COMMAND,
        on_broadcast_input,
    ), group=6)

    log.info("Starting SABBIR XYZ GLORY BOT polling...")
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Shutdown")
    except Exception as e:
        log.exception(f"Fatal: {e}")
        sys.exit(1)