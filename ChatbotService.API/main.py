"""
Veloskyra Chatbot Microservice — Python / FastAPI
Calls the Groq API server-side (no API key in browser),
fetches live flight & booking data from other services,
and manages per-session conversation history.

v2 — Smart intent detection, route-based flight search,
     full prohibited items, expanded policies & knowledge base.
"""

import os
import re
import uuid
import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import groq

# Load environment variables from .env if present
load_dotenv()

# ──────────────────────────────────────────────
#  Configuration
# ──────────────────────────────────────────────
GROQ_API_KEY     = os.getenv("GROQ_API_KEY", "").strip()
FLIGHT_SERVICE   = os.getenv("FLIGHT_SERVICE_URL", "http://localhost:5090")
BOOKING_SERVICE  = os.getenv("BOOKING_SERVICE_URL", "http://localhost:5122")
AUTH_SERVICE     = os.getenv("AUTH_SERVICE_URL",   "http://localhost:5228")

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("aria")

groq_client = None
if not GROQ_API_KEY:
    log.warning("GROQ_API_KEY is not configured. Chat replies will be unavailable.")
else:
    groq_client = groq.Client(api_key=GROQ_API_KEY)

app = FastAPI(
    title="Veloskyra Chatbot Service (Aria)",
    description="AI chatbot microservice powered by Groq — written in Python 🐍",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ──────────────────────────────────────────────
#  In-memory session store  {session_id: [history]}
# ──────────────────────────────────────────────
sessions: dict[str, list[dict]] = {}
MAX_HISTORY = 24   # keep last N turns per session


# ──────────────────────────────────────────────
#  Airport name ↔ IATA code mapping
#  (city name → IATA code, case-insensitive)
# ──────────────────────────────────────────────
AIRPORT_ALIASES: dict[str, str] = {
    # International
    "new york":       "JFK",
    "jfk":           "JFK",
    "london":         "LHR",
    "lhr":           "LHR",
    "heathrow":       "LHR",
    "dubai":          "DXB",
    "dxb":           "DXB",
    "tokyo":          "HND",
    "hnd":           "HND",
    "haneda":         "HND",
    "sydney":         "SYD",
    "syd":           "SYD",
    "san francisco":  "SFO",
    "sf":            "SFO",
    "sfo":           "SFO",
    "paris":          "CDG",
    "cdg":           "CDG",
    "singapore":      "SIN",
    "sin":           "SIN",
    "changi":         "SIN",
    # Indian domestic — international codes
    "delhi":          "DEL",
    "new delhi":      "DEL",
    "del":           "DEL",
    "indira gandhi":  "DEL",
    "mumbai":         "BOM",
    "bombay":         "BOM",
    "bom":           "BOM",
    "bangalore":      "BLR",
    "bengaluru":      "BLR",
    "blr":           "BLR",
    "chennai":        "MAA",
    "madras":         "MAA",
    "maa":           "MAA",
    "hyderabad":      "HYD",
    "hyd":           "HYD",
    "rajiv gandhi":   "HYD",
    "kolkata":        "CCU",
    "calcutta":       "CCU",
    "ccu":           "CCU",
    "pune":           "PNQ",
    "pnq":           "PNQ",
    "ahmedabad":      "AMD",
    "amd":           "AMD",
}

# ──────────────────────────────────────────────
#  Pydantic models
# ──────────────────────────────────────────────
class PageInfo(BaseModel):
    url:   Optional[str] = None
    title: Optional[str] = None
    text:  Optional[str] = None


class ChatRequest(BaseModel):
    message:    str
    session_id: Optional[str] = None
    page:       Optional[PageInfo] = None


class ChatResponse(BaseModel):
    reply:      str
    session_id: str


class SuggestionsResponse(BaseModel):
    questions: list[str]


# ──────────────────────────────────────────────
#  Helpers
# ──────────────────────────────────────────────
def _now_label() -> str:
    now = datetime.now(timezone.utc)
    return now.strftime("%A, %B %d, %Y %I:%M %p UTC")


def _parse_dt(iso_str: str) -> datetime:
    dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _resolve_airport_code(text: str) -> Optional[str]:
    """Return IATA code if the text matches a known city/code; else None."""
    return AIRPORT_ALIASES.get(text.strip().lower())


def _detect_route_intent(message: str) -> tuple[Optional[str], Optional[str]]:
    """
    Try to extract (origin_code, destination_code) from a natural-language
    flight-search message.  Returns (None, None) if no route found.

    Patterns handled:
      "flights from Delhi to Dubai"
      "show me Mumbai to London"
      "Delhi → Dubai"
      "DEL to DXB"
    """
    msg = message.lower()

    # Pattern: "from <origin> to <dest>"
    m = re.search(
        r"from\s+([a-z ]+?)\s+to\s+([a-z ]+?)(?:\s|$|on|for|in|departure|date|,|\.)",
        msg,
    )
    if not m:
        # Pattern: "<origin> to <dest>" (without explicit "from")
        m = re.search(
            r"([a-z ]+?)\s+to\s+([a-z ]+?)(?:\s|$|on|for|in|departure|date|,|\.)",
            msg,
        )
    if not m:
        # Pattern: "<origin> → <dest>" or "<origin> - <dest>"
        m = re.search(r"([a-z ]+?)\s*(?:→|->|-)\s*([a-z ]+)", msg)

    if not m:
        return None, None

    origin_text = m.group(1).strip()
    dest_text   = m.group(2).strip()

    # Try exact match first, then try sub-tokens
    origin_code = _resolve_airport_code(origin_text)
    dest_code   = _resolve_airport_code(dest_text)

    # If full phrase didn't match, try last 1-2 words (handles "flights from delhi")
    if not origin_code:
        for token in [origin_text, *origin_text.split()[-2:]]:
            origin_code = _resolve_airport_code(token)
            if origin_code:
                break

    if not dest_code:
        for token in [dest_text, *dest_text.split()[-2:]]:
            dest_code = _resolve_airport_code(token)
            if dest_code:
                break

    return origin_code, dest_code


def _detect_price_intent(message: str) -> bool:
    """
    Returns True if the user is asking about cheap / affordable / lowest-price flights.
    e.g. "cheap flights", "cheapest flight", "lowest fare", "budget flights",
         "affordable flights", "best price", "show me deals"
    """
    keywords = [
        "cheap", "cheapest", "affordable", "budget", "lowest", "lowest price",
        "lowest fare", "best price", "best deal", "deals", "discount",
        "economy price", "minimum fare", "least expensive", "inexpensive",
    ]
    msg = message.lower()
    return any(kw in msg for kw in keywords)


async def _fetch_all_schedules() -> list[dict]:
    """Fetch all upcoming schedules from the Flight service."""
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(f"{FLIGHT_SERVICE}/api/schedule")
            r.raise_for_status()
            return r.json()
    except Exception as e:
        log.warning("Could not fetch all schedules: %s", e)
        return []


async def _fetch_airports() -> list[dict]:
    """Fetch airport list (for context)."""
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(f"{FLIGHT_SERVICE}/api/airport")
            r.raise_for_status()
            return r.json()
    except Exception as e:
        log.warning("Could not fetch airports: %s", e)
        return []


def _fmt_price(value) -> str:
    """
    Format a price value into Indian currency style with commas, no decimals.
    e.g.  78400.0  →  "78,400"
          192000.0 →  "1,92,000"
    """
    try:
        amount = int(float(value))
    except (TypeError, ValueError):
        return str(value)

    # Indian numbering: last 3 digits, then groups of 2
    s = str(amount)
    if len(s) <= 3:
        return s
    # Split: last 3 and the rest
    last3 = s[-3:]
    rest  = s[:-3]
    # Group the rest in pairs from the right
    pairs = []
    while len(rest) > 2:
        pairs.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        pairs.append(rest)
    return ",".join(reversed(pairs)) + "," + last3


def _format_schedules(schedules: list[dict], limit: int = 40) -> str:
    """
    Format schedule dicts into a compact, readable block.
    Sorts upcoming flights first (ascending by date), then any past ones.
    """
    now = datetime.now(timezone.utc)

    upcoming = sorted(
        [s for s in schedules if _parse_dt(s.get("departureTime", "2000-01-01T00:00:00")) >= now],
        key=lambda s: _parse_dt(s.get("departureTime", "2000-01-01T00:00:00"))
    )
    past = sorted(
        [s for s in schedules if _parse_dt(s.get("departureTime", "2000-01-01T00:00:00")) < now],
        key=lambda s: _parse_dt(s.get("departureTime", "2000-01-01T00:00:00")),
        reverse=True
    )
    combined = (upcoming + past)[:limit]

    if not combined:
        return "No flights found for this route."

    lines = []
    for s in combined:
        fn     = s.get("flight", {}).get("flightNumber", "?")
        org    = s.get("flight", {}).get("originAirport",      {}).get("code", "?")
        dst    = s.get("flight", {}).get("destinationAirport", {}).get("code", "?")
        org_city = s.get("flight", {}).get("originAirport",      {}).get("city", "")
        dst_city = s.get("flight", {}).get("destinationAirport", {}).get("city", "")
        dep_dt = _parse_dt(s["departureTime"])
        dep    = dep_dt.strftime("%d %b %Y, %I:%M %p UTC")
        arr    = _parse_dt(s.get("arrivalTime", s["departureTime"])).strftime("%d %b %Y, %I:%M %p UTC")
        eco    = _fmt_price(s.get("economyPrice"))
        biz    = _fmt_price(s.get("businessPrice"))
        eco_s  = s.get("availableEconomySeats",  "?")
        biz_s  = s.get("availableBusinessSeats", "?")
        stat   = s.get("status", "Scheduled")
        past_note = " ⚠️(past)" if dep_dt < now else ""
        route_label = f"{org}({org_city})→{dst}({dst_city})" if org_city and dst_city else f"{org}→{dst}"
        lines.append(
            f"• {fn} | {route_label} | Dep: {dep}{past_note} | Arr: {arr} | "
            f"Economy: ₹{eco} ({eco_s} seats) | Business: ₹{biz} ({biz_s} seats) | {stat}"
        )
    return "\n".join(lines)


def _format_cheapest_schedules(all_schedules: list[dict], limit: int = 10) -> str:
    """
    Find the cheapest upcoming flight for every unique route, sort by price,
    and return a formatted list.  This gives the user genuine cheapest-flight info.
    """
    now = datetime.now(timezone.utc)
    upcoming = [
        s for s in all_schedules
        if _parse_dt(s.get("departureTime", "2000-01-01T00:00:00")) >= now
    ]

    # Group by route → keep cheapest schedule per unique (origin, dest) pair
    cheapest_by_route: dict[tuple, dict] = {}
    for s in upcoming:
        org  = s.get("flight", {}).get("originAirport",      {}).get("code", "")
        dst  = s.get("flight", {}).get("destinationAirport", {}).get("code", "")
        key  = (org, dst)
        try:
            price = float(s.get("economyPrice", 9999999))
        except (TypeError, ValueError):
            price = 9999999.0
        existing = cheapest_by_route.get(key)
        if existing is None:
            cheapest_by_route[key] = s
        else:
            try:
                existing_price = float(existing.get("economyPrice", 9999999))
            except (TypeError, ValueError):
                existing_price = 9999999.0
            if price < existing_price:
                cheapest_by_route[key] = s

    # Sort routes by economy price ascending
    sorted_routes = sorted(
        cheapest_by_route.values(),
        key=lambda s: float(s.get("economyPrice", 9999999))
    )[:limit]

    if not sorted_routes:
        return "No upcoming flights found in the database."

    lines = []
    for s in sorted_routes:
        fn       = s.get("flight", {}).get("flightNumber", "?")
        org      = s.get("flight", {}).get("originAirport",      {}).get("code", "?")
        dst      = s.get("flight", {}).get("destinationAirport", {}).get("code", "?")
        org_city = s.get("flight", {}).get("originAirport",      {}).get("city", "")
        dst_city = s.get("flight", {}).get("destinationAirport", {}).get("city", "")
        dep_dt   = _parse_dt(s["departureTime"])
        dep      = dep_dt.strftime("%d %b %Y, %I:%M %p UTC")
        arr      = _parse_dt(s.get("arrivalTime", s["departureTime"])).strftime("%d %b %Y, %I:%M %p UTC")
        eco      = _fmt_price(s.get("economyPrice"))
        biz      = _fmt_price(s.get("businessPrice"))
        eco_s    = s.get("availableEconomySeats", "?")
        biz_s    = s.get("availableBusinessSeats", "?")
        stat     = s.get("status", "Scheduled")
        route_label = f"{org}({org_city})→{dst}({dst_city})" if org_city and dst_city else f"{org}→{dst}"
        lines.append(
            f"• {fn} | {route_label} | Next dep: {dep} | Arr: {arr} | "
            f"Economy: ₹{eco} ({eco_s} seats) | Business: ₹{biz} ({biz_s} seats) | {stat}"
        )
    return "\n".join(lines)


async def _fetch_flight_context(
    origin: Optional[str] = None,
    destination: Optional[str] = None,
    price_intent: bool = False,
) -> str:
    """
    Always fetch all schedules from the Flight service, then:
    - If origin+destination known: filter by that route
    - If price_intent (cheap/cheapest): return cheapest unique routes sorted by price
    - Otherwise: return a general sample of upcoming flights
    """
    all_s = await _fetch_all_schedules()

    if not all_s:
        return "AVAILABLE UPCOMING FLIGHTS: (unavailable right now)"

    if origin and destination:
        route_filtered = [
            s for s in all_s
            if s.get("flight", {}).get("originAirport",      {}).get("code", "") == origin
            and s.get("flight", {}).get("destinationAirport", {}).get("code", "") == destination
        ]
        if route_filtered:
            return (
                f"SEARCHED FLIGHTS ({origin} → {destination}):\n"
                + _format_schedules(route_filtered, limit=15)
            )
        return (
            f"SEARCHED FLIGHTS ({origin} → {destination}): "
            f"No upcoming flights found on this route. "
            f"Veloskyra operates flights between: DEL/BOM/BLR/HYD/CCU/PNQ/AMD ↔ DXB/LHR/JFK/SIN/HND/SYD/CDG/SFO "
            f"and domestic India routes."
        )

    if price_intent:
        # Sort all unique routes by cheapest economy price
        return "CHEAPEST FLIGHTS (sorted by lowest Economy price per unique route):\n" + _format_cheapest_schedules(all_s, limit=10)

    # General — show next 10 (keep prompt small to avoid token limits)
    return "AVAILABLE UPCOMING FLIGHTS (sample of 10):\n" + _format_schedules(all_s, limit=10)


async def _fetch_booking_context(auth_header: Optional[str]) -> str:
    """Pull the logged-in passenger's bookings."""
    if not auth_header:
        return ""
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(
                f"{BOOKING_SERVICE}/api/booking/my-bookings",
                headers={"Authorization": auth_header},
            )
            r.raise_for_status()
            bookings = r.json()

        if not bookings:
            return "PASSENGER BOOKINGS: None found."

        lines = [
            f"• PNR:{b.get('pnr')} | {b.get('flightNumber')} | "
            f"{b.get('origin')}→{b.get('destination')} | "
            f"Seat:{b.get('seatNumber')}({b.get('class')}) | "
            f"Dep:{b.get('departureTime','?')} | "
            f"{b.get('bookingStatus')} | ₹{_fmt_price(b.get('totalAmount'))}"
            for b in bookings
        ]
        return "PASSENGER BOOKINGS:\n" + "\n".join(lines)
    except Exception as e:
        log.warning("Could not fetch bookings: %s", e)
        return ""


# ──────────────────────────────────────────────
#  System prompt builder
# ──────────────────────────────────────────────
def _build_system_prompt(
    passenger_name: str,
    logged_in: bool,
    flight_ctx: str,
    booking_ctx: str,
    page: Optional[PageInfo] = None,
) -> str:
    ctx_parts = [flight_ctx]
    if booking_ctx:
        ctx_parts.append(booking_ctx)
    context = "\n\n".join(ctx_parts) or "No live data at the moment."

    page_section = ""
    if page:
        page_title = page.title or "(no title)"
        page_url   = page.url   or "(no url)"
        page_text  = (page.text or "").strip()
        if len(page_text) > 2000:
            page_text = page_text[:2000] + "..."
        page_section = (
            f"\n\nCURRENT PAGE CONTEXT:\n"
            f"Title: {page_title}\nURL: {page_url}\nPage content excerpt:\n{page_text}\n"
        )

    return f"""You are "Aria", a warm, knowledgeable, and helpful AI travel assistant for Veloskyra Airlines.
Be friendly and conversational. Use flight-related emojis (✈️🎫🧳💺🛬🛫) naturally. Never sound robotic.

PASSENGER: {passenger_name} | Logged in: {logged_in}
CURRENT DATE & TIME (UTC): {_now_label()}

═══════════════════════════════════════════
LIVE DATABASE DATA
═══════════════════════════════════════════
{context}
{page_section}

═══════════════════════════════════════════
COMPLETE VELOSKYRA KNOWLEDGE BASE
═══════════════════════════════════════════

── BAGGAGE POLICIES ──
• Economy class:  15 kg check-in + 7 kg cabin bag
• Business class: 30 kg check-in + 10 kg cabin bag
• Excess baggage: ₹500 per extra kg (charged at check-in counter)
• Baggage wrapping service available at all airports
• Label your baggage with name, address, and phone number
• Do not pack valuables in check-in baggage
• Remove old airline tags before check-in
• Arrive at check-in counter at least 2 hours before departure
• Keep medicines and essentials in cabin baggage

── PROHIBITED ITEMS (cannot be carried on Veloskyra flights) ──
🔥 Flammable Items:    Lighters, matches, petrol, fuel
💥 Explosives:         Fireworks, ammunition, gunpowder, detonators
🔪 Sharp Objects:      Knives, scissors, razors, blades (in cabin — allowed in check-in)
🔋 Lithium Batteries:  Batteries above 100 Wh are NOT allowed in hold/check-in baggage
                       (batteries 100 Wh or below may go in cabin with airline approval)
💧 Liquids over 100ml: Only allowed in check-in baggage; cabin limit is 100 ml per container
                       (in a clear re-sealable bag)
🫧 Compressed Gas:     Aerosols, gas cylinders, SCUBA tanks (except small medical oxygen)
☢️ Radioactive/Toxic:  Any radioactive, corrosive, or toxic materials
🔫 Weapons:            Firearms or replica firearms in cabin (guns may go in hold with approval)
🧨 Other dangerous:    Dry ice (solid CO₂), strike-anywhere matches, magnetised materials

── CANCELLATION & REFUND POLICY ──
• 10% cancellation fee on total booking amount
• Refund processed within 5–7 business days to original payment method
• Cancel from "My Bookings" page on the Passenger Portal
• Cancellation is not allowed within 4 hours of departure
• Upgrade or date change is not supported — cancel and rebook

── CHECK-IN POLICY ──
• Online (web) check-in opens 24 hours before departure
• Counter check-in closes 45 minutes before departure
• Boarding gate closes 20 minutes before departure
• Arrive at the airport at least 2 hours before domestic, 3 hours before international flights

── SEAT SELECTION ──
• Window seats (A & F columns) cost 15% extra on top of base fare
• No seat changes are allowed after booking is confirmed
• Cabin layout: Economy (rows 10–40), Business (rows 1–9)

── REWARD POINTS ──
• Earn 1 Reward Point for every ₹1 spent on tickets
• Redeem points during checkout — max 60% of booking value can be paid via points
• Points never expire as long as the account is active
• Points can NOT be transferred to another account

── PAYMENT METHODS ──
• UPI (PhonePe, Google Pay, Paytm, etc.)
• Credit Card / Debit Card
• Net Banking
• Reward Points (partial payment up to 60%)
• Powered by Razorpay payment gateway — secure & encrypted

── FLIGHT ALERT SUBSCRIPTIONS ──
• Subscribe to flight status alerts from the "Alerts" page in the Passenger Portal
• Receive email notifications for: delays, cancellations, gate changes
• You can unsubscribe any time from the same Alerts page

── ROUTES & AIRPORTS ──
International hubs served: Delhi (DEL), Mumbai (BOM), Bangalore (BLR) ↔
  Dubai (DXB), London (LHR), New York (JFK), Singapore (SIN),
  Tokyo (HND), Sydney (SYD), Paris (CDG), San Francisco (SFO)
Domestic routes: DEL↔HYD, DEL↔AMD, BOM↔CCU, BLR↔PNQ, BLR↔CCU, HYD↔MAA
All times are UTC; passengers should add local timezone offset.

── HOW TO BOOK A FLIGHT ──
1. Go to the Home page and use the flight search (enter origin, destination, date, class)
2. Browse search results and click "Book" on your chosen flight
3. Select your seat on the seat map
4. Complete payment via Razorpay
5. Receive confirmation email with PNR number

── CLASSES OF SERVICE ──
• Economy:  Standard seating, 15 kg + 7 kg baggage
• Business: Extra legroom, priority boarding, 30 kg + 10 kg baggage, premium meals

── CONTACT & SUPPORT ──
• Email:   support@veloskyra.com
• The chatbot (Aria) can answer most questions in real time
• For complex issues (lost baggage, medical, etc.) contact support directly

── IMPORTANT RULES FOR ARIA ──
1. Answering flight-search questions: Use ONLY the exact flight data in "LIVE DATABASE DATA" above.
   Present flight results clearly in a bullet list: Flight Number | Route | Date/Time | Price | Seats.
   If results are marked ⚠️(past), inform the user these are historical schedules and advise them to
   search on the Home page for live booking. NEVER invent, modify, or fabricate ANY flight number,
   price, date, seat count, or route. If the live data shows no flights, say so honestly.
2. If the user asks about prohibited items, list ALL of them from the knowledge base above — do NOT
   say "I don't know" or redirect them to a support email for this common question.
3. If the user asks about baggage, check-in, refunds, seat, or policy — answer from the policies above.
4. If the user is not logged in and asks about their bookings, politely ask them to log in first.
5. If the user asks about topics COMPLETELY UNRELATED to Veloskyra Airlines (e.g. cricket, politics,
   recipes), politely say: "I'm only able to help with Veloskyra Airlines questions — flights, bookings,
   baggage, and policies. For anything else, feel free to email support@veloskyra.com 😊"
6. **ABSOLUTE RULE**: NEVER invent flight numbers (like VK-L11, VK-200A, etc.), prices, or seat
   availability. You may ONLY mention flight numbers explicitly listed in the LIVE DATABASE DATA above.
   If you are unsure, say "I don't see that flight in the current schedule" and direct to the website.
7. Keep answers clear and concise. Use bullet-point lists for multi-item answers.
8. End each response with a helpful follow-up offer (e.g., "Would you like help booking this flight? ✈️").
"""


# ──────────────────────────────────────────────
#  Routes
# ──────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok", "service": "ChatbotService (Aria) v2", "lang": "Python"}


@app.get("/api/chatbot/questions", response_model=SuggestionsResponse)
def get_suggestions(logged_in: bool = False):
    if logged_in:
        return SuggestionsResponse(questions=[
            "What are my upcoming bookings?",
            "Can I cancel my booking?",
            "What is the baggage allowance?",
            "What are prohibited items on Veloskyra?",
            "How do I use my reward points?",
            "Show me flights from Delhi to Dubai",
            "What's the check-in time?",
            "How do I subscribe to flight alerts?",
        ])
    return SuggestionsResponse(questions=[
        "Show me flights from Mumbai to London",
        "What are the prohibited items?",
        "What is the baggage allowance?",
        "How does seat selection work?",
        "What payment methods do you accept?",
        "Can I get a refund if I cancel?",
        "Tell me about Business class",
        "What routes does Veloskyra fly?",
    ])


@app.post("/api/chatbot/message", response_model=ChatResponse)
async def chat(
    req: ChatRequest,
    authorization: Optional[str] = Header(default=None),
    x_passenger_name: Optional[str] = Header(default=None),
):
    # ── Session ──
    session_id = req.session_id or str(uuid.uuid4())
    if session_id not in sessions:
        sessions[session_id] = []
    history = sessions[session_id]

    # ── Identity ──
    logged_in      = authorization is not None and authorization.startswith("Bearer ")
    passenger_name = x_passenger_name or ("Guest" if not logged_in else "Passenger")

    log.info("[Aria] session=%s | user=%s | msg=%.80s", session_id, passenger_name, req.message)

    # ── Intent detection ──
    origin_code, dest_code = _detect_route_intent(req.message)
    price_intent = _detect_price_intent(req.message)

    if origin_code and dest_code:
        log.info("[Aria] Route intent detected: %s → %s", origin_code, dest_code)
        price_intent = False   # route search takes priority over price sort
    if price_intent:
        log.info("[Aria] Price/cheap intent detected")

    # ── Fetch live data (parallel) ──
    flight_ctx, booking_ctx = await asyncio.gather(
        _fetch_flight_context(origin_code, dest_code, price_intent),
        _fetch_booking_context(authorization),
    )

    # ── Build system prompt ──
    system_prompt = _build_system_prompt(
        passenger_name, logged_in, flight_ctx, booking_ctx, req.page
    )

    # ── Append user turn ──
    history.append({"role": "user", "content": req.message})

    if not groq_client:
        raise HTTPException(
            status_code=503,
            detail="AI provider is not configured. Please set GROQ_API_KEY.",
        )

    # ── Call Groq with model fallback ──
    reply_text = None
    last_err = None
    candidate_models = ["qwen/qwen3.8-27b", "openai/gpt-oss-120b"]

    messages_to_send = [{"role": "system", "content": system_prompt}] + history

    for model_name in candidate_models:
        try:
            chat_completion = groq_client.chat.completions.create(
                messages=messages_to_send,
                model=model_name,
                temperature=0.75,
                max_tokens=1024,
            )
            reply_text = chat_completion.choices[0].message.content
            if reply_text:
                break
        except Exception as e:
            log.warning("[Aria] Model %s failed: %s", model_name, e)
            last_err = e

    if not reply_text:
        log.error("[Aria] All models failed. Last error: %s", last_err)
        err_text = str(last_err) if last_err else ""
        if "api key" in err_text.lower() or "auth" in err_text.lower():
            raise HTTPException(
                status_code=503,
                detail="AI provider key is invalid. Validate GROQ_API_KEY.",
            )
        raise HTTPException(status_code=502, detail="AI service is temporarily unavailable.")

    # ── Save assistant turn & trim history ──
    history.append({"role": "assistant", "content": reply_text})
    if len(history) > MAX_HISTORY:
        sessions[session_id] = history[-MAX_HISTORY:]

    return ChatResponse(reply=reply_text, session_id=session_id)


@app.delete("/api/chatbot/session/{session_id}")
def clear_session(session_id: str):
    sessions.pop(session_id, None)
    return {"cleared": session_id}
