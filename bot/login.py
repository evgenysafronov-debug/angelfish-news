"""Одноразовый вход в Telegram-аккаунт: python -m bot.login"""
import os
from telethon.sync import TelegramClient
from . import config

os.makedirs(config.DATA, exist_ok=True)
with TelegramClient(config.SESSION, config.API_ID, config.API_HASH) as client:
    me = client.get_me()
    print(f"Вход выполнен: {me.first_name} (@{me.username}). Premium: {'да' if me.premium else 'НЕТ — премиум-эмодзи не будут работать'}")
