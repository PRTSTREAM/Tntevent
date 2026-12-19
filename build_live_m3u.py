import json
import re
import urllib.request
from pathlib import Path

JSON_URL = "https://tnt-json-234e.poonamchouhan076.workers.dev/"
INPUT_M3U = Path("tnt.m3u")
OUTPUT_M3U = Path("live_events.m3u")
LIVE_GROUP = "✨✦ʟɪᴠᴇ ᴇᴠᴇɴᴛꜱ✦✨"


def normalize_channel_name(name: str) -> str:
    # "TNT Sports 1 HD" -> "tnt sports 1"
    s = name.lower().strip()
    s = re.sub(r"\bhd\b", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def parse_m3u(text: str) -> dict[str, dict]:
    channels = {}
    lines = [line.rstrip("\r") for line in text.splitlines()]
    i = 0

    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("#EXTINF:"):
            extinf = lines[i]
            match = re.search(r",(.+)$", extinf)
            raw_name = match.group(1).strip() if match else ""
            key = normalize_channel_name(raw_name)

            props = []
            stream_url = ""
            i += 1
            while i < len(lines):
                cur = lines[i].strip()
                if not cur:
                    i += 1
                    continue
                if cur.startswith("#EXTINF:"):
                    break
                if cur.startswith("#"):
                    props.append(lines[i])
                else:
                    stream_url = cur
                    i += 1
                    break
                i += 1

            if key and stream_url:
                channels[key] = {
                    "name": raw_name,
                    "extinf": extinf,
                    "props": props,
                    "url": stream_url,
                }
        else:
            i += 1

    return channels


def fetch_live_events(url: str) -> list[dict]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (GitHubActions; PRT-Stream)",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("events", [])


def update_extinf(extinf: str, new_title: str, new_logo: str | None, group: str) -> str:
    # Header part before comma
    header = extinf.split(",", 1)[0]

    # Update or insert group-title
    if re.search(r'group-title="[^"]*"', header):
        header = re.sub(r'group-title="[^"]*"', f'group-title="{group}"', header)
    else:
        header += f' group-title="{group}"'

    # Update or insert tvg-logo if JSON has img
    if new_logo:
        if re.search(r'tvg-logo="[^"]*"', header):
            header = re.sub(r'tvg-logo="[^"]*"', f'tvg-logo="{new_logo}"', header)
        else:
            header += f' tvg-logo="{new_logo}"'

    safe_title = new_title.replace(",", " -").strip()
    return f"{header},{safe_title}"


def main() -> None:
    if not INPUT_M3U.exists():
        raise FileNotFoundError(f"{INPUT_M3U} not found")

    m3u_channels = parse_m3u(INPUT_M3U.read_text(encoding="utf-8"))
    events = fetch_live_events(JSON_URL)

    out_lines = ["#EXTM3U"]
    added = 0

    for ev in events:
        if ev.get("status") != "live":
            continue

        ch_key = normalize_channel_name(ev.get("channel", ""))
        ch = m3u_channels.get(ch_key)
        if not ch:
            continue

        title = ev.get("title") or ch["name"]
        img = ev.get("img")

        extinf = update_extinf(ch["extinf"], title, img, LIVE_GROUP)
        out_lines.append(extinf)
        out_lines.extend(ch["props"])
        out_lines.append(ch["url"])
        out_lines.append("")
        added += 1

    OUTPUT_M3U.write_text("\n".join(out_lines).strip() + "\n", encoding="utf-8")
    print(f"Generated {OUTPUT_M3U} with {added} live events.")


if __name__ == "__main__":
    main()
