
from app.services.drafter import generate_email


sample_profile = {
    "skills": ["Python", "JavaScript", "FastAPI", "React"],
    "interests": ["AI", "Cybersecurity", "Backend Development"],
    "companies": ["Crest Data Systems"],
    "schools": ["L.D. College of Engineering"],
}

sample_match = {
    "founder_name": "Satyam Baranwal",
    "founder_title": "Co-founder",
    "company_name": "Codingal",
    "company_industry": "Education",
    "reasons": [
        {
            "type": "skills",
            "message": "Your technical skills overlap with the startup's requirements: javascript, python"
        }
    ],
}

email = generate_email(
    sample_profile,
    sample_match,
    use_llm=False
)

print("\n========== GENERATED EMAIL ==========")
print("Subject:", email["subject"])
print("\n", email["body"])
print("\nGeneration method:", email["generation_method"])
