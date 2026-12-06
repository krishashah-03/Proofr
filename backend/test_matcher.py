
import json
from pprint import pprint

from app.services.matcher import match_founders


user_profile = {
    "schools": [
        "L.D. College of Engineering"
    ],

    "companies": [
        "Crest Data Systems"
    ],

    "skills": [
        "Python",
        "JavaScript",
        "React",
        "Node.js",
        "FastAPI",
        "PostgreSQL",
        "Docker"
    ],

    "interests": [
        "Artificial Intelligence",
        "Cybersecurity",
        "Backend Development"
    ]
}


results = match_founders(
    user_profile=user_profile,
    top_k=10
)

print("\n========== TOP FOUNDER MATCHES ==========\n")

for index, result in enumerate(results, start=1):

    print(f"\n{index}. {result['founder_name']}")
    print(f"Company: {result['company_name']}")
    print(f"Industry: {result['company_industry']}")
    print(f"Match Score: {result['score']}%")

    print("\nScore Breakdown:")
    pprint(result["scores"])

    print("\nWhy this match?")
    for reason in result["reasons"]:
        print("-", reason["message"])
