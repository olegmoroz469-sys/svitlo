import json
import os
import urllib.parse
import urllib.request

URL = "https://app.yasno.ua/api/blackout-service/public/shutdowns/regions/25/dsos/902/planned-outages"
TOKEN = os.environ["BOT_TOKEN"]
CHAT = os.environ["CHAT_ID"]
GROUP = os.environ["GROUP"]
STATE = "state.json"


def hhmm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def extract_day_info(day):
    """Повертає структуровані дані дня для порівняння та відображення."""
    date = day.get("date", "")[:10]
    status = day.get("status")
    slots = []
    if status == "ScheduleApplies":
        slots = sorted(
            f"{hhmm(s['start'])}–{hhmm(s['end'])}"
            for s in day.get("slots", [])
            if s.get("type") == "Definite"
        )
    return {"date": date, "status": status, "slots": slots}


def status_label(status):
    if status == "EmergencyShutdowns":
        return "⚠️ аварійні відключення, графік не діє"
    if status == "WaitingForSchedule":
        return "графік ще не опублікований"
    if status == "ScheduleApplies":
        return "плановий графік"
    return f"статус {status}"


def describe_day(title, info):
    head = f"<b>{title} ({info['date']}):</b> "
    if info["status"] != "ScheduleApplies":
        return head + status_label(info["status"])
    if info["slots"]:
        return head + "світла не буде " + ", ".join(info["slots"])
    return head + "відключень не заплановано"


def describe_diff(title, old_info, new_info):
    """Формує блок 'Було -> Стало' для одного дня."""
    if not old_info or old_info.get("date") != new_info["date"]:
        return []

    changes = []
    old_status = old_info.get("status")
    new_status = new_info["status"]

    if old_status != new_status:
        changes.append(
            f"  • Статус: <i>{status_label(old_status)}</i> → <b>{status_label(new_status)}</b>"
        )
        return [f"<b>{title} ({new_info['date']}):</b>"] + changes

    if new_status == "ScheduleApplies":
        old_set = set(old_info.get("slots", []))
        new_set = set(new_info["slots"])
        added = sorted(new_set - old_set)
        removed = sorted(old_set - new_set)

        if added or removed:
            changes.append(f"<b>{title} ({new_info['date']}):</b>")
            if removed:
                changes.append(f"  ➖ Скасували: {', '.join(removed)}")
            if added:
                changes.append(f"  ➕ Додали: {', '.join(added)}")

    return changes


def main():
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)

    if GROUP not in data:
        raise SystemExit(f"Черги {GROUP} немає. Доступні: {', '.join(data)}")

    group = data[GROUP]
    new_state = {
        "today": extract_day_info(group["today"]),
        "tomorrow": extract_day_info(group["tomorrow"]),
    }

    old_state = None
    if os.path.exists(STATE):
        with open(STATE, encoding="utf-8") as f:
            raw = json.load(f)
            if "today" in raw and "tomorrow" in raw:
                old_state = raw

    if old_state == new_state:
        print("Без змін")
        return

    lines = [
        f"💡 <b>Черга {GROUP}</b>",
        describe_day("Сьогодні", new_state["today"]),
        describe_day("Завтра", new_state["tomorrow"]),
    ]

    if old_state:
        diff_lines = []
        diff_lines.extend(describe_diff("Сьогодні", old_state.get("today"), new_state["today"]))
        diff_lines.extend(describe_diff("Завтра", old_state.get("tomorrow"), new_state["tomorrow"]))
        if diff_lines:
            lines.append("")
            lines.append("🔄 <b>Зміни (Було → Стало):</b>")
            lines.extend(diff_lines)

    text = "\n".join(lines)

    body = urllib.parse.urlencode(
        {"chat_id": CHAT, "text": text, "parse_mode": "HTML"}
    ).encode()
    urllib.request.urlopen(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage", body, timeout=30
    )

    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(new_state, f, ensure_ascii=False, indent=2)
    print("Надіслано")


if __name__ == "__main__":
    main()
