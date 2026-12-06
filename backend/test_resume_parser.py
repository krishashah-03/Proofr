
from pprint import pprint

from app.services.resume_parser import parse_resume

RESUME_PATH = "data/sample_resume.pdf"

try:
    profile = parse_resume(RESUME_PATH)

    print("\n========== EXTRACTED PROFILE ==========\n")

    for category in ["schools", "companies", "skills", "interests"]:
        print(f"\n{category.upper()}:")
        pprint(profile[category])

    print("\nResume text extracted successfully!")

except Exception as exc:
    print(f"Error: {exc}")
