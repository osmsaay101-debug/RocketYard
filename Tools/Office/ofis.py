#!/usr/bin/env python3
"""
RocketYard Sanal Ofis — Discord CLI (sıfır bağımlılık, sadece Python 3 stdlib).

Kullanım:
  python Tools/Office/ofis.py kur
  python Tools/Office/ofis.py kanallar
  python Tools/Office/ofis.py oku <kanal_adi_veya_id> [limit=15]
  python Tools/Office/ofis.py yaz <kanal_adi_veya_id> <yazar_adi> <mesaj>
"""

import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.request

API_BASE = "https://discord.com/api/v10"
USER_AGENT = "DiscordBot (https://github.com/osmsaay101-debug/RocketYard, 1.0)"
WEBHOOK_NAME = "RocketYard Ofis"
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(SCRIPT_DIR, ".env")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def load_env(path: str = ENV_PATH) -> None:
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val


def save_env_updates(updates: dict, path: str = ENV_PATH) -> None:
    lines = []
    seen = set()
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            for raw in f:
                stripped = raw.strip()
                if stripped and not stripped.startswith("#") and "=" in stripped:
                    key = stripped.split("=", 1)[0].strip()
                    if key in updates:
                        lines.append(f"{key}={updates[key]}\n")
                        seen.add(key)
                        continue
                lines.append(raw if raw.endswith("\n") else raw + "\n")
    for key, val in updates.items():
        if key not in seen:
            lines.append(f"{key}={val}\n")
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(lines)


def normalize_alias(name: str) -> str:
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    cleaned = name.translate(tr_map).upper()
    cleaned = re.sub(r"[^A-Z0-9]+", "_", cleaned).strip("_")
    return cleaned or "KANAL"


def api_request(method: str, url: str, token: str = None, payload: dict = None):
    headers = {"User-Agent": USER_AGENT}
    if token:
        headers["Authorization"] = f"Bot {token}"
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} ({method} {url}): {body}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Bağlantı hatası ({url}): {e.reason}") from e


def require_token() -> str:
    token = os.environ.get("RY_DISCORD_TOKEN", "").strip()
    if not token or token == "BURAYA_BOT_TOKEN_YAPISTIR":
        print(
            "HATA: Tools/Office/.env içinde geçerli bir RY_DISCORD_TOKEN tanımlı değil.\n"
            "Bot token'ını yapıştırıp tekrar dene.",
            file=sys.stderr,
        )
        sys.exit(1)
    return token


def configured_channels() -> dict:
    channels = {}
    for key, val in os.environ.items():
        if key.startswith("RY_CH_") and val.strip():
            alias = key[len("RY_CH_") :].lower()
            channels[alias] = val.strip()
    return channels


def resolve_channel(target: str):
    target_clean = target.strip()
    if target_clean.isdigit():
        # Match alias if known
        for alias, cid in configured_channels().items():
            if cid == target_clean:
                return alias, cid
        return target_clean, target_clean

    norm = normalize_alias(target_clean).lower()
    channels = configured_channels()
    if norm in channels:
        return norm, channels[norm]

    # Partial match fallback (e.g. "genel" -> "ofis_genel")
    matches = [(a, cid) for a, cid in channels.items() if norm in a]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        names = ", ".join(a for a, _ in matches)
        raise RuntimeError(f"'{target}' birden fazla kanalla eşleşti: {names}")

    raise RuntimeError(
        f"Kanal bulunamadı: '{target}'. Mevcut kanallar için: python Tools/Office/ofis.py kanallar"
    )


def chunk_text(text: str, limit: int = 1900) -> list:
    if len(text) <= limit:
        return [text]
    chunks = []
    rest = text
    while rest:
        if len(rest) <= limit:
            chunks.append(rest)
            break
        split_at = rest.rfind("\n", 0, limit)
        if split_at <= 0:
            split_at = rest.rfind(" ", 0, limit)
        if split_at <= 0:
            split_at = limit
        chunks.append(rest[:split_at])
        rest = rest[split_at:].lstrip("\n ")
    return chunks


def cmd_kur() -> None:
    token = require_token()
    raw_ids = os.environ.get("RY_DISCORD_CHANNEL_IDS", "").strip()
    ids = [x.strip() for x in raw_ids.split(",") if x.strip().isdigit()]
    if not ids:
        print("HATA: RY_DISCORD_CHANNEL_IDS boş veya geçersiz.", file=sys.stderr)
        sys.exit(1)

    updates = {}
    print("Discord kanalları kontrol ediliyor...")
    for cid in ids:
        ch = api_request("GET", f"{API_BASE}/channels/{cid}", token=token)
        raw_name = ch.get("name", cid)
        alias = normalize_alias(raw_name)
        updates[f"RY_CH_{alias}"] = cid

        wh_status = "webhook yok (bot ile yazılacak)"
        try:
            hooks = api_request("GET", f"{API_BASE}/channels/{cid}/webhooks", token=token)
            existing = next(
                (h for h in hooks if h.get("name") == WEBHOOK_NAME and h.get("url")),
                None,
            )
            if not existing:
                existing = api_request(
                    "POST",
                    f"{API_BASE}/channels/{cid}/webhooks",
                    token=token,
                    payload={"name": WEBHOOK_NAME},
                )
            if existing and existing.get("url"):
                updates[f"RY_WH_{alias}"] = existing["url"]
                wh_status = "webhook hazır"
        except RuntimeError as err:
            if "HTTP 403" in str(err):
                wh_status = "Manage Webhooks izni yok (bot ile yazılacak)"
            else:
                wh_status = f"webhook atlandı ({err})"

        print(f"  #{raw_name} -> {alias.lower()} ({cid}) [{wh_status}]")

    save_env_updates(updates)
    print(f"\nTamamlandı! Ayarlar şuraya kaydedildi: {ENV_PATH}")


def cmd_kanallar() -> None:
    channels = configured_channels()
    if channels:
        print("Tanımlı ofis kanalları:")
        for alias, cid in sorted(channels.items()):
            has_wh = bool(os.environ.get(f"RY_WH_{alias.upper()}", "").strip())
            wh_tag = "webhook" if has_wh else "bot"
            print(f"  - {alias}: {cid} ({wh_tag})")
        return

    raw_ids = os.environ.get("RY_DISCORD_CHANNEL_IDS", "").strip()
    ids = [x.strip() for x in raw_ids.split(",") if x.strip()]
    if ids:
        print("Henüz 'kur' çalıştırılmadı. Kayıtlı ham kanal ID'leri:")
        for cid in ids:
            print(f"  - {cid}")
        print("Kurulum için: Tools/Office/.env içine bot token'ını yazıp 'python Tools/Office/ofis.py kur' çalıştır.")
    else:
        print("Hiç kanal tanımlı değil. Tools/Office/.env dosyasını kontrol et.")


def format_timestamp(iso_str: str) -> str:
    if not iso_str:
        return "????-??-?? ??:??"
    try:
        dt = datetime.datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        dt_local = dt.astimezone()
        return dt_local.strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return iso_str[:16].replace("T", " ")


def cmd_oku(target: str, limit: int = 15) -> None:
    token = require_token()
    limit = max(1, min(100, limit))
    alias, cid = resolve_channel(target)
    messages = api_request("GET", f"{API_BASE}/channels/{cid}/messages?limit={limit}", token=token)
    if not isinstance(messages, list):
        print("Beklenmeyen yanıt formatı.", file=sys.stderr)
        sys.exit(1)

    messages.reverse()
    print(f"=== #{alias} (son {len(messages)} mesaj) ===")
    if not messages:
        print("(Henüz mesaj yok)")
        return
    for msg in messages:
        ts = format_timestamp(msg.get("timestamp", ""))
        author = msg.get("author", {}).get("username", "Bilinmeyen")
        content = msg.get("content", "")
        attachments = msg.get("attachments") or []
        if attachments:
            att_urls = " ".join(a.get("url", "") for a in attachments if a.get("url"))
            content = f"{content} [Ek: {att_urls}]".strip()
        print(f"[{ts}] {author}: {content}")


def cmd_yaz(target: str, author_name: str, message: str) -> None:
    alias, cid = resolve_channel(target)
    webhook_url = os.environ.get(f"RY_WH_{alias.upper()}", "").strip()
    chunks = chunk_text(message)

    if webhook_url:
        for chunk in chunks:
            api_request(
                "POST",
                webhook_url,
                payload={"username": author_name[:80], "content": chunk},
            )
        print(f"Gönderildi (webhook) -> #{alias} [{author_name}] ({len(chunks)} parça)")
        return

    token = require_token()
    for chunk in chunks:
        formatted = f"**[{author_name}]** {chunk}"
        api_request(
            "POST",
            f"{API_BASE}/channels/{cid}/messages",
            token=token,
            payload={"content": formatted[:2000]},
        )
    print(f"Gönderildi (bot) -> #{alias} [{author_name}] ({len(chunks)} parça)")


def main() -> None:
    load_env()
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help", "yardim"):
        print(__doc__.strip())
        return

    cmd = args[0].lower()
    try:
        if cmd == "kur":
            cmd_kur()
        elif cmd == "kanallar":
            cmd_kanallar()
        elif cmd == "oku":
            if len(args) < 2:
                raise RuntimeError("Kullanım: ofis.py oku <kanal_adi_veya_id> [limit=15]")
            limit = int(args[2]) if len(args) >= 3 else 15
            cmd_oku(args[1], limit)
        elif cmd == "yaz":
            if len(args) < 4:
                raise RuntimeError("Kullanım: ofis.py yaz <kanal_adi_veya_id> <yazar_adi> <mesaj>")
            cmd_yaz(args[1], args[2], " ".join(args[3:]))
        else:
            raise RuntimeError(f"Bilinmeyen komut: {cmd}. Geçerli komutlar: kur, kanallar, oku, yaz")
    except RuntimeError as err:
        print(f"HATA: {err}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
