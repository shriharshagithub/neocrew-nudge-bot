import os
import re
import sys
import time
import requests
from datetime import datetime, timezone, timedelta

CLICKUP_API_TOKEN = os.environ["CLICKUP_API_TOKEN"]
SLACK_BOT_TOKEN = os.environ["SLACK_BOT_TOKEN"]

LIST_ID = "901614570811"
CLICKUP_LINK = "https://app.clickup.com/90161581200/v/b/f/90169350137"
BRAILLE_BLANK = "⠀"
CIRCLED = ["①", "②", "③", "④", "⑤", "⑥"]
IST = timezone(timedelta(hours=5, minutes=30))

PRIORITY_RANK = {"urgent": 0, "high": 1, "normal": 2, "low": 3}
PRIORITY_LABEL = {"urgent": "Urgent", "high": "High", "normal": "Normal", "low": "Low"}

TEAM = [
    {
        "name": "Shri",
        "clickup_id": "296455412",
        "slack_id": "U048J8186",
        "statuses": ["to do", "in progress"],
        "greetings": ["deal closer", "growth engine", "rainmaker", "closer", "GTM legend"],
        "headers": ["Your deal pipeline for today:", "Your GTM list for today:", "Your closer stack for today:"],
        "closing_patterns": [
            (["investor", "pitch", "proposal", "deck"], "The pipeline won't close itself. Go get those yeses."),
            (["client", "sutra", "gold", "chase"], "Those clients won't wait. Go close."),
        ],
        "closing_default": "Go close the biggest deal on your list today.",
    },
    {
        "name": "Amit",
        "clickup_id": "101041142",
        "slack_id": "U0470E86R",
        "statuses": ["to do"],
        "greetings": ["big shot", "don", "chief", "top gun", "the closer"],
        "headers": ["Your raise stack for today:", "Your investor list for today:", "Your pitch queue for today:"],
        "closing_patterns": [
            (["pitch", "deck", "investor", "email"], "That investor deck won't pitch itself. Go lock down those meetings."),
            (["term sheet", "fundrais"], "The term sheet won't sign itself. Go get those yeses."),
        ],
        "closing_default": "Go lock down those meetings.",
    },
    {
        "name": "Jhilik",
        "clickup_id": "101041143",
        "slack_id": "U02KTMHR9EV",
        "statuses": ["to do"],
        "greetings": ["brand builder", "lead machine", "creative force", "campaign queen"],
        "headers": ["Your campaign queue for today:", "Your lead stack for today:", "Your creative list for today:"],
        "closing_patterns": [
            (["lead", "outreach", "listing", "linkedin"], "Those leads won't find themselves. Get posting."),
            (["design", "figma", "video", "demo"], "Make it pixel-perfect and ship it."),
        ],
        "closing_default": "Those leads won't find themselves. Get the outreach engine running.",
    },
    {
        "name": "Roshit",
        "clickup_id": "296456086",
        "slack_id": "U0473T05A",
        "statuses": ["to do"],
        "greetings": ["code wizard", "ship it king", "build maestro", "the architect"],
        "headers": ["Your build queue for today:", "Your ship list for today:", "Your dev stack for today:"],
        "closing_patterns": [
            (["devbot", "dev bot", "dev agent", "e2b"], "That DevBot demo won't build itself. Make it legendary."),
            (["cardfinder", "card finder"], "CardFinder needs you. Get building."),
        ],
        "closing_default": "Ship it today. No excuses.",
    },
    {
        "name": "Ritesh",
        "clickup_id": "101041140",
        "slack_id": "U0489B2EM",
        "statuses": ["to do"],
        "greetings": ["product architect", "build master", "tech lead", "the engineer"],
        "headers": ["Your tech stack for today:", "Your fix list for today:", "Your build board for today:"],
        "closing_patterns": [
            (["refactor", "clean", "code review"], "Clean code ships fast. Get that refactor plan locked down today."),
            (["ux", "ui", "design", "canvas"], "Clean code and sharp UX. Ship it today."),
        ],
        "closing_default": "Clean code ships fast. Get building.",
    },
]


def fetch_tasks(clickup_id, statuses):
    url = f"https://api.clickup.com/api/v2/list/{LIST_ID}/task"
    headers = {"Authorization": CLICKUP_API_TOKEN}
    params = [("include_closed", "false"), ("subtasks", "true"), ("assignees[]", clickup_id)]
    for s in statuses:
        params.append(("statuses[]", s))

    for attempt in range(4):
        try:
            r = requests.get(url, headers=headers, params=params, timeout=30)
            if r.status_code == 200:
                return r.json().get("tasks", [])
            if r.status_code >= 500:
                time.sleep(2 ** (attempt + 1))
                continue
            print(f"ClickUp {r.status_code}: {r.text}")
            return None
        except requests.RequestException:
            time.sleep(2 ** (attempt + 1))
    return None


def parse_priority(task):
    p = task.get("priority")
    if p and isinstance(p, dict):
        return (p.get("priority") or "normal").lower()
    if isinstance(p, str):
        return p.lower()
    return "normal"


def filter_and_sort(tasks):
    result = []
    for t in tasks:
        name = t.get("name", "")
        lower = name.lower()
        if "polkadex" in lower:
            continue
        if re.search(r'\bspike\b', lower) or "go/no-go" in lower:
            continue
        name = re.sub(r'^\[\w+\]\s*', '', name)
        name = name.replace(' — ', ', ').replace('—', ', ')
        pri = parse_priority(t)
        result.append({"name": name, "priority": pri, "rank": PRIORITY_RANK.get(pri, 3)})
    result.sort(key=lambda x: x["rank"])
    return result[:6]


def pick_closing(member, tasks):
    blob = " ".join(t["name"].lower() for t in tasks)
    for keywords, line in member["closing_patterns"]:
        if any(k in blob for k in keywords):
            return line
    return member["closing_default"]


def build_message(member, tasks, is_monday, monday_theme):
    now = datetime.now(IST)
    day = now.timetuple().tm_yday

    greeting = member["greetings"][day % len(member["greetings"])]
    header = member["headers"][day % len(member["headers"])]
    hour = now.hour
    tod = "Good morning" if hour < 12 else ("Good afternoon" if hour < 17 else "Good evening")

    lines = []

    if is_monday and monday_theme:
        lines += [f"*{monday_theme}*", BRAILLE_BLANK]

    lines += [f"{tod}, {greeting}!", BRAILLE_BLANK, header, BRAILLE_BLANK]

    if not tasks:
        lines += [
            "Nothing urgent or high priority today. Either you crushed it yesterday or the board needs a check. Have a look on ClickUp.",
            BRAILLE_BLANK,
            f"Check your priority items on <{CLICKUP_LINK}|ClickUp>",
        ]
        return "\n".join(lines)

    cur_pri = None
    idx = 0
    for t in tasks:
        if t["priority"] != cur_pri:
            if cur_pri is not None:
                lines.append(BRAILLE_BLANK)
            cur_pri = t["priority"]
            lines += [f"*{PRIORITY_LABEL.get(cur_pri, cur_pri.capitalize())}:*", BRAILLE_BLANK]
        lines.append(f"{CIRCLED[idx]} {t['name']}")
        idx += 1

    closing = pick_closing(member, tasks)
    lines += [BRAILLE_BLANK, closing, BRAILLE_BLANK, f"Check your priority items on <{CLICKUP_LINK}|ClickUp>"]
    return "\n".join(lines)


def send_slack(slack_id, message):
    url = "https://slack.com/api/chat.postMessage"
    headers = {"Authorization": f"Bearer {SLACK_BOT_TOKEN}", "Content-Type": "application/json"}
    payload = {"channel": slack_id, "text": message}

    for attempt in range(4):
        try:
            r = requests.post(url, headers=headers, json=payload, timeout=30)
            data = r.json()
            if data.get("ok"):
                print(f"Sent to {slack_id}")
                return True
            print(f"Slack error for {slack_id}: {data.get('error')}")
            return False
        except requests.RequestException:
            time.sleep(2 ** (attempt + 1))
    return False


def notify_shri(msg):
    send_slack("U048J8186", f"Nudge could not run today. {msg}")


def main():
    now = datetime.now(IST)
    is_monday = now.weekday() == 0
    monday_theme = "This week: close the pipeline and ship the product. Everything else supports that." if is_monday else None

    for member in TEAM:
        raw = fetch_tasks(member["clickup_id"], member["statuses"])
        if raw is None:
            notify_shri(f"ClickUp was unreachable while fetching tasks for {member['name']}.")
            sys.exit(1)

        tasks = filter_and_sort(raw)
        message = build_message(member, tasks, is_monday, monday_theme)

        if not send_slack(member["slack_id"], message):
            notify_shri(f"Slack failed while sending to {member['name']}.")
            sys.exit(1)

    print("All nudges sent.")


if __name__ == "__main__":
    main()
