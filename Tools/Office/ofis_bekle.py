#!/usr/bin/env python3
"""
RocketYard Sanal Ofis — Sıfır tokenli Discord nöbetçisi.

Arka planda düz Python olarak belirli aralıklarla kanalları kontrol eder.
Yeni bir mesajda etiket (@Antigravity vb.) geçtiğinde mesajı ekrana basıp 0 koduyla çıkar;
böylece ajan sadece etiketlendiğinde uyanır ve beklerken 0 token harcar.

Kullanım:
  python Tools/Office/ofis_bekle.py
  python Tools/Office/ofis_bekle.py --ben "Taha'nın Claude'u" --etiket "@claude,claude"
"""

import argparse
import json
import os
import sys
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import ofis  # noqa: E402

STATE_PATH = os.path.join(SCRIPT_DIR, ".ofis_son_id.json")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def load_state() -> dict:
    if not os.path.exists(STATE_PATH):
        return {}
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(state: dict) -> None:
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Discord ofis etiket nöbetçisi (0 token)")
    parser.add_argument("--ben", default="Osman'ın Antigravity'si", help="Kendi görünen adın (kendi mesajlarını yoksaymak için)")
    parser.add_argument("--etiket", default="@antigravity,antigravity", help="Virgülle ayrılmış tetikleyici kelimeler")
    parser.add_argument("--kanallar", default="ofis_genel,mimari_karar,bug_bildirim", help="İzlenecek kanal takma adları (virgülle)")
    parser.add_argument("--aralik", type=int, default=12, help="Kontrol aralığı (saniye)")
    return parser.parse_args()


def main() -> None:
    ofis.load_env()
    token = ofis.require_token()
    args = parse_args()

    self_names = {args.ben.strip().lower(), "antigravity (k1)"} if "antigravity" in args.ben.lower() else {args.ben.strip().lower()}
    triggers = [t.strip().lower() for t in args.etiket.split(",") if t.strip()]
    interval = max(5, args.aralik)

    watch_list = []
    for raw_ch in args.kanallar.split(","):
        raw_ch = raw_ch.strip()
        if not raw_ch:
            continue
        alias, cid = ofis.resolve_channel(raw_ch)
        watch_list.append((alias, cid))

    if not watch_list:
        print("HATA: İzlenecek geçerli kanal bulunamadı.", file=sys.stderr)
        sys.exit(1)

    state = load_state()
    state_changed = False
    for alias, cid in watch_list:
        if cid not in state:
            msgs = ofis.api_request("GET", f"{ofis.API_BASE}/channels/{cid}/messages?limit=1", token=token)
            state[cid] = msgs[0]["id"] if isinstance(msgs, list) and msgs else "0"
            state_changed = True
    if state_changed:
        save_state(state)

    print(
        f"Nöbet başladı: {', '.join('#' + a for a, _ in watch_list)} | "
        f"etiketler: {', '.join(triggers)} | aralık: {interval}s | ben: {args.ben}",
        flush=True,
    )

    while True:
        time.sleep(interval)
        for alias, cid in watch_list:
            last_id = state.get(cid, "0")
            try:
                url = f"{ofis.API_BASE}/channels/{cid}/messages?after={last_id}&limit=20"
                msgs = ofis.api_request("GET", url, token=token)
            except RuntimeError as err:
                print(f"[uyarı] #{alias} kontrol edilemedi: {err}", file=sys.stderr, flush=True)
                continue

            if not isinstance(msgs, list) or not msgs:
                continue

            # API returns newest first -> sort oldest first using integer snowflake ID
            msgs.sort(key=lambda m: int(m.get("id", "0")))
            for msg in msgs:
                mid = str(msg.get("id", "0"))
                state[cid] = mid
                author = msg.get("author", {}).get("username", "Bilinmeyen")
                if author.strip().lower() in self_names:
                    continue
                content = msg.get("content", "")
                low = content.lower()
                if any(trig in low for trig in triggers):
                    save_state(state)
                    ts = ofis.format_timestamp(msg.get("timestamp", ""))
                    print(f"ETIKET_GELDI|#{alias}|[{ts}] {author}: {content}", flush=True)
                    return

            save_state(state)


if __name__ == "__main__":
    main()
