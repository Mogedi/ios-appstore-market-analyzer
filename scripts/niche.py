
NICHE_RULES = {
    "Games": "Games",
    "Social Networking": "Social",
    "Photo & Video": "Photo/Video",
    "Entertainment": "Entertainment",
    "Music": "Music",
    "Health & Fitness": "Health/Fitness",
    "Finance": "Finance",
    "Productivity": "Productivity",
    "Education": "Education",
    "Shopping": "Shopping/E-commerce",
    "Food & Drink": "Food/Drink",
    "Travel": "Travel",
    "Sports": "Sports",
    "News": "News",
    "Lifestyle": "Lifestyle",
    "Utilities": "Utilities",
    "Navigation": "Navigation",
    "Reference": "Reference",
    "Books": "Books",
    "Medical": "Medical",
    "Business": "Business",
    "Weather": "Weather",
}
KEYWORD_NICHES = [
    ("photo", "Photo/Video"), ("video", "Photo/Video"), ("camera", "Photo/Video"),
    ("fitness", "Health/Fitness"), ("workout", "Health/Fitness"), ("meditation", "Health/Fitness"),
    ("bank", "Finance"), ("invest", "Finance"), ("budget", "Finance"), ("crypto", "Finance"), ("wallet", "Finance"),
    ("shop", "Shopping/E-commerce"), ("store", "Shopping/E-commerce"), ("coupon", "Shopping/E-commerce"),
    ("learn", "Education"), ("study", "Education"), ("school", "Education"),
    ("travel", "Travel"), ("flight", "Travel"), ("hotel", "Travel"),
    ("maps", "Navigation"), ("taxi", "Travel"), ("ride", "Travel"),
    ("news", "News"), ("weather", "Weather"),
    ("stream", "Entertainment"), ("music", "Music"), ("song", "Music"), ("podcast", "Music"),
    ("task", "Productivity"), ("todo", "Productivity"), ("note", "Productivity")
]

def infer_niche(primary_genre, description):
    if primary_genre and primary_genre in NICHE_RULES:
        return NICHE_RULES[primary_genre]
    if description:
        desc = description.lower()
        for kw, niche in KEYWORD_NICHES:
            if kw in desc:
                return niche
    return primary_genre or "Other"
