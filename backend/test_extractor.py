
from app.services.extractor import extract_profile

sample_text = """
Software Engineer Intern at Crest Data Systems.

Information Technology student at
L.D. College of Engineering.

Experienced in Python, JavaScript, React,
Node.js, FastAPI, PostgreSQL and Docker.

Interested in Artificial Intelligence,
Cybersecurity and Backend Development.
"""

result = extract_profile(sample_text)

for category, values in result.items():
    print(f"\n{category.upper()}:")
    for value in values:
        print("-", value)
