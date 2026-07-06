
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from typing import Optional

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REQUIREMENTS_PATH = os.path.join(SCRIPT_DIR, "requirements.txt")
ENV_PATH = os.path.join(SCRIPT_DIR, ".env")
DB_PATH = os.path.join(SCRIPT_DIR, "bot.db")

REQUIREMENTS_CONTENT = 'python-telegram-bot[job-queue]==21.6\n'

ENV_TEMPLATE = """\
BOT_TOKEN=

OWNER_TELEGRAM_IDS=634768824,6804446173

APPLE_ID_PRICE_TOMAN=10000
"""

def ensure_requirements_file() -> None:
    if not os.path.exists(REQUIREMENTS_PATH):
        with open(REQUIREMENTS_PATH, "w", encoding="utf-8") as f:
            f.write(REQUIREMENTS_CONTENT)
        print(f"[setup] requirements.txt ساخته شد: {REQUIREMENTS_PATH}")

def ensure_env_file() -> bool:
    if os.path.exists(ENV_PATH):
        return True
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.write(ENV_TEMPLATE)
    print(f"[setup] فایل .env ساخته شد: {ENV_PATH}")
    return False

def load_env_file() -> dict[str, str]:
    values: dict[str, str] = {}
    if not os.path.exists(ENV_PATH):
        return values
    with open(ENV_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values

def ensure_dependencies_installed() -> None:
    try:
        import telegram

        return
    except ImportError:
        pass

    print("[setup] پکیج python-telegram-bot نصب نیست. در حال نصب خودکار...")
    try:
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "-r", REQUIREMENTS_PATH]
        )
    except Exception as err:
        print(
            "[error] نصب خودکار پکیج‌ها ناموفق بود. لطفاً دستی اجرا کنید:\n"
            f"    {sys.executable} -m pip install -r {REQUIREMENTS_PATH}\n"
            f"خطا: {err}"
        )
        sys.exit(1)

    print("[setup] نصب انجام شد. راه‌اندازی مجدد اسکریپت...")
    os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)])

ensure_requirements_file()
env_existed = ensure_env_file()
ensure_dependencies_installed()

_env = load_env_file()
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip() or _env.get("BOT_TOKEN", "").strip() or "8688259836:AAHsOcxUlTQLQONcIEXEBWu2RNwP-OQKUYo"
_owner_ids_raw = (
    os.environ.get("OWNER_TELEGRAM_IDS", "").strip()
    or _env.get("OWNER_TELEGRAM_IDS", "").strip()
    or "634768824,6804446173"
)
OWNER_TELEGRAM_IDS: set[int] = {
    int(x.strip()) for x in _owner_ids_raw.split(",") if x.strip().isdigit()
}
if not OWNER_TELEGRAM_IDS:
    OWNER_TELEGRAM_IDS = {634768824, 6804446173}
DEFAULT_APPLE_ID_PRICE_TOMAN = int(
    _env.get("APPLE_ID_PRICE_TOMAN", "10000") or "10000"
)

if not BOT_TOKEN:
    print(
        "[error] توکن ربات خالیه.\n"
        "لطفاً متغیر محیطی BOT_TOKEN رو تنظیم کنید یا فایل .env رو پر کنید."
    )
    sys.exit(1)

import logging

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    Update,
)
from telegram.constants import ChatMemberStatus
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    ChatMemberHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
)
logger = logging.getLogger("ofoogh_tell_bot")

REQUIRED_CHANNEL_USERNAME = "@ofogh_tell"
REQUIRED_CHANNEL_URL = "https://t.me/ofogh_tell"
SUPPORT_USERNAME = "@i_nstrn7"

DEFAULT_CARD_NUMBER = "6025 1234 5214 5785 47"
DEFAULT_CARD_HOLDER = "پشتیبانی افق تل"

MEMBER_STATUSES = {
    ChatMemberStatus.OWNER,
    ChatMemberStatus.ADMINISTRATOR,
    ChatMemberStatus.MEMBER,
    ChatMemberStatus.RESTRICTED,
}

MENU_BUY_VPN = "خرید وی‌پی‌ان"
MENU_TOP_UP = "افزایش موجودی"
MENU_MY_ACCOUNT = "حساب من"
MENU_SUPPORT = "ارتباط با پشتیبانی"
MENU_BUY_APPLE_ID = "خرید اپل آیدی"

MENU_CHANGE_CARD = "تغییر شماره کارت"
MENU_ADD_CONFIG = "افزودن کانفیگ"
MENU_ADD_APPLE_ID = "افزودن اپل آیدی"
MENU_CHANGE_APPLE_ID_PRICE = "تغییر قیمت اپل آیدی"
MENU_CHANGE_VPN_PRICE = "تغییر قیمت وی‌پی‌ان"
MENU_MANAGE_REQUIRED_CHANNELS = "عضویت اجباری"

CHECK_MEMBERSHIP_ACTION = "check_membership"
TOPUP_CARD_ACTION = "topup_card_transfer"
BUY_APPLE_ID_ACTION = "buy_apple_id"
ADD_NEW_PLAN_ACTION = "add_new_plan"
SELECT_PLAN_ACTION_PREFIX = "select_plan:"
BUY_VPN_PLAN_ACTION_PREFIX = "buy_vpn_plan:"
CHANGE_PLAN_PRICE_ACTION_PREFIX = "change_plan_price:"
ADD_REQUIRED_CHANNEL_ACTION = "add_req_ch"
REMOVE_REQUIRED_CHANNEL_PREFIX = "remove_req_ch:"

APPLE_ID_PRICE_KEY = "apple_id_price_toman"
VPN_CONFIG_PRICE_KEY = "vpn_config_price_toman"
CARD_NUMBER_KEY = "bank_card_number"
CARD_HOLDER_KEY = "bank_card_holder_name"
REQUIRED_CHANNELS_KEY = "required_channels"

def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [MENU_BUY_VPN, MENU_BUY_APPLE_ID],
            [MENU_TOP_UP, MENU_MY_ACCOUNT],
            [MENU_SUPPORT],
        ],
        resize_keyboard=True,
    )

def owner_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [MENU_ADD_CONFIG, MENU_ADD_APPLE_ID],
            [MENU_CHANGE_CARD],
            [MENU_CHANGE_APPLE_ID_PRICE, MENU_CHANGE_VPN_PRICE],
            [MENU_MANAGE_REQUIRED_CHANNELS],
        ],
        resize_keyboard=True,
    )

def join_prompt_keyboard(missing: list[str]) -> InlineKeyboardMarkup:
    rows = []
    for uname in missing:
        clean = uname.lstrip("@")
        rows.append([InlineKeyboardButton(f"عضویت در {uname}", url=f"https://t.me/{clean}")])
    rows.append([InlineKeyboardButton("عضو شدم، بررسی کن ✅", callback_data=CHECK_MEMBERSHIP_ACTION)])
    return InlineKeyboardMarkup(rows)

def fa_number(n: int) -> str:
    return f"{n:,}".replace(",", "٬")

_conn = sqlite3.connect(DB_PATH, check_same_thread=False)
_conn.row_factory = sqlite3.Row

def init_db() -> None:
    cur = _conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS bot_users (
            telegram_user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            last_name TEXT,
            balance INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS bot_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS inventory_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            data TEXT NOT NULL,
            delivered INTEGER NOT NULL DEFAULT 0,
            delivered_to_user_id INTEGER,
            delivered_at TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS telegram_members (
            telegram_user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            last_name TEXT,
            status TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS vpn_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS topup_requests (
            request_id TEXT PRIMARY KEY,
            telegram_user_id INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )
    _conn.commit()

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def ensure_bot_user(user) -> int:
    cur = _conn.cursor()
    now = _now()
    cur.execute(
        """
        INSERT INTO bot_users (telegram_user_id, username, first_name, last_name, balance, created_at, updated_at)
        VALUES (?, ?, ?, ?, 0, ?, ?)
        ON CONFLICT(telegram_user_id) DO UPDATE SET
            username=excluded.username,
            first_name=excluded.first_name,
            last_name=excluded.last_name,
            updated_at=excluded.updated_at
        """,
        (user.id, user.username, user.first_name, user.last_name, now, now),
    )
    _conn.commit()
    row = cur.execute(
        "SELECT balance FROM bot_users WHERE telegram_user_id = ?", (user.id,)
    ).fetchone()
    return row["balance"] if row else 0

def get_balance(telegram_user_id: int) -> int:
    row = _conn.execute(
        "SELECT balance FROM bot_users WHERE telegram_user_id = ?",
        (telegram_user_id,),
    ).fetchone()
    return row["balance"] if row else 0

def increment_balance(telegram_user_id: int, amount: int) -> int:
    cur = _conn.cursor()
    cur.execute(
        "UPDATE bot_users SET balance = balance + ?, updated_at = ? WHERE telegram_user_id = ?",
        (amount, _now(), telegram_user_id),
    )
    _conn.commit()
    return get_balance(telegram_user_id)

def try_deduct_balance(telegram_user_id: int, amount: int) -> Optional[int]:
    cur = _conn.cursor()
    cur.execute(
        "UPDATE bot_users SET balance = balance - ?, updated_at = ? "
        "WHERE telegram_user_id = ? AND balance >= ?",
        (amount, _now(), telegram_user_id, amount),
    )
    _conn.commit()
    if cur.rowcount == 0:
        return None
    return get_balance(telegram_user_id)

def get_setting(key: str) -> Optional[str]:
    row = _conn.execute(
        "SELECT value FROM bot_settings WHERE key = ?", (key,)
    ).fetchone()
    return row["value"] if row else None

def set_setting(key: str, value: str) -> None:
    _conn.execute(
        """
        INSERT INTO bot_settings (key, value, updated_at) VALUES (?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
        """,
        (key, value, _now()),
    )
    _conn.commit()

def get_apple_id_price() -> int:
    value = get_setting(APPLE_ID_PRICE_KEY)
    try:
        parsed = int(value) if value else 0
    except ValueError:
        parsed = 0
    return parsed if parsed > 0 else DEFAULT_APPLE_ID_PRICE_TOMAN

def set_apple_id_price(price: int) -> None:
    set_setting(APPLE_ID_PRICE_KEY, str(price))

def get_vpn_config_price() -> Optional[int]:
    value = get_setting(VPN_CONFIG_PRICE_KEY)
    try:
        parsed = int(value) if value else 0
    except ValueError:
        parsed = 0
    return parsed if parsed > 0 else None

def set_vpn_config_price(price: int) -> None:
    set_setting(VPN_CONFIG_PRICE_KEY, str(price))

def get_vpn_plan_price(plan_id: int) -> Optional[int]:
    value = get_setting(f"vpn_plan_price_{plan_id}")
    try:
        parsed = int(value) if value else 0
    except ValueError:
        parsed = 0
    return parsed if parsed > 0 else None

def set_vpn_plan_price(plan_id: int, price: int) -> None:
    set_setting(f"vpn_plan_price_{plan_id}", str(price))

def get_required_channels() -> list[str]:
    value = get_setting(REQUIRED_CHANNELS_KEY)
    if not value:
        return []
    try:
        return json.loads(value)
    except Exception:
        return []

def add_required_channel(username: str) -> bool:
    channels = get_required_channels()
    if username.lower() in [c.lower() for c in channels]:
        return False
    channels.append(username)
    set_setting(REQUIRED_CHANNELS_KEY, json.dumps(channels))
    return True

def remove_required_channel(username: str) -> None:
    channels = [c for c in get_required_channels() if c.lower() != username.lower()]
    set_setting(REQUIRED_CHANNELS_KEY, json.dumps(channels))

def get_card_transfer_info() -> tuple[str, str]:
    card_number = get_setting(CARD_NUMBER_KEY) or DEFAULT_CARD_NUMBER
    holder_name = get_setting(CARD_HOLDER_KEY) or DEFAULT_CARD_HOLDER
    return card_number, holder_name

def set_card_transfer_info(card_number: str, holder_name: str) -> None:
    set_setting(CARD_NUMBER_KEY, card_number)
    set_setting(CARD_HOLDER_KEY, holder_name)

def add_inventory_item(item_type: str, data: dict) -> None:
    _conn.execute(
        "INSERT INTO inventory_items (type, data, delivered, created_at) VALUES (?, ?, 0, ?)",
        (item_type, json.dumps(data, ensure_ascii=False), _now()),
    )
    _conn.commit()

def claim_inventory_item(item_type: str, telegram_user_id: int) -> Optional[dict]:
    cur = _conn.cursor()
    row = cur.execute(
        "SELECT id, data FROM inventory_items WHERE type = ? AND delivered = 0 ORDER BY id ASC LIMIT 1",
        (item_type,),
    ).fetchone()
    if not row:
        return None
    cur.execute(
        "UPDATE inventory_items SET delivered = 1, delivered_to_user_id = ?, delivered_at = ? WHERE id = ?",
        (telegram_user_id, _now(), row["id"]),
    )
    _conn.commit()
    return {"id": row["id"], "data": json.loads(row["data"])}

def count_available_inventory(item_type: str) -> int:
    row = _conn.execute(
        "SELECT COUNT(*) AS c FROM inventory_items WHERE type = ? AND delivered = 0",
        (item_type,),
    ).fetchone()
    return row["c"] if row else 0

def claim_inventory_item_by_plan(item_type: str, plan_id: int, telegram_user_id: int) -> Optional[dict]:
    cur = _conn.cursor()
    rows = cur.execute(
        "SELECT id, data FROM inventory_items WHERE type = ? AND delivered = 0 ORDER BY id ASC",
        (item_type,),
    ).fetchall()
    for row in rows:
        data = json.loads(row["data"])
        if data.get("plan_id") == plan_id:
            cur.execute(
                "UPDATE inventory_items SET delivered = 1, delivered_to_user_id = ?, delivered_at = ? WHERE id = ?",
                (telegram_user_id, _now(), row["id"]),
            )
            _conn.commit()
            return {"id": row["id"], "data": data}
    return None

def count_available_inventory_by_plan(item_type: str, plan_id: int) -> int:
    rows = _conn.execute(
        "SELECT data FROM inventory_items WHERE type = ? AND delivered = 0",
        (item_type,),
    ).fetchall()
    return sum(1 for row in rows if json.loads(row["data"]).get("plan_id") == plan_id)

def create_vpn_plan(name: str, description: str) -> int:
    cur = _conn.cursor()
    cur.execute(
        "INSERT INTO vpn_plans (name, description, created_at) VALUES (?, ?, ?)",
        (name, description, _now()),
    )
    _conn.commit()
    return cur.lastrowid

def get_vpn_plans() -> list[sqlite3.Row]:
    return _conn.execute("SELECT * FROM vpn_plans ORDER BY id ASC").fetchall()

def get_vpn_plan(plan_id: int) -> Optional[sqlite3.Row]:
    return _conn.execute(
        "SELECT * FROM vpn_plans WHERE id = ?", (plan_id,)
    ).fetchone()

def record_member_update(user, status: str) -> None:
    _conn.execute(
        """
        INSERT INTO telegram_members (telegram_user_id, username, first_name, last_name, status, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(telegram_user_id) DO UPDATE SET
            username=excluded.username,
            first_name=excluded.first_name,
            last_name=excluded.last_name,
            status=excluded.status,
            updated_at=excluded.updated_at
        """,
        (user.id, user.username, user.first_name, user.last_name, status, _now()),
    )
    _conn.commit()

def get_recent_members(limit: int = 50) -> list[sqlite3.Row]:
    return _conn.execute(
        "SELECT * FROM telegram_members ORDER BY updated_at DESC LIMIT ?", (limit,)
    ).fetchall()

owner_pending: dict[int, dict] = {}
pending_topup: dict[int, dict] = {}

def create_topup_request(telegram_user_id: int, amount: int) -> str:
    import uuid
    request_id = str(uuid.uuid4())
    _conn.execute(
        "INSERT INTO topup_requests (request_id, telegram_user_id, amount, created_at) VALUES (?, ?, ?, ?)",
        (request_id, telegram_user_id, amount, _now()),
    )
    _conn.commit()
    return request_id

def pop_topup_request(request_id: str) -> Optional[dict]:
    row = _conn.execute(
        "SELECT telegram_user_id, amount FROM topup_requests WHERE request_id = ?",
        (request_id,),
    ).fetchone()
    if not row:
        return None
    _conn.execute("DELETE FROM topup_requests WHERE request_id = ?", (request_id,))
    _conn.commit()
    return {"telegram_user_id": row["telegram_user_id"], "amount": row["amount"]}

def is_owner(user_id: Optional[int]) -> bool:
    return user_id is not None and user_id in OWNER_TELEGRAM_IDS

async def get_missing_channels(bot, user_id: int) -> list[str]:
    missing = []
    for uname in get_required_channels():
        try:
            member = await bot.get_chat_member(uname, user_id)
            if member.status not in MEMBER_STATUSES:
                missing.append(uname)
        except Exception:
            missing.append(uname)
    return missing

async def is_channel_admin(bot, user_id: int) -> bool:
    channels = get_required_channels()
    if not channels:
        return False
    try:
        admins = await bot.get_chat_administrators(channels[0])
        return any(admin.user.id == user_id for admin in admins)
    except Exception as err:
        logger.error("Failed to fetch channel administrators: %s", err)
        return False

async def pass_membership_gate(update: Update) -> bool:
    user = update.effective_user
    if user is None:
        return False
    if is_owner(user.id):
        return True

    channels = get_required_channels()
    if not channels:
        return True

    missing = await get_missing_channels(update.get_bot(), user.id)
    if not missing:
        return True

    message = update.effective_message
    if message is not None:
        names = "، ".join(missing)
        await message.reply_text(
            f"برای استفاده از ربات باید عضو کانال‌/گروه‌های زیر بشید:\n{names}",
            reply_markup=join_prompt_keyboard(missing),
        )
    return False

async def handle_chat_member_update(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_member_update = update.chat_member
    if not chat_member_update:
        return
    chat = chat_member_update.chat
    if not chat.username:
        return
    required = [c.lstrip("@").lower() for c in get_required_channels()]
    if chat.username.lower() not in required:
        return

    new_member = chat_member_update.new_chat_member
    record_member_update(new_member.user, new_member.status)

async def handle_check_membership(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    if not query or not user:
        return

    missing = await get_missing_channels(context.bot, user.id)
    if not missing:
        await query.answer("عضویت شما تایید شد ✅")
        await query.edit_message_text("عضویت شما تایید شد 🎉")
        await query.message.reply_text(
            "از منوی زیر می‌تونید استفاده کنید:", reply_markup=main_menu_keyboard()
        )
    else:
        names = "، ".join(missing)
        await query.answer(f"هنوز عضو {names} نشدید ❌", show_alert=True)

async def handle_members_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await pass_membership_gate(update):
        return

    user = update.effective_user
    message = update.effective_message
    if not user or not message:
        return

    if not await is_channel_admin(context.bot, user.id):
        await message.reply_text("این دستور فقط برای ادمین‌های کانال قابل استفاده است.")
        return

    members = get_recent_members(limit=50)
    if not members:
        await message.reply_text(
            "هنوز هیچ عضوی ثبت نشده. توجه: تلگرام به ربات‌ها اجازه نمی‌ده لیست کامل اعضای کانال رو "
            "یکجا بگیرن؛ این لیست فقط شامل کسانی میشه که از وقتی ربات ادمین کانال شده، عضو شدن یا کانال رو ترک کردن."
        )
        return

    lines = []
    for m in members:
        name = " ".join(filter(None, [m["first_name"], m["last_name"]]))
        uname = f"@{m['username']}" if m["username"] else "بدون یوزرنیم"
        lines.append(f"• {name or 'بی‌نام'} — {uname} — وضعیت: {m['status']}")

    await message.reply_text(
        f"آخرین {len(members)} تغییر عضویت ثبت‌شده:\n\n"
        + "\n".join(lines)
        + "\n\nتوجه: به‌دلیل محدودیت API تلگرام، فقط تغییرات عضویت از زمانی که ربات ادمین کانال شده "
        "قابل ردیابیه، نه کل اعضای قبلی کانال."
    )

async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await pass_membership_gate(update):
        return

    user = update.effective_user
    message = update.effective_message
    if not user or not message:
        return

    if is_owner(user.id):
        await message.reply_text(
            "پنل مدیریت ربات\n\nاز دکمه زیر می‌تونید تنظیمات پرداخت رو مدیریت کنید.",
            reply_markup=owner_menu_keyboard(),
        )
        return

    await message.reply_text(
        "خوش اومدید! عضویت شما در کانال تایید شد و می‌تونید از ربات استفاده کنید.",
        reply_markup=main_menu_keyboard(),
    )

async def handle_change_card(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await pass_membership_gate(update):
        return
    user = update.effective_user
    message = update.effective_message
    if not user or not message or not is_owner(user.id):
        return

    owner_pending[user.id] = {"status": "awaiting_new_card_number"}
    await message.reply_text("شماره کارت جدید رو وارد کنید:")

def plan_selection_keyboard() -> InlineKeyboardMarkup:
    plans = get_vpn_plans()
    rows = [
        [
            InlineKeyboardButton(
                plan["name"], callback_data=f"{SELECT_PLAN_ACTION_PREFIX}{plan['id']}"
            )
        ]
        for plan in plans
    ]
    rows.append([InlineKeyboardButton("➕ افزودن پلن جدید", callback_data=ADD_NEW_PLAN_ACTION)])
    return InlineKeyboardMarkup(rows)

async def handle_add_config(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await pass_membership_gate(update):
        return
    user = update.effective_user
    message = update.effective_message
    if not user or not message or not is_owner(user.id):
        return

    plans = get_vpn_plans()
    if plans:
        await message.reply_text(
            "کانفیگ مربوط به کدوم پلن هست؟ یکی رو انتخاب کنید یا پلن جدید بسازید:",
            reply_markup=plan_selection_keyboard(),
        )
    else:
        await message.reply_text(
            "هنوز هیچ پلنی تعریف نشده. اول یک پلن بسازید:",
            reply_markup=plan_selection_keyboard(),
        )

async def handle_add_new_plan_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    if not query or not user:
        return
    await query.answer()
    if not is_owner(user.id):
        return

    owner_pending[user.id] = {"status": "awaiting_new_plan_name"}
    await query.message.reply_text(
        "نام پلن جدید رو وارد کنید (مثلاً: یک ماهه، سه ماهه، نامحدود):"
    )

async def handle_select_plan_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    if not query or not user:
        return
    await query.answer()
    if not is_owner(user.id):
        return

    data = query.data or ""
    plan_id_str = data[len(SELECT_PLAN_ACTION_PREFIX):]
    try:
        plan_id = int(plan_id_str)
    except ValueError:
        return

    plan = get_vpn_plan(plan_id)
    if not plan:
        await query.message.reply_text("این پلن دیگه وجود نداره.")
        return

    owner_pending[user.id] = {
        "status": "awaiting_config_text",
        "plan_id": plan["id"],
        "plan_name": plan["name"],
        "plan_description": plan["description"],
    }
    await query.message.reply_text(
        f"پلن: «{plan['name']}»\nتوضیحات: {plan['description']}\n\nحالا کانفیگ این پلن رو وارد کنید:"
    )

async def handle_add_apple_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await pass_membership_gate(update):
        return
    user = update.effective_user
    message = update.effective_message
    if not user or not message or not is_owner(user.id):
        return

    owner_pending[user.id] = {"status": "awaiting_apple_id_email"}
    await message.reply_text("ایمیل اپل آیدی را وارد کنید:")

async def handle_change_apple_id_price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await pass_membership_gate(update):
        return
    user = update.effective_user
    message = update.effective_message
    if not user or not message or not is_owner(user.id):
        return

    owner_pending[user.id] = {"status": "awaiting_apple_id_price"}
    await message.reply_text("قیمت جدید اپل آیدی رو به تومان وارد کنید:")

def change_plan_price_keyboard() -> InlineKeyboardMarkup:
    plans = get_vpn_plans()
    rows = [
        [
            InlineKeyboardButton(
                plan["name"],
                callback_data=f"{CHANGE_PLAN_PRICE_ACTION_PREFIX}{plan['id']}",
            )
        ]
        for plan in plans
    ]
    return InlineKeyboardMarkup(rows)

async def handle_change_vpn_price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await pass_membership_gate(update):
        return
    user = update.effective_user
    message = update.effective_message
    if not user or not message or not is_owner(user.id):
        return

    plans = get_vpn_plans()
    if not plans:
        await message.reply_text("هنوز هیچ پلنی تعریف نشده. ابتدا از «افزودن کانفیگ» یک پلن بسازید.")
        return

    await message.reply_text(
        "قیمت کدوم پلن رو می‌خوای تغییر بدی؟",
        reply_markup=change_plan_price_keyboard(),
    )

async def handle_change_plan_price_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    if not query or not user:
        return
    await query.answer()
    if not is_owner(user.id):
        return

    data = query.data or ""
    plan_id_str = data[len(CHANGE_PLAN_PRICE_ACTION_PREFIX):]
    try:
        plan_id = int(plan_id_str)
    except ValueError:
        return

    plan = get_vpn_plan(plan_id)
    if not plan:
        await query.message.reply_text("این پلن دیگه وجود نداره.")
        return

    current = get_vpn_plan_price(plan_id)
    current_info = f" (قیمت فعلی: {fa_number(current)} تومان)" if current else ""
    owner_pending[user.id] = {"status": "awaiting_config_price", "plan_id": plan_id, "plan_name": plan["name"]}
    await query.message.reply_text(
        f"پلن: «{plan['name']}»{current_info}\n\nقیمت جدید رو به تومان وارد کنید:"
    )

async def handle_buy_vpn(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await pass_membership_gate(update):
        return
    message = update.effective_message
    if not message:
        return

    plans = get_vpn_plans()
    if not plans:
        await message.reply_text("در حال حاضر هیچ پلن وی‌پی‌انی برای خرید موجود نیست.")
        return

    lines = ["پلن‌های موجود:"]
    rows = []
    for plan in plans:
        stock = count_available_inventory_by_plan("vpn_config", plan["id"])
        price = get_vpn_plan_price(plan["id"])
        price_label = f"{fa_number(price)} تومان" if price else "قیمت تعیین نشده"
        lines.append(f"\n• {plan['name']} — {price_label}\n{plan['description']}")
        if stock > 0 and price:
            rows.append(
                [
                    InlineKeyboardButton(
                        f"خرید {plan['name']} — {fa_number(price)} تومان",
                        callback_data=f"{BUY_VPN_PLAN_ACTION_PREFIX}{plan['id']}",
                    )
                ]
            )
        elif stock == 0:
            lines.append("(موجود نیست)")
        else:
            lines.append("(قیمت‌گذاری نشده)")

    if not rows:
        lines.append("\nدر حال حاضر هیچ کانفیگی موجود نیست.")

    await message.reply_text(
        "\n".join(lines),
        reply_markup=InlineKeyboardMarkup(rows) if rows else None,
    )

async def handle_buy_vpn_plan_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    if not query or not user:
        return
    await query.answer()

    data = query.data or ""
    plan_id_str = data[len(BUY_VPN_PLAN_ACTION_PREFIX):]
    try:
        plan_id = int(plan_id_str)
    except ValueError:
        return

    plan = get_vpn_plan(plan_id)
    if not plan:
        await query.message.reply_text("این پلن دیگه وجود نداره.")
        return

    ensure_bot_user(user)
    price = get_vpn_plan_price(plan["id"]) or get_vpn_config_price()
    new_balance = try_deduct_balance(user.id, price)

    if new_balance is None:
        await query.message.reply_text(
            "موجودی شما کافی نیست. لطفا از دکمه افزایش موجودی، موجودی خود را افزایش دهید."
        )
        return

    item = claim_inventory_item_by_plan("vpn_config", plan_id, user.id)
    if not item:
        increment_balance(user.id, price)
        await query.message.reply_text(
            "در حال حاضر کانفیگ این پلن موجود نیست. مبلغ کسر شده به موجودی شما برگردانده شد."
        )
        return

    config_text = item["data"].get("config", "")
    await query.message.reply_text(
        f"کانفیگ وی‌پی‌ان پلن «{plan['name']}» با موفقیت خریداری شد ✅\n\n{config_text}\n\n"
        f"موجودی جدید شما: {fa_number(new_balance)} تومان"
    )

    name = " ".join(filter(None, [user.first_name, user.last_name]))
    uname = f"@{user.username}" if user.username else "ثبت‌نشده"
    for _oid in OWNER_TELEGRAM_IDS:
        await context.bot.send_message(
            _oid,
            f"کانفیگ پلن «{plan['name']}» فروخته شد.\n\n"
            f"خریدار: {name or '-'} ({uname})\nشناسه کاربری: {user.id}",
        )

async def handle_buy_apple_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await pass_membership_gate(update):
        return
    message = update.effective_message
    if not message:
        return

    price = get_apple_id_price()
    await message.reply_text(
        f"قیمت اپل آیدی: {fa_number(price)} تومان\n\nبرای خرید، روی دکمه زیر بزنید:",
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton("خرید", callback_data=BUY_APPLE_ID_ACTION)]]
        ),
    )

async def handle_buy_apple_id_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    if not query or not user:
        return
    await query.answer()

    ensure_bot_user(user)
    price = get_apple_id_price()
    new_balance = try_deduct_balance(user.id, price)

    if new_balance is None:
        await query.message.reply_text(
            "موجودی شما کافی نیست. لطفا از دکمه افزایش موجودی، موجودی خود را افزایش دهید."
        )
        return

    item = claim_inventory_item("apple_id", user.id)
    if not item:
        increment_balance(user.id, price)
        await query.message.reply_text(
            "در حال حاضر اپل آیدی موجود نیست. مبلغ کسر شده به موجودی شما برگردانده شد."
        )
        return

    email = item["data"].get("email", "")
    password = item["data"].get("password", "")
    await query.message.reply_text(
        f"اپل آیدی شما با موفقیت خریداری شد ✅\n\nایمیل: {email}\nرمز عبور: {password}\n\n"
        f"موجودی جدید شما: {fa_number(new_balance)} تومان"
    )

    name = " ".join(filter(None, [user.first_name, user.last_name]))
    uname = f"@{user.username}" if user.username else "ثبت‌نشده"
    for _oid in OWNER_TELEGRAM_IDS:
        await context.bot.send_message(
            _oid,
            f"اپل آیدی با ایمیل زیر فروخته شد:\n{email}\n\n"
            f"خریدار: {name or '-'} ({uname})\nشناسه کاربری: {user.id}",
        )

async def handle_top_up(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await pass_membership_gate(update):
        return
    message = update.effective_message
    if not message:
        return

    await message.reply_text(
        "برای افزایش موجودی از گزینه زیر استفاده کنید:",
        reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        "افزایش موجودی با کارت به کارت", callback_data=TOPUP_CARD_ACTION
                    )
                ]
            ]
        ),
    )

async def handle_topup_card_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    if not query or not user:
        return
    await query.answer()

    pending_topup[user.id] = {"status": "awaiting_amount"}
    await query.message.reply_text(
        "مبلغ شارژ خود را به هزار تومان وارد کنید (مثلاً برای ۵۰,۰۰۰ تومان عدد 50 را وارد کنید):"
    )

async def handle_topup_decision_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    owner = update.effective_user
    if not query or not owner:
        return
    await query.answer()
    if not is_owner(owner.id):
        return

    data = query.data or ""
    parts = data.split(":")
    if len(parts) != 3:
        return
    _, action, request_id = parts

    request = pop_topup_request(request_id)
    if not request:
        await query.message.reply_text("این درخواست قبلاً پردازش شده یا منقضی شده است.")
        return

    caption = query.message.caption or ""

    if action == "approve":
        new_balance = increment_balance(request["telegram_user_id"], request["amount"])
        await context.bot.send_message(
            request["telegram_user_id"],
            f"موجودی شما به میزان {fa_number(request['amount'])} تومان افزایش یافت.\n"
            f"موجودی جدید: {fa_number(new_balance)} تومان",
        )
        await query.edit_message_caption(caption + "\n\n✅ تایید شد و به موجودی کاربر اضافه شد.")
        return

    await context.bot.send_message(
        request["telegram_user_id"],
        "درخواست افزایش موجودی شما رد شد. در صورت اشتباه با پشتیبانی تماس بگیرید.",
    )
    await query.edit_message_caption(caption + "\n\n❌ رد شد.")

async def handle_my_account(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await pass_membership_gate(update):
        return
    user = update.effective_user
    message = update.effective_message
    if not user or not message:
        return

    name = " ".join(filter(None, [user.first_name, user.last_name]))
    uname = f"@{user.username}" if user.username else "ثبت‌نشده"
    ensure_bot_user(user)
    balance = get_balance(user.id)

    await message.reply_text(
        f"حساب من\n\nنام: {name or '-'}\nیوزرنیم: {uname}\nشناسه کاربری: {user.id}\n"
        f"موجودی: {fa_number(balance)} تومان"
    )

async def handle_support(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await pass_membership_gate(update):
        return
    message = update.effective_message
    if message:
        await message.reply_text(f"جهت هرگونه مشکل با پشتیبانی تماس بگیرید:\n{SUPPORT_USERNAME}")

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await pass_membership_gate(update):
        return

    user = update.effective_user
    message = update.effective_message
    if not user or not message or not message.text:
        return

    text = message.text.strip()

    if is_owner(user.id) and user.id in owner_pending:
        pending = owner_pending[user.id]
        status = pending["status"]

        if status == "awaiting_new_card_number":
            owner_pending[user.id] = {
                "status": "awaiting_new_card_holder",
                "card_number": text,
            }
            await message.reply_text("این کارت به نام کیست؟")
            return

        if status == "awaiting_new_card_holder":
            card_number = pending["card_number"]
            set_card_transfer_info(card_number, text)
            owner_pending.pop(user.id, None)
            await message.reply_text(
                f"شماره کارت با موفقیت به‌روزرسانی شد.\n\nشماره کارت: {card_number}\nبه نام: {text}",
                reply_markup=owner_menu_keyboard(),
            )
            return

        if status == "awaiting_new_plan_name":
            owner_pending[user.id] = {
                "status": "awaiting_new_plan_description",
                "plan_name": text,
            }
            await message.reply_text(
                "توضیحات این پلن رو وارد کنید (مثلاً: کانفیگ یک ماهه با حجم نامحدود):"
            )
            return

        if status == "awaiting_new_plan_description":
            plan_name = pending["plan_name"]
            plan_id = create_vpn_plan(plan_name, text)
            owner_pending[user.id] = {
                "status": "awaiting_new_plan_price",
                "plan_id": plan_id,
                "plan_name": plan_name,
                "plan_description": text,
            }
            await message.reply_text(
                f"پلن «{plan_name}» ساخته شد.\n\nقیمت این پلن رو به تومان وارد کنید:"
            )
            return

        if status == "awaiting_new_plan_price":
            digits = "".join(ch for ch in text if ch.isdigit())
            price = int(digits) if digits else 0
            if price <= 0:
                await message.reply_text("قیمت نامعتبره. لطفاً فقط عدد وارد کنید (به تومان).")
                return
            plan_id = pending["plan_id"]
            plan_name = pending["plan_name"]
            plan_description = pending["plan_description"]
            set_vpn_plan_price(plan_id, price)
            owner_pending[user.id] = {
                "status": "awaiting_config_text",
                "plan_id": plan_id,
                "plan_name": plan_name,
                "plan_description": plan_description,
            }
            await message.reply_text(
                f"قیمت پلن «{plan_name}» روی {fa_number(price)} تومان ثبت شد.\n\nحالا کانفیگ این پلن رو وارد کنید:"
            )
            return

        if status == "awaiting_config_text":
            plan_id = pending.get("plan_id")
            plan_name = pending.get("plan_name")
            plan_description = pending.get("plan_description")
            add_inventory_item(
                "vpn_config",
                {
                    "config": text,
                    "plan_id": plan_id,
                    "plan_name": plan_name,
                    "plan_description": plan_description,
                },
            )
            owner_pending.pop(user.id, None)
            plan_label = f" (پلن: {plan_name})" if plan_name else ""
            await message.reply_text(
                f"کانفیگ با موفقیت به موجودی اضافه شد{plan_label}.",
                reply_markup=owner_menu_keyboard(),
            )
            return

        if status == "awaiting_apple_id_email":
            owner_pending[user.id] = {"status": "awaiting_apple_id_password", "email": text}
            await message.reply_text("رمز اپل آیدی را وارد کنید:")
            return

        if status == "awaiting_apple_id_password":
            email = pending["email"]
            add_inventory_item("apple_id", {"email": email, "password": text})
            owner_pending.pop(user.id, None)
            await message.reply_text(
                f"اپل آیدی با موفقیت به موجودی اضافه شد.\n\nایمیل: {email}",
                reply_markup=owner_menu_keyboard(),
            )
            return

        if status == "awaiting_config_price":
            digits = "".join(ch for ch in text if ch.isdigit())
            price = int(digits) if digits else 0
            if price <= 0:
                await message.reply_text("قیمت نامعتبره. لطفاً فقط عدد وارد کنید (به تومان).")
                return
            plan_id = pending.get("plan_id")
            plan_name = pending.get("plan_name", "")
            if plan_id:
                set_vpn_plan_price(plan_id, price)
                label = f"پلن «{plan_name}»" if plan_name else f"پلن #{plan_id}"
            else:
                set_vpn_config_price(price)
                label = "کانفیگ وی‌پی‌ان"
            owner_pending.pop(user.id, None)
            await message.reply_text(
                f"قیمت {label} با موفقیت به {fa_number(price)} تومان تغییر کرد.",
                reply_markup=owner_menu_keyboard(),
            )
            return

        if status == "awaiting_apple_id_price":
            digits = "".join(ch for ch in text if ch.isdigit())
            price = int(digits) if digits else 0
            if price <= 0:
                await message.reply_text("قیمت نامعتبره. لطفاً فقط عدد وارد کنید (به تومان).")
                return
            set_apple_id_price(price)
            owner_pending.pop(user.id, None)
            await message.reply_text(
                f"قیمت اپل آیدی با موفقیت به {fa_number(price)} تومان تغییر کرد.",
                reply_markup=owner_menu_keyboard(),
            )
            return

        if status == "awaiting_required_channel":
            username = text.strip()
            if not username.startswith("@"):
                username = "@" + username
            added = add_required_channel(username)
            owner_pending.pop(user.id, None)
            if added:
                await message.reply_text(
                    f"{username} به لیست عضویت اجباری اضافه شد ✅",
                    reply_markup=owner_menu_keyboard(),
                )
            else:
                await message.reply_text(
                    f"{username} قبلاً در لیست بود.",
                    reply_markup=owner_menu_keyboard(),
                )
            return

    pending = pending_topup.get(user.id)
    if pending and pending.get("status") == "awaiting_amount":
        digits = "".join(ch for ch in text if ch.isdigit())
        entered_amount = int(digits) if digits else 0
        if entered_amount <= 0:
            await message.reply_text(
                "مبلغ نامعتبره. لطفاً فقط عدد وارد کنید (به هزار تومان)، "
                "مثلاً برای ۵۰,۰۰۰ تومان عدد 50 را وارد کنید."
            )
            return

        amount = entered_amount * 1000
        pending_topup[user.id] = {"status": "awaiting_receipt", "amount": amount}
        card_number, holder_name = get_card_transfer_info()
        await message.reply_text(
            f"مبلغ {fa_number(amount)} تومان رو به شماره کارت زیر واریز کنید:\n\n"
            f"شماره کارت: {card_number}\nبه نام: {holder_name}\n\n"
            "بعد از کارت به کارت، رسید پرداخت رو همینجا (به‌صورت عکس) ارسال کنید."
        )
        return

    await message.reply_text("پیام شما دریافت شد.", reply_markup=main_menu_keyboard())

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await pass_membership_gate(update):
        return

    user = update.effective_user
    message = update.effective_message
    if not user or not message or not message.photo:
        return

    pending = pending_topup.get(user.id)
    if not pending or pending.get("status") != "awaiting_receipt":
        return

    file_id = message.photo[-1].file_id
    amount = pending["amount"]
    request_id = create_topup_request(user.id, amount)
    pending_topup.pop(user.id, None)

    name = " ".join(filter(None, [user.first_name, user.last_name]))
    uname = f"@{user.username}" if user.username else "ثبت‌نشده"

    for _oid in OWNER_TELEGRAM_IDS:
        await context.bot.send_photo(
            _oid,
            photo=file_id,
            caption=(
                f"درخواست افزایش موجودی\n\nکاربر: {name or '-'} ({uname})\n"
                f"شناسه کاربری: {user.id}\nمبلغ: {fa_number(amount)} تومان"
            ),
            reply_markup=InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton("✅ تایید", callback_data=f"topup:approve:{request_id}"),
                        InlineKeyboardButton("❌ رد", callback_data=f"topup:reject:{request_id}"),
                    ]
                ]
            ),
        )

    await message.reply_text("رسید شما برای بررسی ارسال شد. پس از تایید، موجودیتون به‌روز میشه.")

async def handle_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error("Telegram bot error", exc_info=context.error)

async def send_backup(context: ContextTypes.DEFAULT_TYPE) -> None:
    for owner_id in OWNER_TELEGRAM_IDS:
        prev = get_setting(f"backup_msg_{owner_id}")
        if prev:
            try:
                await context.bot.delete_message(chat_id=owner_id, message_id=int(prev))
            except Exception:
                pass
        set_setting(f"backup_msg_{owner_id}", "")

    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".db")
    os.close(tmp_fd)
    try:
        shutil.copy2(DB_PATH, tmp_path)
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        fname = "backup_" + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M") + ".db"
        for owner_id in OWNER_TELEGRAM_IDS:
            with open(tmp_path, "rb") as f:
                msg = await context.bot.send_document(
                    chat_id=owner_id,
                    document=f,
                    filename=fname,
                    caption=f"بک‌آپ دیتابیس\n{now_str}",
                )
            set_setting(f"backup_msg_{owner_id}", str(msg.message_id))
    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass


def required_channels_manage_keyboard() -> InlineKeyboardMarkup:
    channels = get_required_channels()
    rows = []
    for uname in channels:
        rows.append([
            InlineKeyboardButton(uname, callback_data="noop"),
            InlineKeyboardButton("🗑 حذف", callback_data=f"{REMOVE_REQUIRED_CHANNEL_PREFIX}{uname}"),
        ])
    rows.append([InlineKeyboardButton("➕ افزودن کانال/گروه جدید", callback_data=ADD_REQUIRED_CHANNEL_ACTION)])
    return InlineKeyboardMarkup(rows)


async def handle_manage_required_channels(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await pass_membership_gate(update):
        return
    user = update.effective_user
    message = update.effective_message
    if not user or not message or not is_owner(user.id):
        return

    channels = get_required_channels()
    header = "کانال‌/گروه‌های عضویت اجباری فعلی:\n" + "\n".join(channels) if channels else "هیچ عضویت اجباری تنظیم نشده."
    await message.reply_text(header, reply_markup=required_channels_manage_keyboard())


async def handle_add_required_channel_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    if not query or not user:
        return
    await query.answer()
    if not is_owner(user.id):
        return

    owner_pending[user.id] = {"status": "awaiting_required_channel"}
    await query.message.reply_text("یوزرنیم کانال یا گروه رو وارد کنید (مثلاً @mychannel):")


async def handle_remove_required_channel_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    if not query or not user:
        return
    await query.answer()
    if not is_owner(user.id):
        return

    data = query.data or ""
    username = data[len(REMOVE_REQUIRED_CHANNEL_PREFIX):]
    remove_required_channel(username)

    channels = get_required_channels()
    header = "کانال‌/گروه‌های عضویت اجباری:\n" + "\n".join(channels) if channels else "هیچ عضویت اجباری تنظیم نشده."
    await query.edit_message_text(header, reply_markup=required_channels_manage_keyboard())


def build_application() -> Application:
    application = Application.builder().token(BOT_TOKEN).build()

    application.add_handler(ChatMemberHandler(handle_chat_member_update, ChatMemberHandler.CHAT_MEMBER))
    application.add_handler(CallbackQueryHandler(handle_check_membership, pattern=f"^{CHECK_MEMBERSHIP_ACTION}$"))
    application.add_handler(CommandHandler("members", handle_members_command))
    application.add_handler(CommandHandler("start", handle_start))

    application.add_handler(MessageHandler(filters.Text([MENU_CHANGE_CARD]), handle_change_card))
    application.add_handler(MessageHandler(filters.Text([MENU_ADD_CONFIG]), handle_add_config))
    application.add_handler(MessageHandler(filters.Text([MENU_ADD_APPLE_ID]), handle_add_apple_id))
    application.add_handler(MessageHandler(filters.Text([MENU_CHANGE_APPLE_ID_PRICE]), handle_change_apple_id_price))
    application.add_handler(MessageHandler(filters.Text([MENU_CHANGE_VPN_PRICE]), handle_change_vpn_price))
    application.add_handler(MessageHandler(filters.Text([MENU_MANAGE_REQUIRED_CHANNELS]), handle_manage_required_channels))
    application.add_handler(MessageHandler(filters.Text([MENU_BUY_VPN]), handle_buy_vpn))
    application.add_handler(MessageHandler(filters.Text([MENU_BUY_APPLE_ID]), handle_buy_apple_id))
    application.add_handler(MessageHandler(filters.Text([MENU_TOP_UP]), handle_top_up))
    application.add_handler(MessageHandler(filters.Text([MENU_MY_ACCOUNT]), handle_my_account))
    application.add_handler(MessageHandler(filters.Text([MENU_SUPPORT]), handle_support))

    application.add_handler(CallbackQueryHandler(handle_buy_apple_id_action, pattern=f"^{BUY_APPLE_ID_ACTION}$"))
    application.add_handler(CallbackQueryHandler(handle_topup_card_action, pattern=f"^{TOPUP_CARD_ACTION}$"))
    application.add_handler(CallbackQueryHandler(handle_topup_decision_action, pattern=r"^topup:(approve|reject):.+$"))
    application.add_handler(CallbackQueryHandler(handle_add_new_plan_action, pattern=f"^{ADD_NEW_PLAN_ACTION}$"))
    application.add_handler(CallbackQueryHandler(handle_select_plan_action, pattern=f"^{SELECT_PLAN_ACTION_PREFIX}\\d+$"))
    application.add_handler(CallbackQueryHandler(handle_buy_vpn_plan_action, pattern=f"^{BUY_VPN_PLAN_ACTION_PREFIX}\\d+$"))
    application.add_handler(CallbackQueryHandler(handle_change_plan_price_action, pattern=f"^{CHANGE_PLAN_PRICE_ACTION_PREFIX}\\d+$"))
    application.add_handler(CallbackQueryHandler(handle_add_required_channel_action, pattern=f"^{ADD_REQUIRED_CHANNEL_ACTION}$"))
    application.add_handler(CallbackQueryHandler(handle_remove_required_channel_action, pattern=f"^{REMOVE_REQUIRED_CHANNEL_PREFIX}.+$"))

    application.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    application.add_error_handler(handle_error)

    application.job_queue.run_repeating(send_backup, interval=3600, first=10)

    return application

def main() -> None:
    init_db()
    if not env_existed and not os.environ.get("BOT_TOKEN", "").strip():
        print(
            "[setup] فایل .env تازه ساخته شده. لطفاً توکن ربات را در آن وارد کنید و دوباره اجرا کنید."
        )
        return

    application = build_application()
    logger.info("Telegram bot started (long polling)")
    application.run_polling(allowed_updates=["message", "callback_query", "chat_member"])

if __name__ == "__main__":
    main()
