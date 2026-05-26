"""
Future: Telegram alerts. Register with AlertManager.

  from sentinel.alerts.telegram_stub import make_telegram_handler
  alerts.register(make_telegram_handler(token, chat_id))
"""

import os
from typing import Callable

import requests

from sentinel.alerts.threat_levels import ThreatAlert


def make_telegram_handler(bot_token: str, chat_id: str) -> Callable[[ThreatAlert], None]:
    def handler(alert: ThreatAlert):
        text = f"🚨 SENTINEL [{alert.level.name}]\n{alert.module}: {alert.label} ({alert.confidence:.0%})\n{alert.message}"
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        requests.post(url, json={"chat_id": chat_id, "text": text}, timeout=10)

    return handler


def from_env() -> Callable[[ThreatAlert], None]:
    return make_telegram_handler(
        os.environ["TELEGRAM_BOT_TOKEN"],
        os.environ["TELEGRAM_CHAT_ID"],
    )
