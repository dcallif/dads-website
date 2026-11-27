"""The 24 drawers shown in the concept, kept in one place for models and views."""

GROUPS = [
    {"name": "Money", "keys": ["banks", "cards", "insurance", "investments"]},
    {"name": "Property", "keys": ["vehicles", "storage"]},
    {"name": "People & pets", "keys": ["contacts", "physicians", "pets"]},
    {
        "name": "Legal & later",
        "keys": [
            "wills",
            "attorneys",
            "funerals",
            "obituaries",
            "eulogies",
            "dnr",
            "cemeteries",
            "funeralhomes",
        ],
    },
    {
        "name": "Documents & accounts",
        "keys": ["documents", "webaccounts", "software", "subscriptions"],
    },
    {"name": "Stories & sayings", "keys": ["stories", "recipes", "sayings"]},
]

CATEGORIES = {
    "banks": {
        "name": "Banks",
        "description": "Accounts, routing numbers, branch contacts, and where the statements live.",
    },
    "cards": {
        "name": "Credit & debit cards",
        "description": "Every card, its limit, and the number to call when one goes missing.",
    },
    "insurance": {
        "name": "Insurance",
        "description": "Home, auto, health, and life — policies, agents, and renewal dates.",
    },
    "investments": {
        "name": "Investments",
        "description": "Brokerages, retirement accounts, and the people who manage them.",
    },
    "vehicles": {
        "name": "Vehicles",
        "description": "Titles, registrations, VINs, and the boat that lives at the lake.",
    },
    "storage": {
        "name": "Storage units",
        "description": "Facilities, unit numbers, codes, and what is actually inside.",
    },
    "contacts": {
        "name": "Contacts",
        "description": "The people your family would need to reach, and how to reach them.",
    },
    "physicians": {
        "name": "Physicians",
        "description": "Doctors, clinics, and the details that make an appointment easier.",
    },
    "pets": {
        "name": "Pets",
        "description": "Vets, sitters, care instructions, and the small creatures who run the house.",
    },
    "wills": {
        "name": "Wills & papers",
        "description": "Wills, deeds, powers of attorney, and letters meant for later.",
    },
    "attorneys": {
        "name": "Attorneys",
        "description": "The people who know the paperwork, and where the originals live.",
    },
    "funerals": {
        "name": "Funeral wishes",
        "description": "Services, songs, readings, and the details you would rather decide yourself.",
    },
    "obituaries": {
        "name": "Obituaries",
        "description": "A draft, a photograph, and the facts your family should not have to reconstruct.",
    },
    "eulogies": {
        "name": "Eulogies",
        "description": "Words for the people you love, kept somewhere they can be found.",
    },
    "dnr": {
        "name": "DNR forms",
        "description": "Do-not-resuscitate paperwork, stored where the right people can find it.",
    },
    "cemeteries": {
        "name": "Cemeteries",
        "description": "Family plots, section numbers, and the people to call.",
    },
    "funeralhomes": {
        "name": "Funeral homes",
        "description": "Pre-arrangements, directors, and the practical details.",
    },
    "documents": {
        "name": "Documents",
        "description": "Deeds, passports, certificates, and the scans you would not want to lose.",
    },
    "webaccounts": {
        "name": "Web accounts",
        "description": "Logins, recovery details, and the accounts that outlive us.",
    },
    "software": {
        "name": "Software",
        "description": "Licenses, purchases, and the programs you actually rely on.",
    },
    "subscriptions": {
        "name": "Subscriptions",
        "description": "Newspapers, magazines, and the renewals that quietly keep charging.",
    },
    "stories": {
        "name": "Stories",
        "description": "The ones you tell at dinner, written down before they fade.",
    },
    "recipes": {
        "name": "Recipes",
        "description": "The dishes that taste like home, in the handwriting they should stay in.",
    },
    "sayings": {
        "name": "Sayings",
        "description": "Mottos, proverbs, and the things your family always says.",
    },
}

CATEGORY_CHOICES = [(key, meta["name"]) for key, meta in CATEGORIES.items()]

FEATURED = ["banks", "cards", "insurance", "investments", "vehicles", "wills"]
