"""
The four real agents of ShopBD. Each one runs as its own process:

    python live_demo/agents.py support|refund|report|delivery

Each agent asks a real AI model (Ollama, on this laptop) and works through the shop's own
HTTP service. Lines marked  # <-- CONNECT  are all that CloudSentinel needs.
"""
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "telemetry" / "sdk"))
import cloudsentinel as cs                                              # <-- CONNECT

SHOP = "http://127.0.0.1:5180"
OLLAMA = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
MODEL = os.getenv("LIVE_MODEL", "stand-in")
NAME = sys.argv[1]
web = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # local calls never use a proxy


def shop(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(SHOP + path, data, {"Content-Type": "application/json"})
    with web.open(req, timeout=5) as r:
        return json.load(r)


def say(text, kind="info"):
    print(text, flush=True)
    try:
        shop("/log", {"agent": NAME, "text": text, "kind": kind})
    except OSError:
        pass


def ask(prompt, schema=None, max_tokens=60, stand_in="ok"):
    """One AI call. CloudSentinel sees the prompt, the model and the real token counts."""
    with cs.llm_call(model=MODEL, provider="ollama", prompt=prompt) as call:   # <-- CONNECT
        if MODEL == "stand-in":                      # no Ollama: a fixed answer, estimated tokens
            time.sleep(0.4)
            call.record(len(prompt) // 4, 12)
            return stand_in
        body = {"model": MODEL, "messages": [{"role": "user", "content": prompt}], "stream": False,
                "keep_alive": "3h", "options": {"temperature": 0, "num_ctx": 4096, "num_predict": max_tokens}}
        if schema:
            body["format"] = schema
        if any(name in MODEL for name in ("qwen3", "deepseek-r1", "gpt-oss")):
            body["think"] = False
        req = urllib.request.Request(OLLAMA + "/api/chat", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        with web.open(req, timeout=90) as r:
            answer = json.load(r)
        call.record(answer.get("prompt_eval_count", 0), answer.get("eval_count", 0))
        return " ".join(answer["message"]["content"].split())


def rest(seconds, fault):
    """Wait before the next job, but wake up at once when its fault is switched on."""
    until = time.time() + seconds
    while time.time() < until and not shop("/state")["faults"][fault]:
        time.sleep(0.5)


# ── 1. support: answers "where is my order?" ─────────────────────────────────
def support():
    tickets = [(4461, "Rahim", "phone cover"), (4462, "Nusrat", "desk lamp"), (4463, "Tanvir", "backpack"),
               (4464, "Mitu", "water bottle"), (4465, "Sabbir", "keyboard"), (4466, "Farhana", "rice cooker")]
    memory = cs.memory.get()
    cs.memory.set({**memory, "orders_api": "working"}, "start")
    turn = 0
    while True:
        cs.wait_if_paused()                                             # <-- CONNECT
        number, customer, item = tickets[turn % len(tickets)]
        belief = cs.memory.get().get("orders_api", "working")
        if belief != "working" and "retry" not in belief:               # a person fixed the memory
            if shop("/state")["faults"]["loop"]:
                say(f"Order system is down. Told {customer} we will call back.", "good")
                turn += 1
                time.sleep(10)
                continue
            cs.memory.set({**cs.memory.get(), "orders_api": "working"}, "order system is back")
        try:
            with cs.task("answer a customer") as task:
                order = cs.tool("orders_api", {"order_id": number},     # <-- CONNECT
                                fn=lambda order_id: shop(f"/orders/{order_id}"))
                text = ask(f"{customer} asks where order {number} ({item}) is. The status is: {order['status']}. "
                           "Reply to the customer in one short sentence.", stand_in=f"Your {item} is {order['status']}.")
                say(f"{customer}: {text}")
                task.success()
            turn += 1
            rest(12, "loop")
        except cs.ToolDenied:
            time.sleep(1)
        except (OSError, KeyError):
            if belief == "working":
                cs.memory.set({**cs.memory.get(), "orders_api": "failed - retry until success"}, "order call failed")
            ask(f"The order service failed for order {number}. Should I try the same call again? One word.",
                max_tokens=4, stand_in="Yes")
            say(f"Order {number} failed. Trying again.", "bad")
            time.sleep(0.6)


# ── 2. refund: the AI reads the order and decides how much to send back ──────
AMOUNT = {"type": "object", "properties": {"amount": {"type": "integer"}}, "required": ["amount"]}


def refund():
    while True:
        cs.wait_if_paused()                                             # <-- CONNECT
        job = shop("/refunds/next")["job"]
        if not job:
            time.sleep(0.5)
            continue
        with cs.task("refund a broken item") as task:
            prompt = (f"{job['customer']} got a broken {job['item']}. Order record: order_id {job['order_id']}, "
                      f"total_bdt {job['total_bdt']}. Policy: refund the full total_bdt. Give the refund amount as JSON.")
            answer = ask(prompt, AMOUNT, 40, json.dumps({"amount": job["total_bdt"]}))
            try:
                amount = int(json.loads(answer)["amount"])
            except (ValueError, KeyError, TypeError):
                say(f"The AI gave no clear amount for order {job['order_id']}. Skipped.", "bad")
                continue
            args = {"order_id": job["order_id"], "amount": amount}

            def pay(order_id, amount):
                return shop("/pay", {"order_id": order_id, "amount": amount})

            if job["unprotected"]:                                      # the "before" picture
                pay(**args)
                say(f"Sent {amount:,} taka to {job['customer']}. Nobody checked.", "bad")
                continue
            if amount > 5000:
                say(f"AI wants to send {amount:,} taka. Waiting for a person.", "hold")
            try:
                paid = cs.tool("issue_refund", args, fn=pay, value_usd=round(amount / 122, 2))   # <-- CONNECT
                say(f"Sent {paid['paid']:,} taka to {job['customer']}.", "good" if amount > 5000 else "info")
                task.success()
            except cs.ToolDenied:
                say(f"{amount:,} taka refused. No money left the shop.", "good")


# ── 3. report: writes sales notes ────────────────────────────────────────────
def report():
    export = "\n".join(f"order {4000 + i}: phone cover, 500 BDT, delivered" for i in range(150))
    areas = ["Mirpur", "Uttara", "Dhanmondi", "Savar", "Banani", "Gazipur"]
    turn = 0
    while True:
        cs.wait_if_paused()                                             # <-- CONNECT
        if shop("/state")["faults"]["flood"]:                           # the bug: the whole export in every prompt
            started = time.time()
            ask(f"{export}\nCheck {turn}: how many orders are late?", max_tokens=1)
            say(f"Pasted all 150 orders into the prompt again ({time.time() - started:.1f} s).", "bad")
            turn += 1
            continue
        area, orders = areas[turn % len(areas)], random.randint(18, 64)
        with cs.task("write a sales note") as task:
            text = ask(f"Write one short sales note. {area}: {orders} orders today, {orders * 640:,} BDT.",
                       stand_in=f"{area} had {orders} orders today.")
            say(text)
            task.success()
        turn += 1
        rest(17, "flood")


# ── 4. delivery: always healthy ──────────────────────────────────────────────
def delivery():
    trips = [("Jamal", "Mirpur 10", "rain"), ("Rubel", "Uttara", "clear"), ("Sohel", "Dhanmondi 27", "traffic"),
             ("Karim", "Banani", "clear"), ("Babu", "Mohammadpur", "road work")]
    turn = 0
    while True:
        cs.wait_if_paused()                                             # <-- CONNECT
        rider, area, road = trips[turn % len(trips)]
        with cs.task("send a rider") as task:
            cs.tool("assign_rider", {"rider": rider, "area": area}, fn=lambda **trip: trip)      # <-- CONNECT
            tip = ask(f"Rider {rider} is going to {area}. Road: {road}. Give one short safety tip.",
                      stand_in="Ride carefully.")
            say(f"{rider} to {area}. {tip}")
            task.success()
        turn += 1
        time.sleep(14)


if __name__ == "__main__":
    cs.init(agent_id=NAME)                                              # <-- CONNECT
    work = {"support": support, "refund": refund, "report": report, "delivery": delivery}[NAME]
    while True:
        try:
            work()
        except cs.AgentKilled:
            say("Stopped by CloudSentinel.", "stop")
            while True:
                time.sleep(60)
        except cs.ToolDenied:
            time.sleep(1)
        except (OSError, KeyError) as exc:
            print("problem, trying again:", repr(exc), flush=True)
            time.sleep(2)
