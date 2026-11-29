import os
import json
import time
import random
import asyncio
import aiosqlite
from urllib.parse import urlencode
from datetime import datetime, timezone

from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, CommandObject
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    KeyboardButton,
    KeyboardButtonRequestUsers,
    WebAppInfo,
    LabeledPrice,
    PreCheckoutQuery,
)

# ==============================================================================
# КОНФИГУРАЦИЯ
# ==============================================================================
BOT_TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = int(os.environ.get("ADMIN_ID", "6163599367"))
DB_PATH = os.environ.get("DB_PATH", "bot.db")

CHANNEL_USERNAME = os.environ.get("CHANNEL_USERNAME", "@LarpLiveChan")
SHOP_WEBAPP_URL = os.environ.get("SHOP_WEBAPP_URL", "https://egor499.github.io/cointag-shop/")
PUBLIC_API_URL = os.environ.get("PUBLIC_API_URL", "").rstrip("/")
API_HOST = os.environ.get("API_HOST", "0.0.0.0")
API_PORT = int(os.environ.get("PORT", os.environ.get("API_PORT", "8080")))

COINS_PER_STAR = 25
ADMIN_INFINITE = 999999

BONUS_COINS = 15
BONUS_COOLDOWN = 86400
REF_BONUS_COINS = 25
AUTO_REFRESH_SECONDS = 60
PROMO_INTERVAL_SECONDS = 2 * 3600
PROMO_DELETE_SECONDS = 4 * 3600

# ==============================================================================
# ТАРИФЫ PREMIUM И ПОДАРКИ
# ==============================================================================
PREMIUM_TARIFFS = {
    "1d": {"title": "Премиум на 1 день", "stars": 3, "seconds": 86400},
    "7d": {"title": "Премиум на 7 дней", "stars": 18, "seconds": 7 * 86400},
    "30d": {"title": "Премиум на 30 дней", "stars": 55, "seconds": 30 * 86400},
    "forever": {"title": "Премиум НАВСЕГДА (VIP)", "stars": 149, "seconds": None},
}

TG_GIFTS = {
    "bear": {"id": "bear", "name": "Мишка", "emoji": "🧸", "stars": 15, "coins": 300, "sell_coins": 220},
    "heart": {"id": "heart", "name": "Сердечко", "emoji": "💖", "stars": 25, "coins": 500, "sell_coins": 380},
    "ring": {"id": "ring", "name": "Колечко", "emoji": "💍", "stars": 100, "coins": 1500, "sell_coins": 1150},
}

# ==============================================================================
# КОЛЁСА ФОРТУНЫ РАЗНЫХ РЕДКОСТЕЙ (ЗА ЗВЁЗДЫ XTR)
# ==============================================================================
WHEEL_TIERS = {
    "basic": {
        "id": "basic",
        "name": "Базовое колесо",
        "rarity": "common",
        "badge": "ОБЫЧНОЕ",
        "stars": 10,
        "sectors": [
            {"id": "c25", "label": "25 CoinTag", "emoji": "🪙", "type": "coins", "amount": 25, "chance": 68.0, "color": "#e2e8f0", "text_color": "#0f172a"},
            {"id": "c60", "label": "60 CoinTag", "emoji": "🪙", "type": "coins", "amount": 60, "chance": 26.0, "color": "#7c3aed", "text_color": "#ffffff"},
            {"id": "bear", "label": "Мишка", "emoji": "🧸", "type": "gift", "gift_id": "bear", "chance": 6.0, "color": "#18181b", "text_color": "#f3e8ff"},
        ],
    },
    "neon": {
        "id": "neon",
        "name": "Неоновое колесо",
        "rarity": "rare",
        "badge": "РЕДКОЕ",
        "stars": 35,
        "sectors": [
            {"id": "c100", "label": "100 CoinTag", "emoji": "🪙", "type": "coins", "amount": 100, "chance": 58.0, "color": "#c4b5fd", "text_color": "#1e1b4b"},
            {"id": "c250", "label": "250 CoinTag", "emoji": "💎", "type": "coins", "amount": 250, "chance": 28.0, "color": "#9333ea", "text_color": "#ffffff"},
            {"id": "bear", "label": "Мишка", "emoji": "🧸", "type": "gift", "gift_id": "bear", "chance": 10.0, "color": "#3b0764", "text_color": "#ffffff"},
            {"id": "heart", "label": "Сердечко", "emoji": "💖", "type": "gift", "gift_id": "heart", "chance": 4.0, "color": "#09090b", "text_color": "#f5d0fe"},
        ],
    },
    "legend": {
        "id": "legend",
        "name": "Легендарное колесо",
        "rarity": "legendary",
        "badge": "ЛЕГЕНДАРНОЕ",
        "stars": 100,
        "sectors": [
            {"id": "c350", "label": "350 CoinTag", "emoji": "💎", "type": "coins", "amount": 350, "chance": 55.0, "color": "#ddd6fe", "text_color": "#1e1b4b"},
            {"id": "c900", "label": "900 CoinTag", "emoji": "👑", "type": "coins", "amount": 900, "chance": 27.0, "color": "#7e22ce", "text_color": "#ffffff"},
            {"id": "heart", "label": "Сердечко", "emoji": "💖", "type": "gift", "gift_id": "heart", "chance": 13.0, "color": "#4c1d95", "text_color": "#ffffff"},
            {"id": "ring", "label": "Колечко", "emoji": "💍", "type": "gift", "gift_id": "ring", "chance": 5.0, "color": "#09090b", "text_color": "#fde047"},
        ],
    },
}

# ==============================================================================
# КЕЙСЫ РАЗНЫХ РЕДКОСТЕЙ (ЗА ЗВЁЗДЫ XTR)
# ==============================================================================
CASE_TIERS = {
    "common": {
        "id": "common",
        "name": "Обычный кейс",
        "rarity": "common",
        "badge": "COMMON",
        "stars": 15,
        "drops": [
            {"id": "c30", "label": "30 CoinTag", "emoji": "🪙", "type": "coins", "amount": 30, "chance": 68.0},
            {"id": "c65", "label": "65 CoinTag", "emoji": "🪙", "type": "coins", "amount": 65, "chance": 24.0},
            {"id": "bear", "label": "Мишка", "emoji": "🧸", "type": "gift", "gift_id": "bear", "chance": 7.5},
            {"id": "c500", "label": "500 CoinTag", "emoji": "💎", "type": "coins", "amount": 500, "chance": 0.5},
        ],
    },
    "rare": {
        "id": "rare",
        "name": "Редкий кейс",
        "rarity": "rare",
        "badge": "RARE",
        "stars": 45,
        "drops": [
            {"id": "c110", "label": "110 CoinTag", "emoji": "🪙", "type": "coins", "amount": 110, "chance": 56.0},
            {"id": "c240", "label": "240 CoinTag", "emoji": "💎", "type": "coins", "amount": 240, "chance": 26.0},
            {"id": "bear", "label": "Мишка", "emoji": "🧸", "type": "gift", "gift_id": "bear", "chance": 13.0},
            {"id": "heart", "label": "Сердечко", "emoji": "💖", "type": "gift", "gift_id": "heart", "chance": 5.0},
        ],
    },
    "mythic": {
        "id": "mythic",
        "name": "Мифический кейс",
        "rarity": "mythic",
        "badge": "MYTHIC",
        "stars": 120,
        "drops": [
            {"id": "c350", "label": "350 CoinTag", "emoji": "💎", "type": "coins", "amount": 350, "chance": 50.0},
            {"id": "c750", "label": "750 CoinTag", "emoji": "👑", "type": "coins", "amount": 750, "chance": 27.0},
            {"id": "heart", "label": "Сердечко", "emoji": "💖", "type": "gift", "gift_id": "heart", "chance": 17.0},
            {"id": "ring", "label": "Колечко", "emoji": "💍", "type": "gift", "gift_id": "ring", "chance": 6.0},
        ],
    },
    "royal": {
        "id": "royal",
        "name": "Королевский кейс",
        "rarity": "royal",
        "badge": "ROYAL",
        "stars": 250,
        "drops": [
            {"id": "c800", "label": "800 CoinTag", "emoji": "👑", "type": "coins", "amount": 800, "chance": 45.0},
            {"id": "heart", "label": "Сердечко", "emoji": "💖", "type": "gift", "gift_id": "heart", "chance": 33.0},
            {"id": "ring", "label": "Колечко", "emoji": "💍", "type": "gift", "gift_id": "ring", "chance": 18.0},
            {"id": "c3000", "label": "3000 CoinTag", "emoji": "🔥", "type": "coins", "amount": 3000, "chance": 4.0},
        ],
    },
}

PROMO_CODES = {
    "SUPER": {"coins": 15, "title": "+15 CoinTag"},
    "NEON2026": {"coins": 30, "title": "+30 CoinTag"},
    "START": {"coins": 10, "title": "+10 CoinTag"},
}

GIFT_COIN_AMOUNTS = [100, 500, 1500, 5000]

# ==============================================================================
# СОСТОЯНИЯ В ПАМЯТИ
# ==============================================================================
pending_gift_state: dict[int, dict] = {}
pending_admin_action: dict[int, str] = {}

active_screen_cache: dict[int, dict] = {}
autodel_tasks: dict[int, asyncio.Task] = {}

user_promo_loop_tasks: dict[int, asyncio.Task] = {}
active_promo_cache: dict[tuple[int, int], dict] = {}
promo_autodel_tasks: dict[tuple[int, int], asyncio.Task] = {}

live_drops_feed: list[dict] = [
    {"user": "Alex***", "item": "🧸 Мишка", "source": "Неоновое колесо", "ts": int(time.time()) - 180},
    {"user": "Dima***", "item": "250 CoinTag", "source": "Редкий кейс", "ts": int(time.time()) - 95},
    {"user": "Kira***", "item": "💖 Сердечко", "source": "Мифический кейс", "ts": int(time.time()) - 30},
]

GLOBAL_BOT: Bot | None = None


def make_btn(text: str, style: str | None = None, **kwargs) -> InlineKeyboardButton:
    if style:
        try:
            return InlineKeyboardButton(text=text, style=style, **kwargs)
        except TypeError:
            pass
    return InlineKeyboardButton(text=text, **kwargs)


def is_admin(user_id: int | None) -> bool:
    return bool(user_id is not None and int(user_id) == ADMIN_ID)


def is_premium_active(user: dict | None) -> bool:
    if not user:
        return False
    if is_admin(user.get("user_id")):
        return True
    if user.get("premium_forever"):
        return True
    now_ts = int(time.time())
    return bool(user.get("premium_until") and int(user["premium_until"]) > now_ts)


def format_premium_status(user: dict) -> str:
    if is_admin(user.get("user_id")):
        return "ADMIN / VIP 👑"
    if user.get("premium_forever"):
        return "PREMIUM НАВСЕГДА 👑"
    now_ts = int(time.time())
    if user.get("premium_until") and int(user["premium_until"]) > now_ts:
        dt = datetime.fromtimestamp(int(user["premium_until"]), tz=timezone.utc).strftime("%d.%m.%Y %H:%M UTC")
        return f"PREMIUM до {dt} 👑"
    return "Базовый"


def mask_user_label(user_row: dict | None, fallback_id: int) -> str:
    if user_row:
        uname = (user_row.get("username") or "").strip().lstrip("@")
        if uname:
            return f"@{uname[:3]}***" if len(uname) > 3 else f"@{uname}"
        fname = (user_row.get("full_name") or "").strip()
        if fname:
            return f"{fname[:3]}***"
    s = str(fallback_id)
    return f"ID {s[:3]}***"


def push_live_drop(user_label: str, item_label: str, source_label: str):
    live_drops_feed.insert(
        0,
        {
            "user": user_label,
            "item": item_label,
            "source": source_label,
            "ts": int(time.time()),
        },
    )
    if len(live_drops_feed) > 20:
        del live_drops_feed[20:]


def pick_weighted(entries: list[dict]) -> dict:
    total = sum(float(x.get("chance", 0)) for x in entries)
    r = random.uniform(0, total)
    acc = 0.0
    for item in entries:
        acc += float(item.get("chance", 0))
        if r <= acc:
            return item
    return entries[-1]


# ==============================================================================
# БАЗА ДАННЫХ SQLITE
# ==============================================================================
async def init_db():
    db_dir = os.path.dirname(DB_PATH)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT,
                coins INTEGER DEFAULT 15,
                premium_until INTEGER DEFAULT 0,
                premium_forever INTEGER DEFAULT 0,
                last_bonus INTEGER DEFAULT 0,
                streak_days INTEGER DEFAULT 0,
                referrer_id INTEGER,
                referrals_count INTEGER DEFAULT 0,
                total_opened INTEGER DEFAULT 0
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS user_tickets (
                user_id INTEGER NOT NULL,
                kind TEXT NOT NULL,
                tier_id TEXT NOT NULL,
                qty INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (user_id, kind, tier_id)
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS user_inventory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                gift_id TEXT NOT NULL,
                source TEXT,
                status TEXT NOT NULL DEFAULT 'in_stock',
                created_at INTEGER NOT NULL
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS shop_orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                item_key TEXT NOT NULL,
                coins_spent INTEGER NOT NULL DEFAULT 0,
                inventory_id INTEGER,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at INTEGER NOT NULL
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS used_promos (
                user_id INTEGER NOT NULL,
                code TEXT NOT NULL,
                used_at INTEGER,
                PRIMARY KEY (user_id, code)
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS claimed_rewards (
                claim_key TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                claimed_at INTEGER NOT NULL
            )
            """
        )

        cur = await db.execute("PRAGMA table_info(users)")
        cols = {row[1] for row in await cur.fetchall()}
        if "streak_days" not in cols:
            await db.execute("ALTER TABLE users ADD COLUMN streak_days INTEGER DEFAULT 0")
        if "total_opened" not in cols:
            await db.execute("ALTER TABLE users ADD COLUMN total_opened INTEGER DEFAULT 0")
        await db.commit()


async def user_exists(user_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT 1 FROM users WHERE user_id = ?", (user_id,))
        return (await cur.fetchone()) is not None


async def ensure_user(
    user_id: int,
    username: str | None = None,
    full_name: str | None = None,
    referrer_id: int | None = None,
):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
        row = await cur.fetchone()
        if row is None:
            valid_ref = referrer_id if (referrer_id and referrer_id != user_id) else None
            await db.execute(
                """
                INSERT INTO users (user_id, username, full_name, coins, referrer_id)
                VALUES (?, ?, ?, 15, ?)
                """,
                (user_id, username, full_name, valid_ref),
            )
            if valid_ref:
                ref_cur = await db.execute(
                    "SELECT premium_until, premium_forever FROM users WHERE user_id = ?",
                    (valid_ref,),
                )
                ref_row = await ref_cur.fetchone()
                if ref_row:
                    now_ts = int(time.time())
                    is_ref_prem = is_admin(valid_ref) or bool(ref_row[1]) or (ref_row[0] and ref_row[0] > now_ts)
                    reward = REF_BONUS_COINS * (2 if is_ref_prem else 1)
                    await db.execute(
                        """
                        UPDATE users
                        SET coins = coins + ?, referrals_count = referrals_count + 1
                        WHERE user_id = ?
                        """,
                        (reward, valid_ref),
                    )
            await db.commit()
        else:
            await db.execute(
                """
                UPDATE users
                SET username = COALESCE(?, username),
                    full_name = COALESCE(?, full_name)
                WHERE user_id = ?
                """,
                (username, full_name, user_id),
            )
            await db.commit()


async def get_user(user_id: int) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = await cur.fetchone()
        if not row:
            return None
        cols = [c[0] for c in cur.description]
        return dict(zip(cols, row))


async def cleanup_expired_premiums_db():
    now_ts = int(time.time())
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            UPDATE users
            SET premium_until = 0
            WHERE premium_forever = 0 AND premium_until > 0 AND premium_until <= ?
            """,
            (now_ts,),
        )
        await db.commit()


async def consume_claim_token_once(user_id: int, token: str) -> bool:
    clean = "".join(ch for ch in (token or "") if ch.isalnum() or ch in ("_", "-"))[:72]
    if not clean:
        return False
    claim_key = f"{user_id}:{clean}"
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "INSERT OR IGNORE INTO claimed_rewards (claim_key, user_id, claimed_at) VALUES (?, ?, ?)",
            (claim_key, user_id, int(time.time())),
        )
        await db.commit()
        return cur.rowcount > 0


async def add_coins(target_user_id: int, delta: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT coins FROM users WHERE user_id = ?", (target_user_id,))
        row = await cur.fetchone()
        if not row:
            new_bal = max(0, 15 + delta)
            await db.execute(
                "INSERT INTO users (user_id, coins) VALUES (?, ?)",
                (target_user_id, new_bal),
            )
        else:
            new_bal = max(0, int(row[0] or 0) + delta)
            await db.execute(
                "UPDATE users SET coins = ? WHERE user_id = ?",
                (new_bal, target_user_id),
            )
        await db.commit()
        return new_bal


async def add_ticket(user_id: int, kind: str, tier_id: str, qty: int = 1):
    if is_admin(user_id):
        return
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO user_tickets (user_id, kind, tier_id, qty)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, kind, tier_id)
            DO UPDATE SET qty = MAX(0, user_tickets.qty + excluded.qty)
            """,
            (user_id, kind, tier_id, max(1, qty)),
        )
        await db.commit()


async def get_user_tickets(user_id: int) -> dict:
    wheels = {k: (ADMIN_INFINITE if is_admin(user_id) else 0) for k in WHEEL_TIERS}
    cases = {k: (ADMIN_INFINITE if is_admin(user_id) else 0) for k in CASE_TIERS}
    if is_admin(user_id):
        return {"wheels": wheels, "cases": cases}

    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT kind, tier_id, qty FROM user_tickets WHERE user_id = ?",
            (user_id,),
        )
        for kind, tier_id, qty in await cur.fetchall():
            if kind == "wheel" and tier_id in wheels:
                wheels[tier_id] = max(0, int(qty or 0))
            elif kind == "case" and tier_id in cases:
                cases[tier_id] = max(0, int(qty or 0))
    return {"wheels": wheels, "cases": cases}


async def get_user_inventory(user_id: int) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            """
            SELECT id, gift_id, source, status, created_at
            FROM user_inventory
            WHERE user_id = ? AND status = 'in_stock'
            ORDER BY id DESC
            """,
            (user_id,),
        )
        out = []
        for inv_id, gift_id, source, status, created_at in await cur.fetchall():
            g = TG_GIFTS.get(gift_id)
            if not g:
                continue
            out.append(
                {
                    "inv_id": inv_id,
                    "gift_id": gift_id,
                    "name": g["name"],
                    "emoji": g["emoji"],
                    "stars": g["stars"],
                    "sell_coins": g["sell_coins"],
                    "source": source or "Дроп",
                    "created_at": created_at,
                }
            )
        return out


async def grant_premium(target_user_id: int, tariff_key: str):
    tariff = PREMIUM_TARIFFS[tariff_key]
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT premium_until, premium_forever FROM users WHERE user_id = ?",
            (target_user_id,),
        )
        row = await cur.fetchone()
        if not row:
            await db.execute("INSERT INTO users (user_id, coins) VALUES (?, 15)", (target_user_id,))
            current_until = 0
            current_forever = 0
        else:
            current_until = row[0] or 0
            current_forever = row[1] or 0

        if tariff["seconds"] is None:
            await db.execute("UPDATE users SET premium_forever = 1 WHERE user_id = ?", (target_user_id,))
        elif not current_forever:
            now_ts = int(time.time())
            base_ts = max(now_ts, current_until)
            await db.execute(
                "UPDATE users SET premium_until = ? WHERE user_id = ?",
                (base_ts + tariff["seconds"], target_user_id),
            )
        await db.commit()


# ==============================================================================
# СЕРВЕРНАЯ ЛОГИКА: ДРОП В ИНВЕНТАРЬ, ПОКУПКА В МАГАЗИНЕ И ВЫВОД ПОДАРКОВ
# ==============================================================================
async def execute_server_spin(user_id: int, tier_id: str, client_nonce: str | None = None) -> dict:
    tier = WHEEL_TIERS.get(tier_id)
    if not tier:
        return {"ok": False, "error": "Неизвестный тип колеса"}

    await ensure_user(user_id)
    if client_nonce:
        if not await consume_claim_token_once(user_id, f"spin_{client_nonce}"):
            return {"ok": False, "error": "Запрос уже обработан"}

    async with aiosqlite.connect(DB_PATH) as db:
        if not is_admin(user_id):
            cur = await db.execute(
                "UPDATE user_tickets SET qty = qty - 1 WHERE user_id = ? AND kind = 'wheel' AND tier_id = ? AND qty > 0",
                (user_id, tier_id),
            )
            if cur.rowcount == 0:
                return {"ok": False, "error": "Нет доступных круток для этого колеса"}

        sectors = tier["sectors"]
        won_idx = 0
        won_sector = pick_weighted(sectors)
        for idx, s in enumerate(sectors):
            if s["id"] == won_sector["id"]:
                won_idx = idx
                break

        inv_id = None
        if won_sector["type"] == "coins":
            amt = int(won_sector["amount"])
            await db.execute(
                "UPDATE users SET coins = coins + ?, total_opened = total_opened + 1 WHERE user_id = ?",
                (amt, user_id),
            )
        else:
            gift_id = won_sector["gift_id"]
            ins = await db.execute(
                "INSERT INTO user_inventory (user_id, gift_id, source, status, created_at) VALUES (?, ?, ?, 'in_stock', ?)",
                (user_id, gift_id, tier["name"], int(time.time())),
            )
            inv_id = ins.lastrowid
            await db.execute("UPDATE users SET total_opened = total_opened + 1 WHERE user_id = ?", (user_id,))
        await db.commit()

    user = await get_user(user_id)
    tickets = await get_user_tickets(user_id)
    inventory = await get_user_inventory(user_id)
    push_live_drop(mask_user_label(user, user_id), f"{won_sector['emoji']} {won_sector['label']}", tier["name"])

    return {
        "ok": True,
        "sector_index": won_idx,
        "prize": won_sector,
        "inventory_id": inv_id,
        "coins": user["coins"],
        "tickets": tickets,
        "inventory": inventory,
    }


async def execute_server_case_open(user_id: int, tier_id: str, client_nonce: str | None = None) -> dict:
    tier = CASE_TIERS.get(tier_id)
    if not tier:
        return {"ok": False, "error": "Неизвестный тип кейса"}

    await ensure_user(user_id)
    if client_nonce:
        if not await consume_claim_token_once(user_id, f"case_{client_nonce}"):
            return {"ok": False, "error": "Запрос уже обработан"}

    async with aiosqlite.connect(DB_PATH) as db:
        if not is_admin(user_id):
            cur = await db.execute(
                "UPDATE user_tickets SET qty = qty - 1 WHERE user_id = ? AND kind = 'case' AND tier_id = ? AND qty > 0",
                (user_id, tier_id),
            )
            if cur.rowcount == 0:
                return {"ok": False, "error": "Нет доступных открытий этого кейса"}

        won_drop = pick_weighted(tier["drops"])
        inv_id = None
        if won_drop["type"] == "coins":
            amt = int(won_drop["amount"])
            await db.execute(
                "UPDATE users SET coins = coins + ?, total_opened = total_opened + 1 WHERE user_id = ?",
                (amt, user_id),
            )
        else:
            gift_id = won_drop["gift_id"]
            ins = await db.execute(
                "INSERT INTO user_inventory (user_id, gift_id, source, status, created_at) VALUES (?, ?, ?, 'in_stock', ?)",
                (user_id, gift_id, tier["name"], int(time.time())),
            )
            inv_id = ins.lastrowid
            await db.execute("UPDATE users SET total_opened = total_opened + 1 WHERE user_id = ?", (user_id,))
        await db.commit()

    user = await get_user(user_id)
    tickets = await get_user_tickets(user_id)
    inventory = await get_user_inventory(user_id)
    push_live_drop(mask_user_label(user, user_id), f"{won_drop['emoji']} {won_drop['label']}", tier["name"])

    return {
        "ok": True,
        "prize": won_drop,
        "inventory_id": inv_id,
        "coins": user["coins"],
        "tickets": tickets,
        "inventory": inventory,
    }


async def execute_shop_buy_to_inventory(
    user_id: int,
    gift_id: str,
    client_nonce: str | None = None,
) -> dict:
    """Покупка подарка в магазине за CoinTag: списывает коины и кладёт подарок в инвентарь."""
    gift = TG_GIFTS.get(gift_id)
    if not gift:
        return {"ok": False, "error": "Неизвестный подарок"}

    await ensure_user(user_id)
    if client_nonce:
        if not await consume_claim_token_once(user_id, f"buy_{client_nonce}"):
            return {"ok": False, "error": "Покупка уже обработана"}

    cost = int(gift["coins"])
    async with aiosqlite.connect(DB_PATH) as db:
        if not is_admin(user_id):
            cur = await db.execute(
                "UPDATE users SET coins = coins - ? WHERE user_id = ? AND coins >= ?",
                (cost, user_id, cost),
            )
            if cur.rowcount == 0:
                return {"ok": False, "error": f"Недостаточно CoinTag (нужно {cost})"}
        ins = await db.execute(
            "INSERT INTO user_inventory (user_id, gift_id, source, status, created_at) VALUES (?, ?, 'Магазин CoinTag', 'in_stock', ?)",
            (user_id, gift_id, int(time.time())),
        )
        inv_id = ins.lastrowid
        await db.commit()

    user = await get_user(user_id)
    inventory = await get_user_inventory(user_id)
    push_live_drop(mask_user_label(user, user_id), f"{gift['emoji']} {gift['name']}", "Магазин CoinTag")

    return {
        "ok": True,
        "inventory_id": inv_id,
        "gift": gift,
        "coins": user["coins"],
        "inventory": inventory,
    }


async def notify_admin_withdraw(
    bot: Bot,
    order_id: int,
    user_id: int,
    username: str | None,
    gift: dict,
    spent_coins: int,
    rem_coins: int,
    source_note: str,
):
    uname_str = f"@{username.lstrip('@')}" if username else "без юзернейма"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                make_btn("✅ Подарок отправлен", style="success", callback_data=f"ord:done:{order_id}"),
                make_btn("❌ Отклонить", style="danger", callback_data=f"ord:reject:{order_id}"),
            ]
        ]
    )
    msg_text = (
        f"🛍 <b>Заявка на вывод подарка #{order_id}</b>\n"
        f"👤 Пользователь: <code>{user_id}</code> ({uname_str})\n"
        f"🎁 Подарок: <b>{gift['emoji']} {gift['name']}</b> ({gift['stars']} ★)\n"
        f"📦 Источник: <b>{source_note}</b>\n"
        f"🪙 Списано: <b>{spent_coins} CoinTag</b>\n"
        f"💳 Остаток баланса: <b>{rem_coins} CoinTag</b>"
    )
    try:
        await bot.send_message(ADMIN_ID, msg_text, reply_markup=kb, parse_mode="HTML")
    except Exception as e:
        print(f"[admin_notify] failed: {e}")


async def execute_withdraw_request(
    bot: Bot,
    user_id: int,
    username: str | None,
    gift_id: str | None = None,
    inv_id: int | None = None,
    client_nonce: str | None = None,
) -> dict:
    """
    Запрос на вывод подарка:
    - Доступен только при активном PREMIUM (или админу).
    - Если передан inv_id — берёт подарок из инвентаря и переводит его в статус 'withdrawn'.
    - Если inv_id не передан — списывает стоимость подарка из магазина (если хватает коинов).
    - Создаёт заявку в shop_orders и отправляет уведомление на ADMIN_ID.
    """
    await ensure_user(user_id, username=username)
    await cleanup_expired_premiums_db()
    user = await get_user(user_id)

    if not is_premium_active(user):
        return {"ok": False, "error": "Вывод подарков доступен только с активным 👑 PREMIUM"}

    if client_nonce:
        if not await consume_claim_token_once(user_id, f"wd_{client_nonce}"):
            return {"ok": False, "error": "Заявка уже отправлена"}

    spent_coins = 0
    source_note = "Инвентарь"
    resolved_gift_id = gift_id

    async with aiosqlite.connect(DB_PATH) as db:
        if inv_id is not None:
            cur = await db.execute(
                "SELECT gift_id FROM user_inventory WHERE id = ? AND user_id = ? AND status = 'in_stock'",
                (int(inv_id), user_id),
            )
            row = await cur.fetchone()
            if not row:
                return {"ok": False, "error": "Подарок уже выведен или не найден в инвентаре"}
            resolved_gift_id = row[0]
            upd = await db.execute(
                "UPDATE user_inventory SET status = 'withdrawn' WHERE id = ? AND user_id = ? AND status = 'in_stock'",
                (int(inv_id), user_id),
            )
            if upd.rowcount == 0:
                return {"ok": False, "error": "Не удалось зарезервировать подарок из инвентаря"}
            source_note = f"Из инвентаря (#{inv_id})"
        else:
            if not resolved_gift_id or resolved_gift_id not in TG_GIFTS:
                return {"ok": False, "error": "Неизвестный подарок"}
            cost = int(TG_GIFTS[resolved_gift_id]["coins"])
            if not is_admin(user_id):
                cur = await db.execute(
                    "UPDATE users SET coins = coins - ? WHERE user_id = ? AND coins >= ?",
                    (cost, user_id, cost),
                )
                if cur.rowcount == 0:
                    return {"ok": False, "error": f"Недостаточно CoinTag (нужно {cost})"}
            spent_coins = cost
            source_note = "Прямой вывод из магазина"

        gift = TG_GIFTS.get(resolved_gift_id)
        if not gift:
            return {"ok": False, "error": "Неизвестный подарок"}

        ins = await db.execute(
            """
            INSERT INTO shop_orders (user_id, item_key, coins_spent, inventory_id, status, created_at)
            VALUES (?, ?, ?, ?, 'pending', ?)
            """,
            (user_id, resolved_gift_id, spent_coins, inv_id, int(time.time())),
        )
        order_id = ins.lastrowid
        await db.commit()

    gift = TG_GIFTS[resolved_gift_id]
    updated = await get_user(user_id)
    rem_coins = updated["coins"] if updated else 0
    inventory = await get_user_inventory(user_id)

    await notify_admin_withdraw(
        bot=bot,
        order_id=order_id,
        user_id=user_id,
        username=username or (updated.get("username") if updated else None),
        gift=gift,
        spent_coins=spent_coins,
        rem_coins=rem_coins,
        source_note=source_note,
    )

    try:
        user_msg = (
            f"✅ <b>Заявка #{order_id} на вывод подарка отправлена!</b>\n"
            f"🎁 Подарок: <b>{gift['emoji']} {gift['name']}</b>\n"
            f"📦 Источник: <b>{source_note}</b>\n"
            f"💳 Остаток баланса: <b>{rem_coins} CoinTag</b>\n"
            f"Ожидайте отправку подарка администратором."
        )
        await send_screen_with_autodel(bot, user_id, user_id, "main", user_msg, main_menu_kb(user_id))
    except Exception:
        pass

    return {
        "ok": True,
        "order_id": order_id,
        "coins": rem_coins,
        "inventory": inventory,
    }


async def execute_sell_inventory_item(user_id: int, inv_id: int) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT gift_id FROM user_inventory WHERE id = ? AND user_id = ? AND status = 'in_stock'",
            (int(inv_id), user_id),
        )
        row = await cur.fetchone()
        if not row:
            return {"ok": False, "error": "Предмет уже продан или выведен"}
        gift = TG_GIFTS.get(row[0])
        if not gift:
            return {"ok": False, "error": "Неизвестный предмет"}

        sell_val = int(gift["sell_coins"])
        upd = await db.execute(
            "UPDATE user_inventory SET status = 'sold' WHERE id = ? AND user_id = ? AND status = 'in_stock'",
            (int(inv_id), user_id),
        )
        if upd.rowcount == 0:
            return {"ok": False, "error": "Предмет недоступен"}

        await db.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (sell_val, user_id))
        await db.commit()

    user = await get_user(user_id)
    inventory = await get_user_inventory(user_id)
    return {
        "ok": True,
        "sold_for": sell_val,
        "coins": user["coins"],
        "inventory": inventory,
    }


async def execute_promo_code(user_id: int, raw_code: str) -> dict:
    code = (raw_code or "").strip().upper()
    promo = PROMO_CODES.get(code)
    if not promo:
        return {"ok": False, "error": "Неверный или неактивный промокод"}

    await ensure_user(user_id)
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "INSERT OR IGNORE INTO used_promos (user_id, code, used_at) VALUES (?, ?, ?)",
            (user_id, code, int(time.time())),
        )
        if cur.rowcount == 0:
            return {"ok": False, "error": f"Промокод {code} уже активирован"}
        reward = int(promo["coins"])
        await db.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (reward, user_id))
        await db.commit()

    user = await get_user(user_id)
    return {
        "ok": True,
        "code": code,
        "reward": reward,
        "coins": user["coins"],
    }


# ==============================================================================
# ПОСТРОЕНИЕ URL MINI APP И КЛАВИАТУР БОТА
# ==============================================================================
def build_shop_webapp_url(
    user: dict,
    tickets: dict,
    bot_username: str = "LarplBot",
    close_on_withdraw: bool = False,
) -> str:
    uid = int(user["user_id"])
    admin_flag = 1 if is_admin(uid) else 0
    has_prem = 1 if is_premium_active(user) else 0
    coins = max(0, int(user.get("coins") or 0))

    base_url = SHOP_WEBAPP_URL.split("#", 1)[0].strip()
    sep = "&" if "?" in base_url else "?"
    params = urlencode(
        {
            "user_id": uid,
            "coins": coins,
            "rate": COINS_PER_STAR,
            "has_premium": has_prem,
            "require_premium_withdraw": 1,
            "gifts_to_inventory": 1,
            "is_admin": admin_flag,
            "bot": bot_username,
            "api_url": PUBLIC_API_URL,
            "close_on_withdraw": 1 if close_on_withdraw else 0,
            "tickets": json.dumps(tickets, separators=(",", ":")),
            "v": int(time.time()),
        }
    )
    return f"{base_url}{sep}{params}"


def build_promo_messages(user: dict, tickets: dict, bot_username: str) -> list[tuple[str, InlineKeyboardMarkup]]:
    shop_url = build_shop_webapp_url(user, tickets, bot_username, close_on_withdraw=False)
    webapp = WebAppInfo(url=shop_url)
    return [
        (
            "🎁 <b>Выбирай, какой подарок хочешь 👇</b>\n\n"
            "<blockquote>🧸 Мишка\n💖 Сердечко\n💍 Колечко</blockquote>",
            InlineKeyboardMarkup(inline_keyboard=[[make_btn("💎 Открыть Mini App", style="primary", web_app=webapp)]]),
        ),
        (
            "🎰 <b>Новые кейсы и колёса фортуны уже ждут! 👇</b>",
            InlineKeyboardMarkup(inline_keyboard=[[make_btn("🔥 Испытать удачу", style="success", web_app=webapp)]]),
        ),
    ]


def main_menu_kb(user_id: int | None = None) -> InlineKeyboardMarkup:
    rows = [
        [
            make_btn("👤 Профиль", style="primary", callback_data="menu:profile"),
            make_btn("🎁 Бонус", style="success", callback_data="menu:bonus"),
        ],
        [
            make_btn("👥 Рефералка", style="primary", callback_data="menu:ref"),
            make_btn("🛒 Магазин / Mini App", style="success", callback_data="menu:shop"),
        ],
        [
            make_btn("👑 Премиум", style="primary", callback_data="menu:premium"),
            make_btn("⚡ VIP-раздел", style="success", callback_data="menu:vip"),
        ],
        [
            make_btn("🎁 Подарок другу", style="danger", callback_data="menu:gift"),
        ],
    ]
    if is_admin(user_id):
        rows.append([make_btn("🛠 Админ-панель", style="danger", callback_data="menu:admin")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_panel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                make_btn("📊 Статистика", style="primary", callback_data="adm:stats"),
                make_btn("📣 Рассылка всем", callback_data="adm:broadcast"),
            ],
            [
                make_btn("🪙 Выдать/снять коины", style="success", callback_data="adm:coins"),
                make_btn("👑 Выдать Премиум 30д", style="success", callback_data="adm:prem30"),
            ],
            [make_btn("⬅️ В меню", style="danger", callback_data="menu:main")],
        ]
    )


def back_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[make_btn("⬅️ В меню", style="danger", callback_data="menu:main")]])


def premium_menu_kb(prefix: str = "buy_prem") -> InlineKeyboardMarkup:
    rows = []
    for key, t in PREMIUM_TARIFFS.items():
        btn_style = "success" if key == "forever" else "primary"
        rows.append([make_btn(f"{t['title']} — {t['stars']} ★", style=btn_style, callback_data=f"{prefix}:{key}")])
    rows.append([make_btn("⬅️ В меню", style="danger", callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def shop_webapp_kb(user: dict, tickets: dict, bot_username: str = "LarplBot") -> InlineKeyboardMarkup:
    url = build_shop_webapp_url(user, tickets, bot_username, close_on_withdraw=False)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [make_btn("🛍 Открыть CoinTag Mini App", style="success", web_app=WebAppInfo(url=url))],
            [make_btn("⬅️ В меню", style="danger", callback_data="menu:main")],
        ]
    )


def gift_type_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [make_btn("🪙 Подарить CoinTag", style="primary", callback_data="gift_mode:coins")],
            [make_btn("👑 Подарить Премиум (★)", style="success", callback_data="gift_mode:premium")],
            [make_btn("⬅️ В меню", style="danger", callback_data="menu:main")],
        ]
    )


def pick_contact_reply_kb(button_label: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text=button_label,
                    request_users=KeyboardButtonRequestUsers(request_id=101, user_is_bot=False, max_quantity=1),
                )
            ],
            [KeyboardButton(text="❌ Отмена")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def gift_coins_amounts_kb() -> InlineKeyboardMarkup:
    rows = [[make_btn(f"Подарить {amt} CoinTag", style="success", callback_data=f"gift_coins_amt:{amt}")] for amt in GIFT_COIN_AMOUNTS]
    rows.append([make_btn("⬅️ В меню", style="danger", callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ==============================================================================
# АВТООБНОВЛЕНИЕ АКТУАЛЬНОЙ ВКЛАДКИ КАЖДУЮ МИНУТУ
# ==============================================================================
def clear_user_cache_and_timer(user_id: int, cancel_task: bool = False):
    active_screen_cache.pop(user_id, None)
    task = autodel_tasks.pop(user_id, None)
    if cancel_task and task and not task.done():
        task.cancel()


async def build_screen_payload(bot: Bot, user_id: int, screen: str) -> tuple[str, InlineKeyboardMarkup] | None:
    await cleanup_expired_premiums_db()
    user = await get_user(user_id)
    if not user:
        return None

    tickets = await get_user_tickets(user_id)
    total_wheels = "∞" if is_admin(user_id) else str(sum(tickets["wheels"].values()))
    total_cases = "∞" if is_admin(user_id) else str(sum(tickets["cases"].values()))

    if screen == "profile":
        text = (
            "👤 <b>Твой профиль</b>\n\n"
            f"🆔 ID: <code>{user['user_id']}</code>\n"
            f"🏅 Статус: <b>{format_premium_status(user)}</b>\n"
            f"🪙 Баланс: <b>{user['coins']} CoinTag</b>\n"
            f"🎡 Круток колёс: <b>{total_wheels}</b>\n"
            f"🧳 Кейсов в запасе: <b>{total_cases}</b>\n"
            f"🔥 Стрик бонусов: <b>{user.get('streak_days') or 0} дн.</b>\n"
            f"👥 Приглашено друзей: <b>{user['referrals_count']}</b>"
        )
        return text, back_menu_kb()

    if screen == "ref":
        bot_info = await bot.get_me()
        ref_link = f"https://t.me/{bot_info.username}?start={user_id}"
        text = (
            "👥 <b>Реферальная система</b>\n\n"
            f"За каждого нового друга ты получаешь <b>+{REF_BONUS_COINS} CoinTag</b> (с PREMIUM — x2).\n"
            f"Приглашено друзей: <b>{user['referrals_count']}</b>\n"
            f"Твоя ссылка:\n<code>{ref_link}</code>"
        )
        return text, back_menu_kb()

    if screen == "shop":
        bot_info = await bot.get_me()
        lines = [
            "🛒 <b>Магазин и Рулетка CoinTag</b>",
            f"Твой баланс: <b>{user['coins']} CoinTag</b>",
            "Подарки попадают в инвентарь, а их вывод доступен с <b>PREMIUM</b>.\n",
            "Подарки в каталоге:",
        ]
        for item in TG_GIFTS.values():
            lines.append(f"• {item['emoji']} <b>{item['name']}</b> — <b>{item['coins']} CoinTag</b> ({item['stars']} ★)")
        return "\n".join(lines), shop_webapp_kb(user, tickets, bot_info.username or "LarplBot")

    if screen == "premium":
        text = (
            "👑 <b>Премиум-статус</b>\n"
            f"Текущий статус: <b>{format_premium_status(user)}</b>\n\n"
            "Преимущества PREMIUM:\n"
            "• Доступ к запросу на вывод подарков из инвентаря\n"
            "• x2 награда за приглашённых друзей\n"
            "• +50% к ежедневному бонусу и доступ в VIP-раздел\n\n"
            "Выбери тариф:"
        )
        return text, premium_menu_kb("buy_prem")

    if screen == "vip":
        if not is_premium_active(user):
            return "Добро пожаловать! Выбирай нужный раздел кнопками ниже:", main_menu_kb(user_id)
        text = (
            "⚡ <b>VIP-раздел</b>\n\n"
            "Добро пожаловать в VIP! У тебя активирован повышенный бонус и доступ к выводу подарков в Mini App."
        )
        return text, back_menu_kb()

    if screen == "gift":
        text = (
            "🎁 <b>Раздел «Подарок другу»</b>\n"
            f"Твой текущий баланс: <b>{user['coins']} CoinTag</b>\n\n"
            "Что хочешь подарить пользователю из контактов?"
        )
        return text, gift_type_kb()

    if screen == "admin":
        if not is_admin(user_id):
            return "Добро пожаловать! Выбирай нужный раздел кнопками ниже:", main_menu_kb(user_id)
        return "🛠 <b>Админ-панель</b>\n\nВыбери действие:", admin_panel_kb()

    return "Добро пожаловать! Выбирай нужный раздел кнопками ниже:", main_menu_kb(user_id)


async def _autodel_worker(bot: Bot, user_id: int, chat_id: int, message_id: int, screen: str):
    try:
        await asyncio.sleep(AUTO_REFRESH_SECONDS)
    except asyncio.CancelledError:
        return

    if autodel_tasks.get(user_id) is not asyncio.current_task():
        return

    cached = active_screen_cache.get(user_id)
    if not cached or cached.get("message_id") != message_id:
        return

    current_screen = cached.get("screen") or screen or "main"
    current_chat_id = cached.get("chat_id") or chat_id

    autodel_tasks.pop(user_id, None)
    active_screen_cache.pop(user_id, None)

    try:
        await bot.delete_message(chat_id=current_chat_id, message_id=message_id)
    except Exception:
        pass

    if user_id in active_screen_cache:
        return

    try:
        payload = await build_screen_payload(bot, user_id, current_screen)
        if payload:
            await send_screen_with_autodel(bot, user_id, current_chat_id, current_screen, payload[0], payload[1])
    except Exception as e:
        print(f"[autorefresh] failed user={user_id}: {e}")


async def send_screen_with_autodel(
    bot: Bot,
    user_id: int,
    chat_id: int,
    screen: str,
    text: str,
    kb: InlineKeyboardMarkup,
) -> Message:
    clear_user_cache_and_timer(user_id, cancel_task=True)
    msg = await bot.send_message(chat_id=chat_id, text=text, reply_markup=kb, parse_mode="HTML")
    active_screen_cache[user_id] = {
        "chat_id": msg.chat.id,
        "message_id": msg.message_id,
        "screen": screen,
    }
    autodel_tasks[user_id] = asyncio.create_task(
        _autodel_worker(bot, user_id, msg.chat.id, msg.message_id, screen)
    )
    return msg


async def replace_screen_on_callback(callback: CallbackQuery, screen: str, text: str, kb: InlineKeyboardMarkup):
    user_id = callback.from_user.id
    chat_id = callback.message.chat.id
    old_msg_id = callback.message.message_id

    clear_user_cache_and_timer(user_id, cancel_task=True)
    try:
        await callback.bot.delete_message(chat_id=chat_id, message_id=old_msg_id)
    except Exception:
        pass

    await send_screen_with_autodel(callback.bot, user_id, chat_id, screen, text, kb)
    await callback.answer()


# ==============================================================================
# ПРОМО-РАССЫЛКА
# ==============================================================================
async def _promo_autodel_worker(bot: Bot, chat_id: int, message_id: int):
    key = (chat_id, message_id)
    try:
        await asyncio.sleep(PROMO_DELETE_SECONDS)
    except asyncio.CancelledError:
        active_promo_cache.pop(key, None)
        promo_autodel_tasks.pop(key, None)
        return
    active_promo_cache.pop(key, None)
    promo_autodel_tasks.pop(key, None)
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except Exception:
        pass


async def send_one_random_promo(bot: Bot, user_id: int):
    try:
        user = await get_user(user_id)
        if not user:
            return
        tickets = await get_user_tickets(user_id)
        bot_info = await bot.get_me()
        variants = build_promo_messages(user, tickets, bot_info.username or "LarplBot")
        text, kb = random.choice(variants)
        msg = await bot.send_message(chat_id=user_id, text=text, reply_markup=kb, parse_mode="HTML")
        key = (msg.chat.id, msg.message_id)
        active_promo_cache[key] = {"chat_id": msg.chat.id, "message_id": msg.message_id}
        promo_autodel_tasks[key] = asyncio.create_task(_promo_autodel_worker(bot, msg.chat.id, msg.message_id))
    except Exception:
        pass


async def _user_promo_loop(bot: Bot, user_id: int, send_immediately: bool = False):
    try:
        if send_immediately:
            await send_one_random_promo(bot, user_id)
        while True:
            await asyncio.sleep(PROMO_INTERVAL_SECONDS)
            if user_promo_loop_tasks.get(user_id) is not asyncio.current_task():
                return
            await send_one_random_promo(bot, user_id)
    except asyncio.CancelledError:
        return


def restart_user_promo_timer(bot: Bot, user_id: int, send_immediately: bool = False):
    old = user_promo_loop_tasks.pop(user_id, None)
    if old and not old.done():
        old.cancel()
    user_promo_loop_tasks[user_id] = asyncio.create_task(_user_promo_loop(bot, user_id, send_immediately))


async def init_all_user_promo_timers(bot: Bot):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT user_id FROM users")
        rows = await cur.fetchall()
    for (uid,) in rows:
        if uid not in user_promo_loop_tasks:
            restart_user_promo_timer(bot, uid, send_immediately=False)


# ==============================================================================
# ХЭНДЛЕРЫ TELEGRAM БОТА
# ==============================================================================
async def handle_start(message: Message, command: CommandObject, bot: Bot):
    user_id = message.from_user.id
    args = (command.args or "").strip()
    ref_id = int(args) if args.isdigit() else None

    await ensure_user(user_id, message.from_user.username, message.from_user.full_name, referrer_id=ref_id)
    await cleanup_expired_premiums_db()

    if args.startswith("buy_wheel_") and not is_admin(user_id):
        tier_id = args.replace("buy_wheel_", "", 1)
        tier = WHEEL_TIERS.get(tier_id)
        if tier:
            await message.answer_invoice(
                title=f"Крутка: {tier['name']}",
                description=f"Покупка 1 крутки «{tier['name']}» в CoinTag Mini App",
                payload=f"buy_wheel:{tier_id}",
                currency="XTR",
                prices=[LabeledPrice(label=tier["name"], amount=tier["stars"])],
            )
            return

    if args.startswith("buy_case_") and not is_admin(user_id):
        tier_id = args.replace("buy_case_", "", 1)
        tier = CASE_TIERS.get(tier_id)
        if tier:
            await message.answer_invoice(
                title=f"Кейс: {tier['name']}",
                description=f"Покупка 1 открытия «{tier['name']}» в CoinTag Mini App",
                payload=f"buy_case:{tier_id}",
                currency="XTR",
                prices=[LabeledPrice(label=tier["name"], amount=tier["stars"])],
            )
            return

    if args.startswith("gift_"):
        parts = args.split("_")
        if len(parts) >= 4 and parts[1] == "coins" and parts[2].isdigit() and parts[3].isdigit():
            ok, msg = await send_coins_gift(user_id, int(parts[2]), int(parts[3]), bot)
            await send_screen_with_autodel(bot, user_id, message.chat.id, "main", msg, main_menu_kb(user_id))
            return

    await send_screen_with_autodel(
        bot,
        user_id,
        message.chat.id,
        "main",
        "Добро пожаловать! Выбирай нужный раздел кнопками ниже:",
        main_menu_kb(user_id),
    )
    restart_user_promo_timer(bot, user_id, send_immediately=False)


async def handle_menu_callbacks(callback: CallbackQuery):
    action = callback.data.split(":", 1)[1]
    user_id = callback.from_user.id
    await ensure_user(user_id, callback.from_user.username, callback.from_user.full_name)

    if action == "bonus":
        user = await get_user(user_id)
        now_ts = int(time.time())
        last_bonus = int(user.get("last_bonus") or 0)
        diff = now_ts - last_bonus
        if diff < BONUS_COOLDOWN:
            rem = BONUS_COOLDOWN - diff
            await callback.answer(f"Бонус уже получен! Повтор через {rem // 3600} ч {(rem % 3600) // 60} мин.", show_alert=True)
            return

        streak = (int(user.get("streak_days") or 0) + 1) if diff < BONUS_COOLDOWN * 2 else 1
        prem_mult = 1.5 if is_premium_active(user) else 1.0
        reward = int((BONUS_COINS + min(streak, 7) * 3) * prem_mult)

        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE users SET coins = coins + ?, last_bonus = ?, streak_days = ? WHERE user_id = ?",
                (reward, now_ts, streak, user_id),
            )
            await db.commit()

        extra_txt = ""
        if streak % 7 == 0:
            await add_ticket(user_id, "case", "common", 1)
            extra_txt = " + 1 Обычный кейс за 7 дней стрика!"

        await callback.answer(f"🎁 Получено +{reward} CoinTag (стрик {streak} дн.){extra_txt}", show_alert=True)
        payload = await build_screen_payload(callback.bot, user_id, "profile")
        if payload:
            await replace_screen_on_callback(callback, "profile", payload[0], payload[1])
        return

    if action == "vip":
        user = await get_user(user_id)
        if not is_premium_active(user):
            await callback.answer("🔒 Раздел доступен только владельцам 👑 PREMIUM!", show_alert=True)
            return

    if action == "admin" and not is_admin(user_id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return

    pending_admin_action.pop(user_id, None)
    payload = await build_screen_payload(callback.bot, user_id, action)
    if payload:
        await replace_screen_on_callback(callback, action, payload[0], payload[1])
    else:
        await callback.answer()


async def handle_order_callbacks(callback: CallbackQuery, bot: Bot):
    if not is_admin(callback.from_user.id):
        await callback.answer("Только для администратора.", show_alert=True)
        return

    parts = callback.data.split(":")
    if len(parts) != 3 or not parts[2].isdigit():
        await callback.answer("Некорректные данные.")
        return

    decision = parts[1]
    order_id = int(parts[2])

    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT user_id, item_key, coins_spent, inventory_id, status FROM shop_orders WHERE id = ?",
            (order_id,),
        )
        row = await cur.fetchone()
        if not row:
            await callback.answer("Заявка не найдена.", show_alert=True)
            return
        target_uid, item_key, coins_spent, inv_id, status = row
        if status != "pending":
            await callback.answer(f"Заявка уже обработана ({status}).", show_alert=True)
            return

        new_status = "completed" if decision == "done" else "rejected"
        await db.execute("UPDATE shop_orders SET status = ? WHERE id = ?", (new_status, order_id))

        if decision == "reject":
            if inv_id:
                await db.execute("UPDATE user_inventory SET status = 'in_stock' WHERE id = ?", (inv_id,))
            elif coins_spent > 0:
                await db.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (coins_spent, target_uid))
        await db.commit()

    gift = TG_GIFTS.get(item_key, {"emoji": "🎁", "name": item_key})
    status_label = "✅ ВЫПОЛНЕНО" if decision == "done" else "❌ ОТКЛОНЕНО (предмет/средства возвращены)"
    await callback.message.edit_text(
        f"{callback.message.html_text}\n\n<b>Статус:</b> {status_label}",
        parse_mode="HTML",
    )
    await callback.answer("Статус заявки обновлён!")

    try:
        if decision == "done":
            await bot.send_message(
                target_uid,
                f"🎉 Твой подарок <b>{gift['emoji']} {gift['name']}</b> по заявке <b>#{order_id}</b> отправлен!",
                parse_mode="HTML",
            )
        else:
            await bot.send_message(
                target_uid,
                f"⚠️ Заявка <b>#{order_id}</b> на подарок <b>{gift['emoji']} {gift['name']}</b> отклонена. Подарок возвращён в инвентарь или средства на баланс.",
                parse_mode="HTML",
            )
    except Exception:
        pass


async def handle_admin_callbacks(callback: CallbackQuery, bot: Bot):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return

    sub = callback.data.split(":", 1)[1]
    uid = callback.from_user.id

    if sub == "stats":
        async with aiosqlite.connect(DB_PATH) as db:
            u_cnt, t_coins = await (await db.execute("SELECT COUNT(*), COALESCE(SUM(coins), 0) FROM users")).fetchone()
            (p_orders,) = await (await db.execute("SELECT COUNT(*) FROM shop_orders WHERE status = 'pending'")).fetchone()
        text = (
            "📊 <b>Статистика бота</b>\n\n"
            f"👥 Пользователей: <b>{u_cnt}</b>\n"
            f"🪙 Всего CoinTag в обороте: <b>{t_coins}</b>\n"
            f"🛍 Заявок на вывод в ожидании: <b>{p_orders}</b>"
        )
        await callback.message.edit_text(text, reply_markup=admin_panel_kb(), parse_mode="HTML")
        await callback.answer()
        return

    if sub == "broadcast":
        await callback.answer("Запускаю рассылку...")
        async with aiosqlite.connect(DB_PATH) as db:
            rows = await (await db.execute("SELECT user_id FROM users")).fetchall()
        sent = 0
        for (target_id,) in rows:
            try:
                await send_screen_with_autodel(
                    bot,
                    target_id,
                    target_id,
                    "main",
                    "🔄 <b>CoinTag Mini App обновлён!</b>\nПодарки из кейсов и магазина попадают в инвентарь, а их вывод доступен с PREMIUM 🎰",
                    main_menu_kb(target_id),
                )
                sent += 1
                await asyncio.sleep(0.05)
            except Exception:
                pass
        await callback.message.answer(f"✅ Рассылка завершена. Доставлено: <b>{sent}</b>", parse_mode="HTML")
        return

    if sub == "coins":
        pending_admin_action[uid] = "coins"
        await callback.message.edit_text(
            "🪙 Отправь сообщение в формате:\n<code>USER_ID СУММА</code>\nПример: <code>123456789 500</code>",
            reply_markup=admin_panel_kb(),
            parse_mode="HTML",
        )
        await callback.answer()
        return

    if sub == "prem30":
        pending_admin_action[uid] = "prem30"
        await callback.message.edit_text(
            "👑 Отправь числовой <code>USER_ID</code> для выдачи Премиума на 30 дней:",
            reply_markup=admin_panel_kb(),
            parse_mode="HTML",
        )
        await callback.answer()
        return


async def handle_buy_prem(callback: CallbackQuery):
    tariff_key = callback.data.split(":", 1)[1]
    tariff = PREMIUM_TARIFFS.get(tariff_key)
    if not tariff:
        await callback.answer("Тариф не найден.", show_alert=True)
        return
    await callback.message.answer_invoice(
        title=tariff["title"],
        description=f"Активация статуса «{tariff['title']}» в CoinTag",
        payload=f"buy_prem:{tariff_key}",
        currency="XTR",
        prices=[LabeledPrice(label=tariff["title"], amount=tariff["stars"])],
    )
    await callback.answer()


async def handle_gift_mode(callback: CallbackQuery):
    mode = callback.data.split(":", 1)[1]
    user_id = callback.from_user.id
    user = await get_user(user_id)
    pending_gift_state[user_id] = {"mode": mode}
    label = "📇 Выбрать контакт для подарка CoinTag" if mode == "coins" else "📇 Выбрать контакт для подарка Премиум"
    await callback.message.answer(
        f"Твой баланс: <b>{user['coins']} CoinTag</b>\nНажми кнопку ниже, чтобы выбрать контакт:",
        reply_markup=pick_contact_reply_kb(label),
        parse_mode="HTML",
    )
    await callback.answer()


async def handle_users_shared(message: Message):
    if not message.users_shared or not message.users_shared.users:
        return
    recipient_id = message.users_shared.users[0].user_id
    sender_id = message.from_user.id
    state = pending_gift_state.get(sender_id) or {"mode": "coins"}
    state["recipient_id"] = recipient_id
    pending_gift_state[sender_id] = state

    await message.answer(
        f"✅ Выбран пользователь ID <code>{recipient_id}</code>.",
        reply_markup=ReplyKeyboardRemove(),
        parse_mode="HTML",
    )
    if state.get("mode") == "premium":
        await message.answer(
            f"👑 Выбери тариф Премиума для <code>{recipient_id}</code>:",
            reply_markup=premium_menu_kb("gift_prem_tariff"),
            parse_mode="HTML",
        )
    else:
        await message.answer(
            f"🪙 Выбери сумму CoinTag для <code>{recipient_id}</code>:",
            reply_markup=gift_coins_amounts_kb(),
            parse_mode="HTML",
        )


async def handle_gift_prem_tariff(callback: CallbackQuery):
    tariff_key = callback.data.split(":", 1)[1]
    tariff = PREMIUM_TARIFFS.get(tariff_key)
    state = pending_gift_state.get(callback.from_user.id)
    recipient_id = state.get("recipient_id") if state else None
    if not tariff or not recipient_id:
        await callback.answer("Сначала выбери получателя.", show_alert=True)
        return
    await callback.message.answer_invoice(
        title=f"Подарок: {tariff['title']}",
        description=f"Подарок для пользователя ID {recipient_id}",
        payload=f"gift_prem:{recipient_id}:{tariff_key}",
        currency="XTR",
        prices=[LabeledPrice(label=tariff["title"], amount=tariff["stars"])],
    )
    await callback.answer()


async def send_coins_gift(sender_id: int, recipient_id: int, amount: int, bot: Bot) -> tuple[bool, str]:
    if recipient_id == sender_id:
        return False, "❌ Нельзя подарить CoinTag самому себе."
    if amount <= 0 or not await user_exists(recipient_id):
        return False, "❌ Получатель не найден в боте."
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "UPDATE users SET coins = coins - ? WHERE user_id = ? AND coins >= ?",
            (amount, sender_id, amount),
        )
        if cur.rowcount == 0:
            return False, "❌ Недостаточно CoinTag."
        await db.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (amount, recipient_id))
        await db.commit()
    try:
        await bot.send_message(recipient_id, f"🎁 Тебе подарили <b>{amount} CoinTag</b> от <code>{sender_id}</code>!", parse_mode="HTML")
    except Exception:
        pass
    return True, f"🎁 Ты успешно подарил <b>{amount} CoinTag</b> пользователю <code>{recipient_id}</code>!"


async def handle_gift_coins_amount(callback: CallbackQuery, bot: Bot):
    amt_str = callback.data.split(":", 1)[1]
    state = pending_gift_state.pop(callback.from_user.id, None)
    recipient_id = state.get("recipient_id") if state else None
    if not amt_str.isdigit() or not recipient_id:
        await callback.answer("Получатель не выбран.", show_alert=True)
        return
    ok, msg = await send_coins_gift(callback.from_user.id, recipient_id, int(amt_str), bot)
    await replace_screen_on_callback(callback, "main", msg, main_menu_kb(callback.from_user.id))


async def handle_pre_checkout(pre_checkout_query: PreCheckoutQuery):
    await pre_checkout_query.answer(ok=True)


async def handle_successful_payment(message: Message, bot: Bot):
    sp = message.successful_payment
    if not sp:
        return
    user_id = message.from_user.id
    parts = (sp.invoice_payload or "").split(":")
    bot_info = await bot.get_me()
    bot_uname = bot_info.username or "LarplBot"

    if len(parts) == 2 and parts[0] == "buy_wheel" and parts[1] in WHEEL_TIERS:
        tier_id = parts[1]
        await add_ticket(user_id, "wheel", tier_id, 1)
        user = await get_user(user_id)
        tickets = await get_user_tickets(user_id)
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [make_btn("🎡 Открыть Mini App", style="success", web_app=WebAppInfo(url=build_shop_webapp_url(user, tickets, bot_uname)))]
            ]
        )
        await message.answer(
            f"✅ Оплата прошла! Начислена <b>1 крутка</b> «{WHEEL_TIERS[tier_id]['name']}».",
            reply_markup=kb,
            parse_mode="HTML",
        )
        return

    if len(parts) == 2 and parts[0] == "buy_case" and parts[1] in CASE_TIERS:
        tier_id = parts[1]
        await add_ticket(user_id, "case", tier_id, 1)
        user = await get_user(user_id)
        tickets = await get_user_tickets(user_id)
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [make_btn("🧳 Открыть Mini App", style="success", web_app=WebAppInfo(url=build_shop_webapp_url(user, tickets, bot_uname)))]
            ]
        )
        await message.answer(
            f"✅ Оплата прошла! Начислено <b>1 открытие</b> «{CASE_TIERS[tier_id]['name']}».",
            reply_markup=kb,
            parse_mode="HTML",
        )
        return

    if len(parts) == 2 and parts[0] == "buy_prem" and parts[1] in PREMIUM_TARIFFS:
        await grant_premium(user_id, parts[1])
        await message.answer(
            f"👑 Активирован статус <b>{PREMIUM_TARIFFS[parts[1]]['title']}</b>!",
            reply_markup=main_menu_kb(user_id),
            parse_mode="HTML",
        )
        return

    if len(parts) == 3 and parts[0] == "gift_prem" and parts[1].isdigit() and parts[2] in PREMIUM_TARIFFS:
        rec_id = int(parts[1])
        await grant_premium(rec_id, parts[2])
        await message.answer(f"🎁 Подарок отправлен пользователю <code>{rec_id}</code>!", reply_markup=main_menu_kb(user_id), parse_mode="HTML")
        try:
            await bot.send_message(rec_id, f"👑 Тебе подарили <b>{PREMIUM_TARIFFS[parts[2]]['title']}</b>!", parse_mode="HTML")
        except Exception:
            pass


async def handle_webapp_data(message: Message, bot: Bot):
    """Резервный канал через tg.sendData."""
    if not message.web_app_data:
        return
    user_id = message.from_user.id
    await ensure_user(user_id, message.from_user.username, message.from_user.full_name)
    try:
        payload = json.loads(message.web_app_data.data)
    except Exception:
        return

    action = payload.get("action")
    nonce = str(payload.get("nonce") or "")

    if action == "buy_gift" or action == "shop_buy":
        gift_id = str(payload.get("item_id") or payload.get("gift_id") or "")
        await execute_shop_buy_to_inventory(user_id=user_id, gift_id=gift_id, client_nonce=nonce)
    elif action == "shop_withdraw" or action == "withdraw_gift":
        gift_id = str(payload.get("item_id") or payload.get("gift_id") or "")
        inv_id = payload.get("inv_id")
        await execute_withdraw_request(
            bot=bot,
            user_id=user_id,
            username=message.from_user.username,
            gift_id=gift_id,
            inv_id=int(inv_id) if inv_id is not None else None,
            client_nonce=nonce,
        )
    elif action == "spin_wheel":
        await execute_server_spin(user_id, str(payload.get("tier_id") or "basic"), nonce)
    elif action == "open_case":
        await execute_server_case_open(user_id, str(payload.get("tier_id") or "common"), nonce)
    elif action == "claim_promo":
        await execute_promo_code(user_id, str(payload.get("code") or ""))


async def handle_text_messages(message: Message, bot: Bot):
    if message.text and message.text.strip() == "❌ Отмена":
        pending_gift_state.pop(message.from_user.id, None)
        pending_admin_action.pop(message.from_user.id, None)
        await message.answer("Действие отменено.", reply_markup=ReplyKeyboardRemove())
        await send_screen_with_autodel(
            bot,
            message.from_user.id,
            message.chat.id,
            "main",
            "Добро пожаловать! Выбирай нужный раздел кнопками ниже:",
            main_menu_kb(message.from_user.id),
        )
        return

    if not is_admin(message.from_user.id):
        return

    action = pending_admin_action.pop(message.from_user.id, None)
    if not action or not message.text:
        return

    raw = message.text.strip()
    if action == "coins":
        parts = raw.split()
        if len(parts) != 2 or not parts[0].isdigit() or not parts[1].lstrip("-").isdigit():
            await message.answer("❌ Формат: <code>USER_ID СУММА</code>", reply_markup=admin_panel_kb(), parse_mode="HTML")
            return
        tid, delta = int(parts[0]), int(parts[1])
        bal = await add_coins(tid, delta)
        await message.answer(f"✅ Баланс <code>{tid}</code>: <b>{bal} CoinTag</b>", reply_markup=admin_panel_kb(), parse_mode="HTML")
    elif action == "prem30" and raw.isdigit():
        tid = int(raw)
        await grant_premium(tid, "30d")
        await message.answer(f"✅ Выдан Премиум 30д пользователю <code>{tid}</code>", reply_markup=admin_panel_kb(), parse_mode="HTML")


# ==============================================================================
# ВСТРОЕННЫЙ HTTP API ДЛЯ СИНХРОНИЗАЦИИ С MINI APP (AIOHTTP)
# ==============================================================================
def cors_headers() -> dict:
    return {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
    }


async def api_options(request: web.Request):
    return web.Response(status=204, headers=cors_headers())


async def api_get_state(request: web.Request):
    uid_raw = request.query.get("user_id", "0")
    if not uid_raw.isdigit() or int(uid_raw) <= 0:
        return web.json_response({"ok": False, "error": "invalid user_id"}, status=400, headers=cors_headers())

    user_id = int(uid_raw)
    uname = request.query.get("username") or None
    fname = request.query.get("first_name") or None
    await ensure_user(user_id, username=uname, full_name=fname)
    await cleanup_expired_premiums_db()

    user = await get_user(user_id)
    tickets = await get_user_tickets(user_id)
    inventory = await get_user_inventory(user_id)

    return web.json_response(
        {
            "ok": True,
            "user_id": user_id,
            "coins": user["coins"],
            "has_premium": is_premium_active(user),
            "require_premium_withdraw": True,
            "gifts_to_inventory": True,
            "is_admin": is_admin(user_id),
            "streak_days": user.get("streak_days") or 0,
            "referrals_count": user.get("referrals_count") or 0,
            "tickets": tickets,
            "inventory": inventory,
            "wheels_config": list(WHEEL_TIERS.values()),
            "cases_config": list(CASE_TIERS.values()),
            "gifts_config": list(TG_GIFTS.values()),
            "live_feed": live_drops_feed[:12],
        },
        headers=cors_headers(),
    )


async def api_post_action(request: web.Request):
    try:
        data = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "invalid json"}, status=400, headers=cors_headers())

    user_id = int(data.get("user_id") or 0)
    if user_id <= 0:
        return web.json_response({"ok": False, "error": "invalid user_id"}, status=400, headers=cors_headers())

    action = str(data.get("action") or "")
    nonce = str(data.get("nonce") or "")
    username = str(data.get("username") or "").lstrip("@") or None

    if action == "spin_wheel":
        res = await execute_server_spin(user_id, str(data.get("tier_id") or "basic"), nonce)
        return web.json_response(res, headers=cors_headers())

    if action == "open_case":
        res = await execute_server_case_open(user_id, str(data.get("tier_id") or "common"), nonce)
        return web.json_response(res, headers=cors_headers())

    if action == "buy_gift" or action == "shop_buy":
        gift_id = str(data.get("item_id") or data.get("gift_id") or "")
        res = await execute_shop_buy_to_inventory(user_id=user_id, gift_id=gift_id, client_nonce=nonce)
        return web.json_response(res, headers=cors_headers())

    if action == "shop_withdraw" or action == "withdraw_gift":
        assert GLOBAL_BOT is not None
        gift_id = str(data.get("item_id") or data.get("gift_id") or "")
        inv_id = data.get("inv_id")
        res = await execute_withdraw_request(
            bot=GLOBAL_BOT,
            user_id=user_id,
            username=username,
            gift_id=gift_id,
            inv_id=int(inv_id) if inv_id is not None else None,
            client_nonce=nonce,
        )
        return web.json_response(res, headers=cors_headers())

    if action == "sell_inventory":
        inv_id = int(data.get("inv_id") or 0)
        res = await execute_sell_inventory_item(user_id, inv_id)
        return web.json_response(res, headers=cors_headers())

    if action == "claim_promo":
        res = await execute_promo_code(user_id, str(data.get("code") or ""))
        return web.json_response(res, headers=cors_headers())

    return web.json_response({"ok": False, "error": "unknown action"}, status=400, headers=cors_headers())


async def start_api_server():
    app = web.Application()
    app.router.add_route("OPTIONS", "/api/{tail:.*}", api_options)
    app.router.add_get("/api/state", api_get_state)
    app.router.add_post("/api/action", api_post_action)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, API_HOST, API_PORT)
    await site.start()
    print(f"[api] HTTP API started on http://{API_HOST}:{API_PORT}")


# ==============================================================================
# ТОЧКА ВХОДА
# ==============================================================================
async def main():
    global GLOBAL_BOT
    await init_db()
    bot = Bot(token=BOT_TOKEN)
    GLOBAL_BOT = bot
    dp = Dispatcher()

    dp.message.register(handle_start, CommandStart())
    dp.message.register(handle_webapp_data, F.web_app_data)
    dp.message.register(handle_users_shared, F.users_shared)
    dp.message.register(handle_successful_payment, F.successful_payment)

    dp.callback_query.register(handle_menu_callbacks, F.data.startswith("menu:"))
    dp.callback_query.register(handle_order_callbacks, F.data.startswith("ord:"))
    dp.callback_query.register(handle_admin_callbacks, F.data.startswith("adm:"))
    dp.callback_query.register(handle_buy_prem, F.data.startswith("buy_prem:"))
    dp.callback_query.register(handle_gift_mode, F.data.startswith("gift_mode:"))
    dp.callback_query.register(handle_gift_prem_tariff, F.data.startswith("gift_prem_tariff:"))
    dp.callback_query.register(handle_gift_coins_amount, F.data.startswith("gift_coins_amt:"))

    dp.pre_checkout_query.register(handle_pre_checkout)
    dp.message.register(handle_text_messages, F.text)

    await start_api_server()
    await init_all_user_promo_timers(bot)

    try:
        await dp.start_polling(bot)
    finally:
        for task in list(user_promo_loop_tasks.values()):
            if not task.done():
                task.cancel()
        for task in list(autodel_tasks.values()):
            if not task.done():
                task.cancel()
        for task in list(promo_autodel_tasks.values()):
            if not task.done():
                task.cancel()


if __name__ == "__main__":
    asyncio.run(main())
