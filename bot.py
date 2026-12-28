import json, os, urllib.parse, urllib.request

URL = "https://app.yasno.ua/api/blackout-service/public/shutdowns/regions/25/dsos/902/planned-outages"
TOKEN = os.environ["BOT_TOKEN"]
CHAT = os.environ["CHAT_ID"]
GROUP = os.environ["GROUP"]
STATE = "state.json"


def hhmm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def describe(title, day):
    date = day.get("date", "")[:10]
    status = day.get("status")
    head = f"{title} ({date}): "
    if status == "EmergencyShutdowns":
        return head + "⚠️ аварійні відключення, графік не діє"
    if status == "WaitingForSchedule":
        return head + "графік ще не опублікований"
    if status != "ScheduleApplies":
        return head + f"статус {status}"
    off = [f"{hhmm(s['start'])}–{hhmm(s['end'])}"
           for s in day.get("slots", []) if s.get("type") == "Definite"]
    return head + ("світла не буде " + ", ".join(off) if off else "відключень не заплановано")


def main():
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if GROUP not in data:
        raise SystemExit(f"Черги {GROUP} немає. Доступні: {', '.join(data)}")

    group = data[GROUP]
    text = "\n".join([f"💡 Черга {GROUP}",
                      describe("Сьогодні", group["today"]),
                      describe("Завтра", group["tomorrow"])])

    old = None
    if os.path.exists(STATE):
        with open(STATE, encoding="utf-8") as f:
            old = json.load(f).get("text")
    if text == old:
        print("Без змін")
        return

    body = urllib.parse.urlencode({"chat_id": CHAT, "text": text}).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{TOKEN}/sendMessage", body, timeout=30)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump({"text": text}, f, ensure_ascii=False)
    print("Надіслано")


if __name__ == "__main__":
    main()
