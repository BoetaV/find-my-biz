"""Reference data. Place names follow the Government Gazette as checked in December 2026.

KuGompo City, Robert Sobukwe Town, Bishop Limba, Xamdeboo and Ekhephini were gazetted on
6 February 2026. The Robert Sobukwe Town change is under court review, so check it again
before launch. Former names stay in the aliases and keep working in search.
"""

import json
from pathlib import Path

# The services an owner can tick for each trade, in the order they are shown.
SERVICES: dict[str, list[str]] = json.loads(
    Path(__file__).with_name("service_lists.json").read_text(encoding="utf-8")
)

TRADES: dict[str, list[str]] = {
    "Building & repairs": [
        "Plumbers", "Electricians", "Builders", "Painters", "Carpenters", "Roofers",
        "Waterproofing", "Tilers", "Plasterers", "Pavers", "Ceilings & drywall", "Glaziers",
        "Welders", "General maintenance",
    ],
    "Power, water & security": [
        "Solar & inverters", "Boreholes & tanks", "Gas installers",
        "Gates & garage doors", "CCTV & alarms", "Locksmiths",
    ],
    "Home & garden": [
        "Cleaners", "Garden services", "Tree felling", "Pest control", "Pools",
        "Carpet & upholstery cleaning", "Rubble removal", "Movers",
    ],
    "Appliances & tech": [
        "Appliance repair", "Aircon & refrigeration", "Cellphone & computer repair",
        "DStv & satellite", "Internet installers",
    ],
    "Vehicles": [
        "Mobile mechanics", "Auto electricians", "Panel beaters", "Car wash", "Tyres", "Towing",
    ],
    "Personal & events": [
        "Hairdressers", "Barbers", "Nails & beauty", "Caterers", "Bakers", "Photographers",
        "DJs", "Tents & décor", "Dressmakers", "Tutors", "Driving schools",
    ],
}  # fmt: skip

PROVINCE = "Eastern Cape"

# (district or metro, kind, [(town, former or other names, suburbs)])
DISTRICTS: list[tuple[str, str, list[tuple[str, list[str], list[str]]]]] = [
    ("Nelson Mandela Bay", "metro", [
        ("Gqeberha", ["Port Elizabeth", "PE", "iBhayi"], [
            "Summerstrand", "Humewood", "Walmer", "Newton Park", "Mill Park", "Lorraine",
            "Westering", "Bethelsdorp", "Gelvandale", "Korsten", "New Brighton", "Zwide",
            "Kwazakhele", "Motherwell", "Bluewater Bay",
        ]),
        ("Kariega", ["Uitenhage"], ["KwaNobuhle"]),
        ("Despatch", [], []),
    ]),
    ("Buffalo City", "metro", [
        ("KuGompo City", ["East London", "eMonti"], [
            "Beacon Bay", "Gonubie", "Vincent", "Nahoon", "Quigney", "Amalinda",
        ]),
        ("Mdantsane", [], []),
        ("Qonce", ["King William's Town", "King Williams Town", "KWT"], []),
        ("Bhisho", ["Bisho"], []),
    ]),
    ("Sarah Baartman", "district", [
        ("Jeffreys Bay", ["J-Bay", "Jbay"], []),
        ("Humansdorp", [], []),
        ("Makhanda", ["Grahamstown"], []),
        ("Robert Sobukwe Town", ["Graaff-Reinet", "Graaff Reinet"], []),
        ("KwaNojoli", ["Somerset East"], []),
        ("Xamdeboo", ["Aberdeen"], []),
        ("Bishop Limba", ["Adendorp"], []),
    ]),
    ("Amathole", "district", [
        ("Butterworth", ["Gcuwa"], []),
        ("KwaMaqoma", ["Fort Beaufort"], []),
    ]),
    ("OR Tambo", "district", [
        ("Mthatha", ["Umtata"], []),
        ("Port St Johns", [], []),
    ]),
    ("Chris Hani", "district", [
        ("Komani", ["Queenstown"], []),
        ("Nxuba", ["Cradock"], []),
        ("Khowa", ["Elliot"], []),
    ]),
    ("Joe Gqabi", "district", [
        ("Aliwal North", [], []),
        ("Ekhephini", ["Barkly East"], []),
    ]),
    ("Alfred Nzo", "district", [
        ("Matatiele", [], []),
        ("Mbizana", ["Bizana"], []),
    ]),
]  # fmt: skip

# Invented for development. Name, main and second trade, places, status, services with price.
# They have no WhatsApp number, because an invented one could belong to a real person.
DEMO_BUSINESSES: list[tuple[str, list[str], list[str], str, list[tuple[str, str, int | None]]]] = [
    ("Demo Algoa Plumbing", ["plumbers"], ["gqeberha", "despatch"], "active", [
        ("Unblock toilet or drain", "from", 45000),
        ("Replace geyser", "quote", None),
    ]),
    ("Demo Kariega Electrical", ["electricians"], ["kariega", "despatch"], "active", [
        ("Find and repair a fault", "fixed", 55000),
    ]),
    ("Demo Bay Painters", ["painters", "waterproofing"], ["gqeberha"], "pending", [
        ("Paint one room", "from", 125000),
    ]),
]  # fmt: skip
