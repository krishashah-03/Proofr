"""
Shared extractor: turns free text (a CV or a founder bio) into
schools / companies / skills / interests.

Design notes (worth a line in the methodology doc):
- Vocabulary + aliases, not an LLM: fast, free, explainable, deterministic.
- Aliases map to one canonical name ("LDCE" -> "L.D. College of Engineering").
- Short or ambiguous terms (C, Go, AI, MIT, Intel...) are matched
  case-sensitively so "go to market" or "threat intel" don't count.
- For a CV, companies come ONLY from experience-section role headers
  (the line next to a date range). A tool you used (Datadog), an award
  sponsor (BNY) or a URL (linkedin.com) is never treated as an employer,
  so no email can claim "we both worked at X" falsely.
"""

import re
from typing import Dict, List, Tuple

# =====================================================
# VOCABULARIES: canonical name -> aliases
# =====================================================

SCHOOLS: Dict[str, List[str]] = {
    "L.D. College of Engineering": ["L.D. College of Engineering", "LD College of Engineering", "LDCE"],
    "IIT Bombay": ["IIT Bombay", "IIT-Bombay", "IITB", "Indian Institute of Technology Bombay"],
    "IIT Delhi": ["IIT Delhi", "IIT-Delhi", "IITD", "Indian Institute of Technology Delhi"],
    "IIT Madras": ["IIT Madras", "IIT-Madras", "IITM", "Indian Institute of Technology Madras"],
    "IIT Kanpur": ["IIT Kanpur", "IIT-Kanpur", "IITK", "Indian Institute of Technology Kanpur"],
    "IIT Kharagpur": ["IIT Kharagpur", "IIT-Kharagpur", "IIT KGP", "IITKGP"],
    "IIT Roorkee": ["IIT Roorkee", "IIT-Roorkee"],
    "IIT Guwahati": ["IIT Guwahati", "IIT-Guwahati"],
    "IIT Gandhinagar": ["IIT Gandhinagar", "IITGN"],
    "IIT Hyderabad": ["IIT Hyderabad", "IITH"],
    "IIT BHU": ["IIT BHU", "IIT (BHU)", "IIT Varanasi"],
    "IIIT Hyderabad": ["IIIT Hyderabad", "IIIT-H", "IIITH"],
    "IIIT Delhi": ["IIIT Delhi", "IIIT-D"],
    "IIIT Bangalore": ["IIIT Bangalore", "IIIT-B", "IIITB"],
    "NIT Trichy": ["NIT Trichy", "NIT Tiruchirappalli"],
    "NIT Surat": ["NIT Surat", "SVNIT"],
    "NIT Warangal": ["NIT Warangal"],
    "NIT Karnataka": ["NIT Karnataka", "NITK", "NIT Surathkal"],
    "BITS Pilani": ["BITS Pilani", "BITS-Pilani", "Birla Institute of Technology and Science"],
    "DAIICT": ["DAIICT", "DA-IICT", "Dhirubhai Ambani Institute"],
    "Nirma University": ["Nirma University", "Nirma Institute of Technology"],
    "Gujarat University": ["Gujarat University"],
    "Gujarat Technological University": ["Gujarat Technological University", "GTU"],
    "CEPT University": ["CEPT University"],
    "Delhi Technological University": ["Delhi Technological University", "DTU", "Delhi College of Engineering"],
    "VIT": ["VIT Vellore", "Vellore Institute of Technology"],
    "IIM Ahmedabad": ["IIM Ahmedabad", "IIM-A", "IIMA"],
    "IIM Bangalore": ["IIM Bangalore", "IIM-B", "IIMB"],
    "IIM Calcutta": ["IIM Calcutta", "IIM-C"],
    "ISB": ["Indian School of Business", "ISB Hyderabad"],
    "Princeton University": ["Princeton University", "Princeton"],
    "Stanford University": ["Stanford University", "Stanford"],
    "MIT": ["Massachusetts Institute of Technology", "MIT"],
    "Harvard University": ["Harvard University", "Harvard"],
    "UC Berkeley": ["UC Berkeley", "University of California, Berkeley", "Berkeley"],
    "Carnegie Mellon University": ["Carnegie Mellon University", "Carnegie Mellon", "CMU"],
    "University of Oxford": ["University of Oxford", "Oxford University"],
    "University of Cambridge": ["University of Cambridge", "Cambridge University"],
    "University of Waterloo": ["University of Waterloo"],
    "University of Toronto": ["University of Toronto"],
    "Wharton": ["Wharton", "University of Pennsylvania", "UPenn"],
    "Columbia University": ["Columbia University"],
}

COMPANIES: Dict[str, List[str]] = {
    name: [name] for name in [
        "Google", "Microsoft", "Amazon", "Apple", "Meta", "Facebook", "Netflix",
        "Adobe", "Salesforce", "Oracle", "IBM", "Intel", "Nvidia", "Tesla", "Uber",
        "Airbnb", "LinkedIn", "Flipkart", "Razorpay", "Groww", "Zerodha", "Swiggy",
        "Zomato", "PhonePe", "Paytm", "Ola", "CRED", "Meesho", "Myntra", "Freshworks",
        "Zoho", "InMobi", "Dream11", "Unacademy", "BYJU'S", "Crest Data Systems",
        "TCS", "Infosys", "Wipro", "Accenture", "Deloitte", "McKinsey", "BCG",
        "Bain", "Goldman Sachs", "BNY", "Morgan Stanley", "J.P. Morgan", "Atlassian",
        "Datadog", "OpenAI", "DeepMind", "Samsung", "Qualcomm", "Cisco", "VMware",
        "HackerRank", "Deep Industries",
    ]
}
COMPANIES["Facebook"] = ["Facebook"]
COMPANIES["J.P. Morgan"] += ["JP Morgan", "JPMorgan"]
COMPANIES["TCS"] += ["Tata Consultancy Services"]

SKILLS: Dict[str, List[str]] = {
    "Python": ["Python"], "Java": ["Java"], "JavaScript": ["JavaScript", "JS"],
    "TypeScript": ["TypeScript"], "C": ["C"], "C++": ["C++"], "C#": ["C#"],
    "Go": ["Golang", "Go"], "Rust": ["Rust"], "Kotlin": ["Kotlin"], "Swift": ["Swift"],
    "SQL": ["SQL"], "HTML": ["HTML"], "CSS": ["CSS"],
    "React": ["React", "ReactJS", "React.js"], "React Native": ["React Native"],
    "Node.js": ["Node.js", "NodeJS", "Node"], "Express.js": ["Express.js", "Express"],
    "FastAPI": ["FastAPI"], "Flask": ["Flask"], "Django": ["Django"],
    "Spring Boot": ["Spring Boot", "Spring"], "Next.js": ["Next.js", "NextJS"],
    "Tailwind CSS": ["Tailwind CSS", "Tailwind"], "REST APIs": ["REST APIs", "REST API", "REST"],
    "GraphQL": ["GraphQL"], "MongoDB": ["MongoDB"], "PostgreSQL": ["PostgreSQL", "Postgres"],
    "MySQL": ["MySQL"], "SQLite": ["SQLite"], "Redis": ["Redis"], "Firebase": ["Firebase"],
    "Supabase": ["Supabase"], "Docker": ["Docker"], "Kubernetes": ["Kubernetes", "K8s"],
    "Terraform": ["Terraform"], "Git": ["Git"], "Linux": ["Linux"], "CI/CD": ["CI/CD"],
    "Kafka": ["Kafka"], "AWS": ["AWS", "Amazon Web Services"], "Azure": ["Azure"],
    "Google Cloud": ["Google Cloud", "GCP"], "Machine Learning": ["Machine Learning", "ML"],
    "Deep Learning": ["Deep Learning"], "Computer Vision": ["Computer Vision"],
    "NLP": ["NLP", "Natural Language Processing"], "LLMs": ["LLM", "LLMs", "Large Language Models"],
    "RAG": ["RAG"], "LangChain": ["LangChain"], "LangGraph": ["LangGraph"],
    "AI Agents": ["AI Agents", "AI agent", "agentic"], "TensorFlow": ["TensorFlow"],
    "PyTorch": ["PyTorch"], "Scikit-learn": ["Scikit-learn", "sklearn"], "Pandas": ["Pandas"],
    "NumPy": ["NumPy"], "Selenium": ["Selenium"], "Datadog": ["Datadog"], "Splunk": ["Splunk"],
    "SIEM": ["SIEM"], "Data Structures": ["Data Structures"], "Algorithms": ["Algorithms"],
    "Microservices": ["Microservices"], "Blockchain": ["Blockchain"], "Solidity": ["Solidity"],
    "Android": ["Android"], "iOS": ["iOS"], "Flutter": ["Flutter"],
}

INTERESTS: Dict[str, List[str]] = {
    "Artificial Intelligence": ["Artificial Intelligence", "AI", "AI-driven", "AI-powered",
                                "generative ai", "artificial-intelligence", "ai-assistant",
                                "LLM", "LLMs", "AI Agents", "machine learning"],
    "Cybersecurity": ["Cybersecurity", "Cyber Security", "Information Security", "SIEM",
                      "threat intelligence", "security"],
    "Cloud & DevOps": ["Cloud Computing", "DevOps", "Kubernetes", "infrastructure"],
    "Fintech": ["Fintech", "payments", "lending", "credit", "insurance", "banking", "finance"],
    "Healthcare": ["Healthcare", "health-tech", "healthtech", "digital-health", "medical"],
    "Edtech": ["Edtech", "Education", "elearning", "e-learning", "edtech"],
    "B2B SaaS": ["SaaS", "B2B", "Enterprise Software", "enterprise"],
    "Developer Tools": ["Developer Tools", "developer-tools", "devtools", "api", "open source", "open-source"],
    "Data & Analytics": ["Data Science", "Data Engineering", "data pipelines", "analytics", "data-science"],
    "Automation": ["Automation", "automating", "workflow automation", "no-code"],
    "HR & Career Tech": ["HR Tech", "hr-tech", "recruiting", "hiring", "Career Tech", "human-resources"],
    "E-commerce": ["E-commerce", "ecommerce", "marketplace", "retail"],
    "Supply Chain & Logistics": ["supply-chain", "logistics", "warehouse"],
    "Climate": ["climate", "electric-vehicles", "sustainability"],
}

# Matched case-sensitively: short, or also common English words.
CASE_SENSITIVE = {
    "C", "Go", "JS", "ML", "AI", "RAG", "REST", "Node", "Express", "Spring", "Swift",
    "Rust", "MIT", "CMU", "ISB", "DTU", "VIT", "Meta", "Apple", "Intel", "Oracle",
    "Amazon", "Ola", "CRED", "Bain", "BCG", "TCS", "BNY", "AWS", "GCP", "NLP",
    "Princeton", "Stanford", "Harvard", "Berkeley", "Wharton", "SIEM", "Datadog",
}

# =====================================================
# MATCHING
# =====================================================

def normalize_text(text: str) -> str:
    text = text.replace("&", " and ")
    text = re.sub(r"[\r\n\t]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _pattern(alias: str) -> re.Pattern:
    body = re.escape(alias)
    # "C" must not be the start of "C++" or "C#".
    tail = r"(?![\w+#])" if alias == "C" else r"(?!\w)"
    flags = 0 if alias in CASE_SENSITIVE else re.IGNORECASE
    return re.compile(r"(?<![\w.])" + body + tail, flags)


_CACHE: Dict[str, re.Pattern] = {}


def _compiled(alias: str) -> re.Pattern:
    if alias not in _CACHE:
        _CACHE[alias] = _pattern(alias)
    return _CACHE[alias]


def extract_entities(text: str, vocabulary: Dict[str, List[str]]) -> List[str]:
    """Return canonical names whose alias appears in the text."""
    if not text:
        return []
    norm = normalize_text(text)
    found = set()
    for canonical, aliases in vocabulary.items():
        if any(_compiled(a).search(norm) for a in aliases):
            found.add(canonical)
    return sorted(found, key=str.lower)


def extract_profile(text: str) -> Dict[str, List[str]]:
    """Generic extraction - used for founder bios and company text."""
    if not text or not text.strip():
        return {"schools": [], "companies": [], "skills": [], "interests": []}
    # Tags arrive as "developer-tools; saas" - make them readable.
    readable = text.replace(";", ",")
    return {
        "schools": extract_entities(readable, SCHOOLS),
        "companies": extract_entities(readable, COMPANIES),
        "skills": extract_entities(readable, SKILLS),
        "interests": extract_entities(readable.replace("-", " ") + " " + readable, INTERESTS),
    }


# =====================================================
# CV-SPECIFIC: section-aware extraction
# =====================================================

SECTION_HEADINGS = {
    "education": ["education", "academics", "academic background"],
    "experience": ["experience", "professional experience", "work experience",
                   "employment", "internships", "work history"],
    "projects": ["projects", "personal projects", "open source contributions", "open source"],
    "skills": ["skills", "technical skills", "tech stack"],
    "other": ["summary", "about", "awards", "awards, honors & leadership", "achievements",
              "certifications", "leadership", "publications", "interests"],
}

MONTHS = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
DATE_RANGE = re.compile(
    rf"({MONTHS}\s*)?\d{{4}}\s*[-–—to]+\s*(({MONTHS}\s*)?\d{{4}}|present|current|now)",
    re.IGNORECASE,
)


def split_sections(text: str) -> Dict[str, str]:
    lookup = {h: sec for sec, heads in SECTION_HEADINGS.items() for h in heads}
    sections: Dict[str, List[str]] = {"header": []}
    current = "header"
    for raw in text.splitlines():
        line = raw.strip()
        key = line.lower().rstrip(":")
        if key in lookup and len(line) < 40:
            current = lookup[key]
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return {k: "\n".join(v) for k, v in sections.items()}


ROLE_WORDS = re.compile(
    r"\b(intern|internship|engineer|engineering|developer|analyst|manager|lead|designer|"
    r"consultant|scientist|associate|founder|co-founder|trainee|architect|sde|sre|"
    r"programmer|specialist|administrator|researcher|assistant|officer|executive|"
    r"head|director|member|volunteer|freelance|contract|subject matter expert|sme)\b",
    re.IGNORECASE,
)
DEGREE_WORDS = re.compile(
    r"\b(b\.?\s?e|b\.?\s?tech|m\.?\s?tech|b\.?\s?sc|m\.?\s?sc|bca|mca|mba|ph\.?d|"
    r"bachelor|master|diploma|degree|hsc|ssc|class xii|class x|cgpa|gpa|"
    r"computer engineering|information technology|computer science)\b",
    re.IGNORECASE,
)
SPLIT_ON = re.compile(r"\s*(?:\||·|•|—|–| - | at | @ |,)\s*")
ORG_HINTS = re.compile(
    r"\b(technologies|technology|systems|solutions|labs|limited|ltd|pvt|inc|llc|corp|"
    r"company|software|services|university|college|institute|school|academy)\b",
    re.IGNORECASE,
)


def pick_org(text: str, avoid: re.Pattern) -> str:
    """'Backend Engineering Intern | ByteBridge Technologies' -> 'ByteBridge Technologies'.

    Split a header on common separators and keep the part that looks like an
    organisation rather than a role or a degree.
    """
    parts = [p.strip(" |,-") for p in SPLIT_ON.split(text) if p and p.strip(" |,-")]
    if len(parts) <= 1:
        return text.strip()
    orgs = [p for p in parts if ORG_HINTS.search(p) and not avoid.search(p)]
    if orgs:
        return orgs[0]
    clean = [p for p in parts if not avoid.search(p)]
    return clean[0] if clean else parts[-1]


def role_headers(section_text: str, avoid: re.Pattern = ROLE_WORDS) -> List[str]:
    """Organisation names = text next to a date range.

    Handles both layouts:
      'Crest Data Systems  January 2026 - May 2026'   (same line)
      'Crest Data Systems' / 'January 2026 - May 2026' (date on next line)
    and strips a role or degree from the same line:
      'Backend Engineering Intern | ByteBridge Technologies' -> 'ByteBridge Technologies'
    """
    lines = [l.strip() for l in section_text.splitlines() if l.strip()]
    names: List[str] = []
    for i, line in enumerate(lines):
        m = DATE_RANGE.search(line)
        if not m or line.startswith(("•", "-", "*")):
            continue
        before = line[: m.start()].strip(" |,–-")
        if before:
            name = before
        else:
            prev = lines[i - 1] if i > 0 else ""
            name = "" if prev.startswith(("•", "-", "*")) else prev
        name = re.sub(r"\s{2,}.*$", "", name).strip()
        name = pick_org(name, avoid)
        # 'Acme Corp' / 'Data Analyst  Jan 2022 - Dec 2023': the line with the
        # date holds only the role, so the organisation is the line above.
        if avoid.search(name) and not ORG_HINTS.search(name) and i > 0:
            prev = lines[i - 1]
            if not prev.startswith(("•", "-", "*")) and not DATE_RANGE.search(prev):
                name = pick_org(prev, avoid)
        if 2 < len(name) < 80 and name not in names:
            names.append(name)
    return names


def _dedupe(items: List[str]) -> List[str]:
    seen, out = set(), []
    for x in items:
        k = x.casefold()
        if k not in seen:
            seen.add(k)
            out.append(x)
    return out


def extract_resume_profile(text: str) -> Dict[str, List[str]]:
    """CV extraction: employers and schools only from the right sections."""
    sections = split_sections(text)
    education = sections.get("education", "")
    experience = sections.get("experience", "")

    schools = extract_entities(education, SCHOOLS) or role_headers(education, DEGREE_WORDS)
    companies = role_headers(experience)
    # Map employer headers to canonical names when we know them
    # ("Deep Industries Limited" -> "Deep Industries").
    canon = []
    for c in companies:
        known = extract_entities(c, COMPANIES)
        canon.append(known[0] if known else c)

    return {
        "schools": _dedupe(schools),
        "companies": _dedupe(canon),
        "skills": extract_entities(text, SKILLS),
        "interests": extract_entities(text, INTERESTS),
    }


def extract_contact(text: str) -> Tuple[str, str]:
    """Best-effort name (first non-empty line) and email from a CV."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    name = lines[0] if lines and len(lines[0]) < 60 and "@" not in lines[0] else ""
    m = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text)
    return name, (m.group(0) if m else "")