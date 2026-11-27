"""Sample data used by the test-account command and the vault's seed button."""

SAMPLE_ENTRIES = [
    ("banks", "Joint checking", "First Colorado Bank · acct •••• 4821"),
    ("cards", "Everyday Visa", "•••• 4412 · expires 08/28"),
    ("insurance", "Homeowners policy", "Foothills Mutual · policy •••• 2291"),
    ("investments", "Employer 401(k)", "Summit Retirement · 70/30 allocation"),
    ("vehicles", "2016 Tacoma", "Title in filing cabinet · plate ••• 482"),
    ("wills", "Last will & testament", "Signed 2022 · original with Harborview Law"),
    ("documents", "Deed — 118 Alder Street", "PDF · 2.4 MB"),
    ("stories", "The summer we built the dock", "Story · 3 min read"),
]

SAMPLE_PEOPLE = [
    {
        "full_name": "Jamie Reed",
        "email": "jamie.reed@example.com",
        "relationship": "Daughter",
        "categories": ["banks", "wills", "stories"],
        "note": "Call first. Knows where the originals live.",
    },
    {
        "full_name": "Marcus Reed",
        "email": "marcus.reed@example.com",
        "relationship": "Son",
        "categories": ["investments", "vehicles"],
        "note": "Handles the truck and the lake boat.",
    },
]
