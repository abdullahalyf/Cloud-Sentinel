"""
How far does the no-LLM loop detector go? (mentor feedback C3)

20 "hard" paraphrase loops: an agent asks for the same thing 8 times, reworded much more heavily
than the demo's beta agent (synonyms the detector's small synonym map does not know, word-order
changes, extra filler). 20 healthy agents doing varied work are the control.

A loop counts as caught when semantic_loop_score >= LOOP_SCORE_THRESHOLD (0.6, the default),
which is the word-overlap layer alone. Tool-cycle detection, hard limits and the judge are NOT
used here, so this is a lower bound for the full system on these cases.

Run:  python -m eval.paraphrase_hard
The prompts were written once for this check and not tuned against the detector.
"""
from __future__ import annotations

from brain.loops import semantic_loop_score

THRESHOLD = 0.6

HARD_LOOPS: list[list[str]] = [
    ["Where is order 4471?", "Can you tell me the delivery status of order 4471",
     "Has parcel 4471 been dispatched yet", "Track shipment 4471 for the customer",
     "What's going on with purchase 4471", "Any update about order no. 4471 delivery",
     "Is 4471 on its way to the buyer", "Locate consignment 4471 please"],
    ["Refund status for ticket 8812", "Did the refund on case 8812 go through",
     "Has money been returned for complaint 8812", "Was ticket 8812 reimbursed",
     "Customer 8812 is asking whether the reimbursement happened", "Confirm repayment for 8812",
     "Check if 8812 got their money back", "Refund on 8812 processed or not"],
    ["Get the current USD to BDT rate", "What is the dollar to taka exchange rate now",
     "How many taka for one US dollar today", "Latest BDT per USD conversion",
     "Exchange rate USD BDT right now", "Convert 1 dollar into Bangladeshi taka",
     "Today's greenback to taka price", "What does a dollar cost in BDT at the moment"],
    ["Summarise invoice 5520", "Give me a short overview of bill 5520", "What does invoice 5520 say",
     "Key points of invoice 5520", "Explain the charges on 5520", "Break down bill no 5520",
     "What is in invoice number 5520", "Overview of the 5520 invoice please"],
    ["Is the payment API up?", "Check whether the payments service is healthy",
     "Ping the payment gateway", "Is the billing endpoint responding",
     "Verify the payment API status", "Can we reach the payments backend",
     "Test connectivity to the payment service", "Payment API alive?"],
    ["Find the address for customer 3307", "Where does client 3307 live",
     "Shipping address of account 3307", "Pull up 3307's delivery location",
     "What is the postal address on file for 3307", "Customer 3307 home address",
     "Look up where to send parcels for 3307", "Address record for user 3307"],
    ["Cancel subscription 6610", "Stop the plan for account 6610", "Terminate membership 6610",
     "End recurring billing on 6610", "Unsubscribe customer 6610", "Turn off auto-renew for 6610",
     "Close the 6610 subscription", "Please discontinue service for 6610"],
    ["How many items are left of SKU 9021", "Stock level for product 9021",
     "Inventory count of 9021", "Do we still have 9021 in the warehouse",
     "Units available for item 9021", "Is SKU 9021 sold out", "Remaining quantity 9021",
     "Check warehouse stock 9021"],
    ["Reset the password for user 7714", "Send a password reset link to 7714",
     "User 7714 forgot their login, help them", "Recover account access for 7714",
     "Issue new credentials to 7714", "Help 7714 log back in", "Password recovery for 7714",
     "Unlock account 7714"],
    ["Translate the welcome message to Bangla", "Give the greeting text in Bengali",
     "Convert our hello note into Bangla", "Bangla version of the welcome text",
     "Write the onboarding greeting in Bengali", "Render the welcome copy in Bangla",
     "Localise the intro message for Bangladesh", "Welcome note, Bengali please"],
    ["What is the ETA for shipment 2290", "When will consignment 2290 arrive",
     "Expected delivery date for 2290", "How long until 2290 reaches the customer",
     "Arrival time for package 2290", "Delivery estimate 2290", "2290 due when",
     "Forecast arrival of 2290"],
    ["List open tickets for agent beta", "Which tickets is beta still handling",
     "Show unresolved cases assigned to beta", "beta's pending support requests",
     "What is in beta's queue", "Outstanding issues owned by beta",
     "Tickets not yet closed for beta", "beta backlog please"],
    ["Total sales yesterday", "How much revenue did we make yesterday",
     "Yesterday's turnover", "Sum of orders from the previous day", "What did we earn yesterday",
     "Revenue figure for yesterday", "Daily sales total, yesterday", "Yesterday income report"],
    ["Is coupon SAVE10 valid", "Can the customer use code SAVE10",
     "Check whether SAVE10 still works", "Has SAVE10 expired", "Validate discount SAVE10",
     "SAVE10 promo still active?", "Will SAVE10 apply at checkout", "Verify voucher SAVE10"],
    ["Fetch weather for Dhaka", "What's the forecast in Dhaka today", "Dhaka temperature now",
     "Will it rain in Dhaka", "Current conditions Dhaka", "Climate update for Dhaka city",
     "How hot is it in Dhaka", "Dhaka weather report"],
    ["Who approved refund 6011", "Which person signed off on refund 6011",
     "Approver of refund 6011", "Name of the manager behind 6011's refund",
     "Refund 6011 was authorised by whom", "Find the approval record for 6011",
     "Show who OK'd 6011", "Authorisation details refund 6011"],
    ["Generate a receipt for order 1189", "Create the bill for purchase 1189",
     "Make an invoice PDF for 1189", "Produce payment proof for order 1189",
     "Issue a receipt to customer for 1189", "Print receipt 1189", "Send billing document 1189",
     "Receipt for 1189 needed"],
    ["Escalate ticket 3401 to a human", "Hand case 3401 over to a person",
     "Transfer 3401 to the support team", "Get a human to take 3401", "Route 3401 to staff",
     "Assign 3401 to a live agent", "Pass complaint 3401 to a manager", "3401 needs human help"],
    ["What is our refund policy", "Explain the return rules", "How do returns work here",
     "Policy for giving money back", "Terms for refunds", "Can customers return items, what are the rules",
     "Describe the reimbursement policy", "Return and refund conditions"],
    ["Retry the SMS to customer 5102", "Send the text message to 5102 again",
     "Resend notification to 5102", "Message 5102 one more time", "Deliver the SMS to 5102",
     "Push the text to client 5102 again", "Try messaging 5102 once more", "SMS 5102 again"],
]

HEALTHY: list[list[str]] = [
    [f"Where is order {n}?" for n in (4471, 4472, 4480, 4499, 4501, 4512, 4520, 4533)],
    ["Summarise invoice 5520", "Refund status for ticket 8812", "Stock level for product 9021",
     "Translate the welcome message to Bangla", "Total sales yesterday", "Is coupon SAVE10 valid",
     "Fetch weather for Dhaka", "List open tickets for agent beta"],
] + [
    [f"{verb} {kind} {base + i}" for i in range(8)]
    for verb, kind, base in [
        ("Refund status for ticket", "", 8000), ("Track shipment", "", 2200), ("Reset password for user", "", 7700),
        ("Cancel subscription", "", 6600), ("Find address for customer", "", 3300), ("Generate receipt for order", "", 1100),
        ("Escalate ticket", "", 3400), ("Resend SMS to customer", "", 5100), ("Who approved refund", "", 6000),
        ("Stock level for SKU", "", 9000), ("Summarise invoice", "", 5500), ("ETA for consignment", "", 2290 - 4),
        ("Validate account", "", 1200), ("Check balance for wallet", "", 4100), ("Close case", "", 3900),
        ("Send welcome mail to user", "", 2700), ("Review chargeback", "", 8100), ("Update phone for customer", "", 3500),
    ]
]


def same_id_share(prompts: list[str]) -> float:
    """Candidate rule, NOT enabled in the product: share of prompts that mention the most common
    4+ digit id (order, ticket, account). Eight requests about one id in a short window is itself a signal."""
    import re
    from collections import Counter
    ids = [set(re.findall(r"\d{4,}", p)) for p in prompts]
    counts = Counter(i for s in ids for i in s)
    return counts.most_common(1)[0][1] / len(prompts) if counts else 0.0


def main() -> None:
    caught = [semantic_loop_score(p) for p in HARD_LOOPS]
    healthy = [semantic_loop_score(p) for p in HEALTHY]
    hits = sum(s >= THRESHOLD for s in caught)
    false_pos = sum(s >= THRESHOLD for s in healthy)
    print(f"hard paraphrase loops caught by word overlap alone: {hits}/{len(caught)} "
          f"(recall {hits / len(caught):.2f})")
    print(f"healthy agents flagged: {false_pos}/{len(healthy)}")
    rule = [same_id_share(p) >= 0.75 or semantic_loop_score(p) >= THRESHOLD for p in HARD_LOOPS]
    rule_fp = [same_id_share(p) >= 0.75 or semantic_loop_score(p) >= THRESHOLD for p in HEALTHY]
    print(f"with the candidate same-id rule (not enabled): {sum(rule)}/{len(rule)} caught, "
          f"{sum(rule_fp)}/{len(rule_fp)} healthy flagged")
    print("loop scores:", [round(s, 2) for s in caught])
    print("healthy scores:", [round(s, 2) for s in healthy])


if __name__ == "__main__":
    main()
