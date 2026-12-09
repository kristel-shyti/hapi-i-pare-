from typing import List, Optional, Dict, Any
from collections import Counter
import hashlib
import math
import os
import re
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import uvicorn

app = FastAPI(
    title="Hapi i parë — AI Student Career & Opportunity Portal",
    description="Bilingual (SQ/EN) career guidance portal with Email+Password login, 3-step profile wizard, and formal Genie Career Advisor.",
    version="5.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory user store for email+password accounts & saved profiles
USERS_DB: Dict[str, Dict[str, Any]] = {}


# ==============================================================================
# 1. DATA MODELS & CURATED ALBANIAN OPPORTUNITIES DATASET
# ==============================================================================
class AuthRequest(BaseModel):
    name: str = ""
    email: str
    password: str


class StudentProfileRequest(BaseModel):
    name: str = ""
    email: str = ""
    university: str = "AATT University"
    field: str = "Computing & Information Technologies"
    year: int = 1
    city: str = "Tirana"
    skills: str = ""
    problem: str = ""
    topics: List[str] = ["Cloud & Networks", "AI & Data", "Fintech"]
    hobbies: List[str] = ["Hackathons", "Photography", "Robotics"]


class ChatRequest(BaseModel):
    message: str
    lang: str = "sq"
    profile: StudentProfileRequest


CAREERS_DB = [
    {
        "id": "opp-bkt",
        "topic": "Fintech",
        "field": "Economics & Fintech",
        "category": "internship",
        "titleEn": "Digital Banking & Fintech Innovation Intern",
        "titleSq": "Praktikant i Inovacionit Digjital & Fintech",
        "orgEn": "Banka Kombëtare Tregtare (BKT)",
        "orgSq": "Banka Kombëtare Tregtare (BKT)",
        "city": "Tirana",
        "mode": "Hybrid",
        "payAll": 55000,
        "payLabelEn": "55,000 ALL / month",
        "payLabelSq": "55,000 ALL / muaj",
        "daysLeft": 8,
        "imageUrl": "https://images.unsplash.com/photo-1556761175-5973dc0f32e7?auto=format&fit=crop&w=900&q=80",
        "workplaceEn": "BKT Digital Innovation Floor • Tirana",
        "workplaceSq": "Kati i Inovacionit Digjital BKT • Tiranë",
        "descEn": "Support the design of mobile banking features and instant payment workflows for university students in Albania.",
        "descSq": "Ndihmo në projektimin e veçorive të reja të mobile banking dhe pagesave të shpejta për të rinjtë në Shqipëri.",
        "course": "Wharton FinTech Foundations (Coursera Free Audit)",
        "bulletsEn": [
            "55,000 ALL monthly stipend with structured mentorship",
            "Collaborate directly with product managers and UX teams",
            "Open to Economics, Fintech, and Computing students",
        ],
        "bulletsSq": [
            "Pagesë mujore 55,000 ALL me mentorim të strukturuar",
            "Bashkëpunim direkt me menaxherë produkti & UX",
            "Hapur për studentë të Ekonomisë, Fintech dhe Kompjuterikës",
        ],
    },
    {
        "id": "opp-ux",
        "topic": "UI/UX Design",
        "field": "UI/UX Design & Media",
        "category": "internship",
        "titleEn": "UI/UX Mobile App & Product Design Intern",
        "titleSq": "Praktikant Dizajni UI/UX & Produkti Digjital",
        "orgEn": "Baboon Delivery & Tech",
        "orgSq": "Baboon Delivery & Tech",
        "city": "Tirana",
        "mode": "Hybrid",
        "payAll": 50000,
        "payLabelEn": "50,000 ALL / month",
        "payLabelSq": "50,000 ALL / muaj",
        "daysLeft": 14,
        "imageUrl": "https://images.unsplash.com/photo-1561070791-2526d30994b5?auto=format&fit=crop&w=900&q=80",
        "workplaceEn": "Creative Design Studio • Tirana",
        "workplaceSq": "Studio Kreative e Dizajnit • Tiranë",
        "descEn": "Design accessible mobile interfaces and interactive prototypes for a nationwide consumer platform.",
        "descSq": "Dizajno ndërfaqe moderne dhe prototipe interaktive për platformën kryesore digjitale në Shqipëri.",
        "course": "Google UX Design Certificate (Free Audit)",
        "bulletsEn": [
            "50,000 ALL monthly paid internship in Tirana",
            "Build production Figma component libraries",
            "Suitable for Design, Media, and Front-End students",
        ],
        "bulletsSq": [
            "Praktikë e paguar 50,000 ALL / muaj në Tiranë",
            "Ndërto sisteme reale dizajni në Figma",
            "Ideale për studentët e Dizajnit, Medias dhe Front-End",
        ],
    },
    {
        "id": "opp-cloud",
        "topic": "Cloud & Networks",
        "field": "Computing & Information Technologies",
        "category": "internship",
        "titleEn": "Cloud Infrastructure & IT Systems Intern",
        "titleSq": "Praktikant i Infrastrukturës Cloud & Sistemeve IT",
        "orgEn": "One Albania Tech & Cloud Center",
        "orgSq": "Qendra Teknologjike & Cloud One Albania",
        "city": "Tirana",
        "mode": "Hybrid",
        "payAll": 68000,
        "payLabelEn": "68,000 ALL / month",
        "payLabelSq": "68,000 ALL / muaj",
        "daysLeft": 4,
        "imageUrl": "https://images.unsplash.com/photo-1558494949-ef010cbdcc31?auto=format&fit=crop&w=900&q=80",
        "workplaceEn": "Cloud & Server Lab • Tirana",
        "workplaceSq": "Laboratori Cloud & Serverëve • Tiranë",
        "descEn": "Administer Linux cloud instances, containerized services, and automated network monitoring.",
        "descSq": "Menaxho serverë cloud, sisteme Linux dhe rrjete të automatizuara në qendrën kryesore teknologjike.",
        "course": "AWS Cloud Practitioner Essentials (Free)",
        "bulletsEn": [
            "68,000 ALL monthly stipend plus certification vouchers",
            "Hybrid schedule adapted to university lecture hours",
            "Direct supervision from senior infrastructure engineers",
        ],
        "bulletsSq": [
            "Pagesë mujore 68,000 ALL + kuponë certifikimi Cisco/AWS",
            "Orar hibrid i përshtatur me orarin e leksioneve",
            "Mentorim direkt nga inxhinierë senior të infrastrukturës",
        ],
    },
    {
        "id": "opp-swe",
        "topic": "Web & App Dev",
        "field": "Computer Science & AI",
        "category": "internship",
        "titleEn": "AI & React Software Engineering Intern",
        "titleSq": "Praktikant Inxhinier AI & React",
        "orgEn": "Lufthansa Industry Solutions Albania",
        "orgSq": "Lufthansa Industry Solutions Shqipëri",
        "city": "Tirana",
        "mode": "Hybrid",
        "payAll": 65000,
        "payLabelEn": "65,000 ALL / month",
        "payLabelSq": "65,000 ALL / muaj",
        "daysLeft": 5,
        "imageUrl": "https://images.unsplash.com/photo-1497366216548-37526070297c?auto=format&fit=crop&w=900&q=80",
        "workplaceEn": "Agile Software Studio • Tirana",
        "workplaceSq": "Studio Agile e Softuerit • Tiranë",
        "descEn": "Develop full-stack web dashboards using React, Python APIs, and applied machine learning tools.",
        "descSq": "Ndërto panele web duke përdorur React, Python dhe mjete AI krah ekipeve europiane.",
        "course": "CS50's Web Programming (Harvard Free)",
        "bulletsEn": [
            "65,000 ALL monthly stipend in an international engineering team",
            "Flexible part-time or full-time sprint track",
            "Clear pathway to a junior software developer role",
        ],
        "bulletsSq": [
            "Pagesë mujore 65,000 ALL në ekip ndërkombëtar",
            "Orar fleksibël i përshtatshëm me universitetin",
            "Mundësi punësimi si zhvillues junior pas praktikës",
        ],
    },
    {
        "id": "opp-vodafone",
        "topic": "AI & Data",
        "field": "Computer Science & AI",
        "category": "scholarship",
        "titleEn": "Digital Excellence & STEM Merit Scholarship",
        "titleSq": "Bursa e Ekselencës Digjitale & STEM",
        "orgEn": "Vodafone Albania Foundation",
        "orgSq": "Fondacioni Vodafone Albania",
        "city": "Remote",
        "mode": "Remote",
        "payAll": 180000,
        "payLabelEn": "180,000 ALL Grant",
        "payLabelSq": "180,000 ALL Bursë",
        "daysLeft": 11,
        "imageUrl": "https://images.unsplash.com/photo-1522202176988-66273c2fd55f?auto=format&fit=crop&w=900&q=80",
        "workplaceEn": "Vodafone Digital Campus • Online",
        "workplaceSq": "Kampusi Digjital Vodafone • Online",
        "descEn": "Merit-based academic scholarship supporting university students in technology, data, and digital innovation.",
        "descSq": "Bursë merite akademike që mbështet studentët në teknologji, të dhëna dhe inovacion digjital në Shqipëri.",
        "course": "Google Data Analytics Foundations (Free Audit)",
        "bulletsEn": [
            "180,000 ALL direct academic grant",
            "Individual mentoring with technology directors",
            "Online application open across all Albanian universities",
        ],
        "bulletsSq": [
            "180,000 ALL grant i drejtpërdrejtë akademik",
            "Mentorim individual me drejtuesit e teknologjisë",
            "Aplikim online për të gjitha universitetet",
        ],
    },
    {
        "id": "opp-piramida",
        "topic": "Startups",
        "field": "Business Administration",
        "category": "competition",
        "titleEn": "Piramida Youth AI & Startup Innovation Challenge",
        "titleSq": "Konkursi Rinor i AI & Startup-eve te Piramida",
        "orgEn": "EU4Innovation & Bashkia Tiranë",
        "orgSq": "EU4Innovation & Bashkia Tiranë",
        "city": "Tirana",
        "mode": "Onsite",
        "payAll": 300000,
        "payLabelEn": "300,000 ALL 1st Prize",
        "payLabelSq": "300,000 ALL Çmimi i Parë",
        "daysLeft": 6,
        "imageUrl": "https://images.unsplash.com/photo-1504384308090-c894fdcc538d?auto=format&fit=crop&w=900&q=80",
        "workplaceEn": "Piramida Innovation Arena • Tirana",
        "workplaceSq": "Arena e Inovacionit Piramida • Tiranë",
        "descEn": "48-hour student prototype competition at Piramida Tirana with jury evaluation and equity-free awards.",
        "descSq": "Konkurs 48-orësh prototipesh studentore te Piramida e Tiranës me juri profesionale.",
        "course": "Y Combinator Startup School (Free)",
        "bulletsEn": [
            "300,000 ALL first prize plus workspace access at Piramida",
            "Structured feedback from European startup mentors",
            "Open to multidisciplinary student teams",
        ],
        "bulletsSq": [
            "300,000 ALL çmimi i parë + hapësirë pune te Piramida",
            "Këshillim i strukturuar nga mentorë europianë",
            "Hapur për ekipe studentore ndërdisiplinore",
        ],
    },
    {
        "id": "opp-photo",
        "topic": "Photography & Video",
        "field": "Photography & Film Production",
        "category": "internship",
        "titleEn": "Editorial & Commercial Photography Intern",
        "titleSq": "Praktikant i Fotografisë Editoriale & Komerciale",
        "orgEn": "Riviera & Tirana Visual Studio",
        "orgSq": "Studio Vizuale Tirana & Riviera",
        "city": "Tirana",
        "mode": "Hybrid",
        "payAll": 52000,
        "payLabelEn": "52,000 ALL / month",
        "payLabelSq": "52,000 ALL / muaj",
        "daysLeft": 9,
        "imageUrl": "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?auto=format&fit=crop&w=900&q=80",
        "workplaceEn": "Visual Production Loft • Tirana",
        "workplaceSq": "Studio e Prodhimit Vizual • Tiranë",
        "descEn": "Produce editorial photography, product visuals, and short-form cultural stories across Albania.",
        "descSq": "Realizo fotografi editoriale, materiale vizuale dhe dokumentim kulturor në Shqipëri.",
        "course": "Stanford CS178 Digital Photography Lectures (Free)",
        "bulletsEn": [
            "52,000 ALL monthly stipend with covered field travel",
            "Access to studio lighting and professional lenses",
            "Ideal for Photography, Media, and Design students",
        ],
        "bulletsSq": [
            "Pagesë mujore 52,000 ALL me shpenzime udhëtimi të mbuluara",
            "Akses në ndriçim studioje dhe lente profesionale",
            "Ideale për studentët e Fotografisë, Medias dhe Dizajnit",
        ],
    },
    {
        "id": "opp-cyber",
        "topic": "Cybersecurity",
        "field": "Cybersecurity & Networks",
        "category": "competition",
        "titleEn": "Balkan Cyber Defense CTF Championship",
        "titleSq": "Kampionati Ballkanik i Sigurisë Kibernetike CTF",
        "orgEn": "AKCESK & Regional Cyber Academy",
        "orgSq": "AKCESK & Akademia Rajonale Kibernetike",
        "city": "Remote",
        "mode": "Remote",
        "payAll": 250000,
        "payLabelEn": "250,000 ALL Prize Pool",
        "payLabelSq": "250,000 ALL Fondi i Çmimeve",
        "daysLeft": 7,
        "imageUrl": "https://images.unsplash.com/photo-1550751827-4bd374c3f58b?auto=format&fit=crop&w=900&q=80",
        "workplaceEn": "Cloud Cyber Range • Online",
        "workplaceSq": "Poligoni Kibernetik • Online",
        "descEn": "Solve web security, cryptography, and network defense challenges in an official university competition.",
        "descSq": "Zgjidh sfida të sigurisë web, kriptografisë dhe mbrojtjes së rrjetit në një konkurs zyrtar universitar.",
        "course": "TryHackMe Pre-Security Learning Path (Free Tier)",
        "bulletsEn": [
            "250,000 ALL prize pool plus certification vouchers",
            "100% online participation from any city in Albania",
            "Separate brackets for first-year and advanced students",
        ],
        "bulletsSq": [
            "250,000 ALL fond çmimesh + kuponë certifikimi",
            "Pjesëmarrje 100% online nga çdo qytet i Shqipërisë",
            "Kategori të veçanta për fillestarë dhe të avancuar",
        ],
    },
]


# ==============================================================================
# 2. AUTHENTICATION, MATCHING & FORMAL GENIE ADVISOR ENDPOINTS
# ==============================================================================
def _hash_pw(pw: str) -> str:
    return hashlib.sha256(f"hapi_formal_salt_{pw}".encode()).hexdigest()


def score_opportunity(profile: StudentProfileRequest, opp: Dict[str, Any]) -> Dict[str, Any]:
    score = 49
    reasons_en: List[str] = []
    reasons_sq: List[str] = []

    selected_topics = {x.lower() for x in profile.topics}
    selected_hobbies = {x.lower() for x in profile.hobbies}

    if opp["field"].lower() == profile.field.lower():
        score += 24
        reasons_en.append(f"Matches {profile.field}")
        reasons_sq.append(f"Përputhet me {profile.field}")
    elif opp["topic"].lower() in selected_topics:
        score += 20
        reasons_en.append(f"Matches {opp['topic']}")
        reasons_sq.append(f"Përputhet me {opp['topic']}")

    if opp["topic"].lower() in selected_topics and opp["field"].lower() == profile.field.lower():
        score += 6

    if "photography" in selected_hobbies and opp["id"] == "opp-photo":
        score += 18
        reasons_en.append("Matches Photography")
        reasons_sq.append("Përputhet me Photography")

    if opp["city"].lower() == profile.city.lower() or opp["mode"] in {"Hybrid", "Remote"}:
        score += 6
        reasons_en.append(f"{opp['city']} ({opp['mode']})")
        reasons_sq.append(f"{opp['city']} ({opp['mode']})")

    return {
        **opp,
        "score": min(98, score),
        "reasonsEn": reasons_en or [f"{opp['city']} ({opp['mode']})"],
        "reasonsSq": reasons_sq or [f"{opp['city']} ({opp['mode']})"],
    }


@app.post("/api/auth/signup")
def signup(req: AuthRequest):
    email = req.email.strip().lower()
    if "@" not in email or len(req.password) < 6 or not req.name.strip():
        raise HTTPException(status_code=400, detail="Valid name, email, and 6+ char password required.")
    USERS_DB[email] = {
        "name": req.name.strip(),
        "email": email,
        "password_hash": _hash_pw(req.password),
        "profile": None,
    }
    return {"email": email, "name": req.name.strip(), "profile": None}


@app.post("/api/auth/login")
def login(req: AuthRequest):
    email = req.email.strip().lower()
    if "@" not in email or len(req.password) < 6:
        raise HTTPException(status_code=400, detail="Valid email and 6+ char password required.")
    user = USERS_DB.get(email)
    if user:
        if user["password_hash"] != _hash_pw(req.password):
            raise HTTPException(status_code=401, detail="Incorrect password for this account.")
        return {"email": email, "name": user["name"], "profile": user["profile"]}
    name = req.name.strip() or email.split("@")[0]
    USERS_DB[email] = {
        "name": name,
        "email": email,
        "password_hash": _hash_pw(req.password),
        "profile": None,
    }
    return {"email": email, "name": name, "profile": None}


@app.post("/api/match")
def match_opportunities(profile: StudentProfileRequest):
    email = profile.email.strip().lower()
    if email in USERS_DB:
        USERS_DB[email]["profile"] = profile.model_dump()
    ranked = [score_opportunity(profile, opp) for opp in CAREERS_DB]
    ranked.sort(key=lambda x: x["score"], reverse=True)
    return {"matches": ranked}


@app.post("/api/ai/plan")
async def generate_formal_plan(profile: StudentProfileRequest, lang: str = "sq"):
    email = profile.email.strip().lower()
    if email in USERS_DB:
        USERS_DB[email]["profile"] = profile.model_dump()

    ranked = [score_opportunity(profile, opp) for opp in CAREERS_DB]
    ranked.sort(key=lambda x: x["score"], reverse=True)
    top_opp = ranked[0]

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key:
        system_prompt = (
            "You are a polite, formal university career advisor in Albania. Write concisely and clearly with zero slang or filler. "
            "Keep your entire response under 60 words in 3 numbered lines: 1) Best matching opportunity, 2) One concrete CV or application step tailored to their profile, "
            "3) One recommended learning resource. Reply strictly in the requested language (SQ or EN)."
        )
        user_prompt = (
            f"Language: {lang.upper()} | Student: {profile.name} | University: {profile.university} | Year: {profile.year} | City: {profile.city} | "
            f"Field: {profile.field} | Topics: {', '.join(profile.topics)} | Skills: {profile.skills} | Goal: {profile.problem} | "
            f"Top Match: {top_opp['titleEn']} at {top_opp['orgEn']} ({top_opp['payLabelEn']})."
        )
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                res = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}",
                    json={
                        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                        "systemInstruction": {"parts": [{"text": system_prompt}]},
                    },
                )
                if res.status_code == 200:
                    data = res.json()
                    text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                    if text:
                        return {"plan": text, "matches": ranked}
        except Exception:
            pass

    student_name = profile.name or "Student"
    primary_topic = profile.topics[0] if profile.topics else profile.field
    if lang == "sq":
        fallback = (
            f"Përshëndetje {student_name}. Bazuar në profilin tuaj ({profile.field}, Viti {profile.year}, {profile.city}):\n"
            f"1. Përputhja kryesore: {top_opp['titleSq']} pranë {top_opp['orgSq']} ({top_opp['payLabelSq']}).\n"
            f"2. Hapi i rekomanduar: Përgatisni një CV njëfaqëshe duke theksuar njohuritë në {primary_topic}.\n"
            f"3. Burimi akademik: Përfundoni kursin \"{top_opp['course']}\" për të forcuar aplikimin tuaj."
        )
    else:
        fallback = (
            f"Hello {student_name}. Based on your academic profile ({profile.field}, Year {profile.year}, {profile.city}):\n"
            f"1. Primary match: {top_opp['titleEn']} at {top_opp['orgEn']} ({top_opp['payLabelEn']}).\n"
            f"2. Recommended step: Prepare a concise one-page CV highlighting your background in {primary_topic}.\n"
            f"3. Academic resource: Complete \"{top_opp['course']}\" to strengthen your candidacy."
        )
    return {"plan": fallback, "matches": ranked}


@app.post("/api/ai/chat")
async def chat_advisor(req: ChatRequest):
    ranked = [score_opportunity(req.profile, opp) for opp in CAREERS_DB]
    ranked.sort(key=lambda x: x["score"], reverse=True)
    top_opp = ranked[0]
    is_sq = req.lang == "sq"

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key:
        system_prompt = (
            "You are a formal, helpful university career advisor. Answer in maximum 2 clear, polite sentences (under 40 words) with zero slang. "
            "Tailor your advice to the student's profile. Reply strictly in SQ or EN."
        )
        context_header = (
            f"Language: {req.lang.upper()} | Student: {req.profile.name}, {req.profile.field}, Year {req.profile.year}, {req.profile.city}, "
            f"Topics: {', '.join(req.profile.topics)}. Question: {req.message}"
        )
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                res = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}",
                    json={
                        "contents": [{"role": "user", "parts": [{"text": context_header}]}],
                        "systemInstruction": {"parts": [{"text": system_prompt}]},
                    },
                )
                if res.status_code == 200:
                    data = res.json()
                    text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                    if text:
                        return {"reply": text}
        except Exception:
            pass

    lower = req.message.lower()
    if any(k in lower for k in ["remote", "online"]):
        reply = (
            "Aktualisht rekomandojmë Bursën e Ekselencës Digjitale Vodafone (180,000 ALL, Remote) dhe Kampionatin Kibernetik CTF (250,000 ALL, Online)."
            if is_sq
            else "We currently recommend the Vodafone Digital Excellence Scholarship (180,000 ALL, Remote) and the Balkan Cyber Defense CTF (250,000 ALL, Online)."
        )
    elif any(k in lower for k in ["pay", "all", "pages", "stipend", "highest"]):
        reply = (
            "Praktika me pagesën më të lartë mujore është Praktikant i Infrastrukturës Cloud te One Albania (68,000 ALL / muaj)."
            if is_sq
            else "The highest monthly paid internship is the Cloud Infrastructure Intern position at One Albania (68,000 ALL / month)."
        )
    else:
        reply = (
            f"Ju sugjerojmë të aplikoni fillimisht te \"{top_opp['titleSq']}\" ({top_opp['payLabelSq']}) dhe të përfshini projektet tuaja akademike në CV."
            if is_sq
            else f"We recommend applying first to \"{top_opp['titleEn']}\" ({top_opp['payLabelEn']}) and highlighting your relevant coursework on your CV."
        )
    return {"reply": reply}


# ==============================================================================
# 3. FRONTEND REACT APPLICATION (SERVED AT /)
# ==============================================================================
HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="sq">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Hapi i parë — Career Guidance Portal</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script crossorigin src="https://unpkg.com/react@18/umd/react.production.min.js"></script>
  <script crossorigin src="https://unpkg.com/react-dom@18/umd/react-dom.production.min.js"></script>
  <script src="https://unpkg.com/@babel/standalone/babel.min.js"></script>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <style>
    body { font-family: 'Plus Jakarta Sans', sans-serif; margin: 0; }
    @keyframes floatGenie { 0%, 100% { transform: translateY(0px); } 50% { transform: translateY(-6px); } }
    @keyframes fadeSlide { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
    @keyframes driftOrb1 { 0%, 100% { transform: translate(0px, 0px) scale(1); } 50% { transform: translate(45px, 30px) scale(1.12); } }
    @keyframes driftOrb2 { 0%, 100% { transform: translate(0px, 0px) scale(1); } 50% { transform: translate(-40px, -25px) scale(1.15); } }
    .animate-genie { animation: floatGenie 3.2s ease-in-out infinite; }
    .animate-enter { animation: fadeSlide 0.3s ease-out both; }
    .bg-aurora-light {
      background-color: #eef2ff;
      background-image:
        radial-gradient(at 10% 12%, rgba(99, 102, 241, 0.22) 0px, transparent 50%),
        radial-gradient(at 88% 15%, rgba(6, 182, 212, 0.22) 0px, transparent 50%),
        radial-gradient(at 80% 85%, rgba(168, 85, 247, 0.20) 0px, transparent 50%),
        radial-gradient(at 18% 82%, rgba(59, 130, 246, 0.18) 0px, transparent 50%);
    }
    .bg-aurora-dark {
      background-color: #050816;
      background-image:
        radial-gradient(at 12% 14%, rgba(37, 99, 235, 0.28) 0px, transparent 52%),
        radial-gradient(at 88% 18%, rgba(6, 182, 212, 0.22) 0px, transparent 50%),
        radial-gradient(at 78% 84%, rgba(124, 58, 237, 0.26) 0px, transparent 52%),
        radial-gradient(at 16% 85%, rgba(16, 185, 129, 0.14) 0px, transparent 48%);
    }
    .bg-dot-grid {
      background-image: radial-gradient(rgba(99, 102, 241, 0.16) 1px, transparent 1px);
      background-size: 24px 24px;
    }
    .orb-one { animation: driftOrb1 14s ease-in-out infinite; }
    .orb-two { animation: driftOrb2 18s ease-in-out infinite; }
  </style>
</head>
<body>
  <div id="root"></div>

  <script type="text/babel">
    const { useState, useEffect, useMemo, useRef } = React;

    const GenieLogo = ({ size = "md", showWordmark = true, dark = false }) => {
      const iconDim = size === "lg" ? 84 : size === "sm" ? 38 : 46;
      return (
        <div className="inline-flex items-center gap-2.5 select-none">
          <svg width={iconDim} height={iconDim} viewBox="0 0 140 140" fill="none" xmlns="http://www.w3.org/2000/svg" className="shrink-0 drop-shadow-md">
            <defs>
              <linearGradient id="blueGenieSkin" x1="35" y1="20" x2="105" y2="120" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stopColor="#60a5fa" />
                <stop offset="50%" stopColor="#2563eb" />
                <stop offset="100%" stopColor="#1d4ed8" />
              </linearGradient>
              <linearGradient id="goldCuff" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stopColor="#fde047" />
                <stop offset="100%" stopColor="#d97706" />
              </linearGradient>
              <linearGradient id="redSash" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0%" stopColor="#f87171" />
                <stop offset="100%" stopColor="#dc2626" />
              </linearGradient>
            </defs>
            <path d="M66 95C62 110 42 115 44 124C46 132 76 134 96 132C82 130 68 126 70 119C72 112 84 106 82 95H66Z" fill="url(#blueGenieSkin)" />
            <path d="M36 56C44 43 96 43 104 56C112 69 94 92 78 96H62C46 92 28 69 36 56Z" fill="url(#blueGenieSkin)" />
            <path d="M37 57C24 61 15 55 13 48C11 43 18 41 22 45C25 48 31 48 38 46" fill="url(#blueGenieSkin)" />
            <path d="M103 57C116 61 126 53 130 46C133 41 124 39 120 43C117 46 111 47 103 46" fill="url(#blueGenieSkin)" />
            <rect x="16" y="45" width="9" height="11" rx="3" transform="rotate(-18 16 45)" fill="url(#goldCuff)" />
            <rect x="114" y="42" width="9" height="11" rx="3" transform="rotate(18 114 42)" fill="url(#goldCuff)" />
            <path d="M57 88C65 91 75 91 83 88L81 97C74 100 66 100 59 97L57 88Z" fill="url(#redSash)" />
            <ellipse cx="70" cy="34" rx="13" ry="15" fill="url(#blueGenieSkin)" />
            <path d="M56 30C52 28 52 36 57 36" fill="url(#blueGenieSkin)" />
            <path d="M84 30C88 28 88 36 83 36" fill="url(#blueGenieSkin)" />
            <ellipse cx="70" cy="19" rx="4.5" ry="2.5" fill="url(#goldCuff)" />
            <path d="M68 18C63 9 54 10 53 16C58 14 64 15 68 18Z" fill="#0f172a" />
            <path d="M62 27C64 25 67 26 68 28" stroke="#0f172a" strokeWidth="2" strokeLinecap="round" />
            <path d="M78 27C76 25 73 26 72 28" stroke="#0f172a" strokeWidth="2" strokeLinecap="round" />
            <ellipse cx="66" cy="31" rx="2.4" ry="3.2" fill="#ffffff" />
            <ellipse cx="74" cy="31" rx="2.4" ry="3.2" fill="#ffffff" />
            <circle cx="66.5" cy="31" r="1.4" fill="#0f172a" />
            <circle cx="73.5" cy="31" r="1.4" fill="#0f172a" />
            <path d="M64 38C67 42 73 42 76 38Z" fill="#ffffff" />
            <path d="M61 36C61 46 66 49 70 49C75 49 82 44 82 35C82 32 79 31 78 33" stroke="#0f172a" strokeWidth="2.3" strokeLinecap="round" />
          </svg>
          {showWordmark && (
            <div className="leading-none">
              <span className={`font-black tracking-tight ${size === "lg" ? "text-2xl" : "text-lg"}`}>
                <span className={dark ? "text-white" : "text-slate-900"}>Hapi </span>
                <span className="bg-gradient-to-r from-blue-600 to-indigo-600 bg-clip-text text-transparent">i parë</span>
              </span>
            </div>
          )}
        </div>
      );
    };

    const TEXT = {
      en: {
        loginBadge: "STUDENT CAREER PORTAL",
        loginTitle: "Sign In to Hapi i parë",
        loginSub: "Enter your email and password to access your academic profile and matched opportunities.",
        modeSignIn: "Sign In",
        modeSignUp: "Create Account",
        nameInputLabel: "Full Name",
        emailLabel: "Student Email",
        emailPlaceholder: "student@university.edu.al",
        passLabel: "Password",
        passPlaceholder: "Minimum 6 characters",
        loginBtn: "Sign In →",
        signupBtn: "Create Account →",
        loggingIn: "Signing in...",
        invalidEmail: "Please enter a valid email address.",
        invalidPass: "Password must contain at least 6 characters.",
        invalidName: "Please enter your full name.",
        howItWorksBtn: "How It Works",
        howItWorksTitle: "How Hapi i parë Works",
        howItWorksSteps: [
          { title: "1. Student Account", desc: "Your profile, selected fields, and saved opportunities remain stored across sessions." },
          { title: "2. 3-Step Academic Profile", desc: "Select your university, study year, major field, 30+ professional topics, and 20+ activities." },
          { title: "3. Formal Career Matching", desc: "Receive ranked internships, scholarships, and competitions in Albania with clear stipends in ALL." }
        ],
        wizardTitle: "Create Your Profile",
        wizardSub: "Personalize your profile so every recommendation fits your academic background.",
        nameLabel: "Your Name",
        namePlaceholder: "e.g., Livia Hada",
        uniLabel: "University",
        cityLabel: "Preferred City",
        yearLabel: "Year of Study",
        skillsLabel: "Key Skills (Optional)",
        skillsPlaceholder: "e.g., Python, Excel, Figma, Photography...",
        problemLabel: "Career Goal (Optional)",
        problemPlaceholder: "e.g., Seeking a paid summer internship in Fintech or Software Engineering...",
        fieldPrompt: "Choose your primary field of study (30+ options):",
        searchFields: "Filter 30+ fields of study...",
        topicsPrompt: "Select the professional topics that interest you (30+ options):",
        searchTopics: "Filter 30+ professional topics...",
        addTopicPlaceholder: "Add custom topic...",
        addTopicBtn: "+ Add",
        hobbiesPrompt: "Select your favorite hobbies and extracurricular activities (20+ options):",
        backBtn: "← Back",
        nextBtn: "Continue →",
        finishBtn: "Discover My Matches ✨",
        loadingMessages: [
          "Analyzing your academic profile...",
          "Evaluating 30+ career criteria...",
          "Preparing your recommendations..."
        ],
        editProfileBtn: "Edit Profile",
        logoutBtn: "Sign Out",
        aiPlanTitle: "Career Advisor Summary",
        tabs: { all: "All", internship: "Internships", scholarship: "Scholarships", competition: "Competitions", saved: "Saved" },
        searchCareers: "Search internships, companies, skills, or cities...",
        paidOnly: "Paid Only (ALL)",
        topMatchLabel: "#1 TOP MATCH FOR YOU",
        whyMatched: "Why this fits you:",
        daysLeft: "days remaining",
        applyBtn: "Apply / Details →",
        appliedBadge: "Applied ✓",
        modalPerks: "Role Overview & Requirements",
        modalSave: "Save Opportunity",
        modalSaved: "Saved ♥",
        modalApplyNow: "Submit Application",
        modalAppliedDone: "Application Recorded ✓",
        chatTitle: "Ask Career Advisor",
        chatPlaceholder: "Ask a concise question...",
        chatChips: ["Recommended next steps?", "Highest stipend in ALL?", "Remote opportunities?"]
      },
      sq: {
        loginBadge: "PORTALI STUDENTOR I KARRIERËS",
        loginTitle: "Hyr në Hapi i parë",
        loginSub: "Shkruaj email-in dhe fjalëkalimin për të aksesuar profilin akademik dhe mundësitë e përshtatura.",
        modeSignIn: "Hyr",
        modeSignUp: "Krijo Llogari",
        nameInputLabel: "Emri dhe Mbiemri",
        emailLabel: "Email Studentor",
        emailPlaceholder: "student@universiteti.edu.al",
        passLabel: "Fjalëkalimi",
        passPlaceholder: "Minimumi 6 karaktere",
        loginBtn: "Hyr →",
        signupBtn: "Krijo Llogari →",
        loggingIn: "Duke hyrë...",
        invalidEmail: "Ju lutem shkruani një adresë email të vlefshme.",
        invalidPass: "Fjalëkalimi duhet të ketë të paktën 6 karaktere.",
        invalidName: "Ju lutem shkruani emrin tuaj të plotë.",
        howItWorksBtn: "Si Funksionon",
        howItWorksTitle: "Si Funksionon Hapi i parë",
        howItWorksSteps: [
          { title: "1. Llogaria Studentore", desc: "Profili juaj akademik dhe mundësitë e ruajtura mbeten të sigurta sa herë riktheheni." },
          { title: "2. Profili në 3 Hapa", desc: "Zgjidhni universitetin, vitin e studimit, degën, 30+ tema profesionale dhe 20+ aktivitete." },
          { title: "3. Këshillim Formal Karriere", desc: "Merrni praktika, bursa dhe konkurse të renditura sipas profilit me pagesa të qarta në ALL." }
        ],
        wizardTitle: "Krijimi i Profilit Tënd",
        wizardSub: "Personalizo profilin që çdo rekomandim të të përshtatet.",
        nameLabel: "Emri Yt",
        namePlaceholder: "p.sh., Livia Hada",
        uniLabel: "Universiteti",
        cityLabel: "Qyteti i Preferuar",
        yearLabel: "Viti i Studimit",
        skillsLabel: "Aftësitë Kryesore (Opsionale)",
        skillsPlaceholder: "p.sh., Python, Excel, Figma, Fotografi...",
        problemLabel: "Qëllimi Profesional (Opsionale)",
        problemPlaceholder: "p.sh., Kërkoj një praktikë të paguar verore në Fintech ose Inxhinieri Softueri...",
        fieldPrompt: "Zgjidh fushën tënde kryesore të studimit (30+ opsione):",
        searchFields: "Filtro 30+ fusha studimi...",
        topicsPrompt: "Kliko temat profesionale që të pëlqejnë (30+ opsione):",
        searchTopics: "Filtro 30+ tema profesionale...",
        addTopicPlaceholder: "Shto temë të re...",
        addTopicBtn: "+ Shto",
        hobbiesPrompt: "Kliko hobet dhe aktivitetet e tua të preferuara (20+ opsione):",
        backBtn: "← Mbrapa",
        nextBtn: "Vazhdo →",
        finishBtn: "Zbulo Përputhjet e Mia ✨",
        loadingMessages: [
          "Duke analizuar profilin akademik...",
          "Duke vlerësuar 30+ kritere karriere...",
          "Duke përgatitur rekomandimet..."
        ],
        editProfileBtn: "Ndrysho Profilin",
        logoutBtn: "Dil",
        aiPlanTitle: "Përmbledhja e Këshilltarit të Karrierës",
        tabs: { all: "Të Gjitha", internship: "Praktika", scholarship: "Bursa", competition: "Konkurse", saved: "Të Ruajtura" },
        searchCareers: "Kërko praktika, kompani, aftësi ose qytete...",
        paidOnly: "Vetëm me Pagesë (ALL)",
        topMatchLabel: "PËRPUTHJA #1 MË E MIRË PËR TY",
        whyMatched: "Pse të përshtatet:",
        daysLeft: "ditë të mbetura",
        applyBtn: "Apliko / Detaje →",
        appliedBadge: "Aplikuar ✓",
        modalPerks: "Përshkrimi & Kërkesat",
        modalSave: "Ruaj për Më Vonë",
        modalSaved: "E Ruajtur ♥",
        modalApplyNow: "Apliko Tani",
        modalAppliedDone: "Aplikimi u Regjistrua ✓",
        chatTitle: "Pyet Këshilltarin AI",
        chatPlaceholder: "Shkruaj një pyetje të shkurtër...",
        chatChips: ["Hapat e rekomanduar?", "Pagesa më e lartë në ALL?", "Mundësi Remote?"]
      }
    };

    const UNIVERSITIES = [
      "AATT University",
      "Universiteti i Tiranës (UT)",
      "Universiteti Politeknik i Tiranës (UPT)",
      "Epoka University",
      "POLIS University",
      "Universiteti Aleksandër Moisiu Durrës",
      "Universiteti Ismail Qemali Vlorë",
      "Universiteti Luigj Gurakuqi Shkodër"
    ];

    const STUDY_FIELDS = [
      { id: "Computing & Information Technologies", emoji: "💻", labelEn: "Computing & Information Technologies", labelSq: "Kompjuterikë & Teknologji Informacioni" },
      { id: "Computer Science & AI", emoji: "🧠", labelEn: "Computer Science & AI", labelSq: "Shkenca Kompjuterike & AI" },
      { id: "Economics & Fintech", emoji: "💳", labelEn: "Economics & Fintech", labelSq: "Ekonomi & Fintech" },
      { id: "UI/UX Design & Media", emoji: "🎨", labelEn: "UI/UX Design & Media", labelSq: "Dizajn UI/UX & Media" },
      { id: "Engineering & IoT", emoji: "⚡", labelEn: "Engineering & IoT", labelSq: "Inxhinieri & IoT" },
      { id: "Law & EU Policy", emoji: "🌍", labelEn: "Law & EU Policy", labelSq: "Drejtësi & Politika BE" },
      { id: "Cybersecurity & Networks", emoji: "🛡️", labelEn: "Cybersecurity & Networks", labelSq: "Siguri Kibernetike & Rrjete" },
      { id: "Data Science & Analytics", emoji: "📊", labelEn: "Data Science & Analytics", labelSq: "Shkenca e të Dhënave & Analitikë" },
      { id: "Business Administration", emoji: "💼", labelEn: "Business Administration", labelSq: "Administrim Biznesi" },
      { id: "Finance & Accounting", emoji: "📈", labelEn: "Finance & Accounting", labelSq: "Financë & Kontabilitet" },
      { id: "Marketing & Digital Strategy", emoji: "📣", labelEn: "Marketing & Digital Strategy", labelSq: "Marketing & Strategji Digjitale" },
      { id: "Photography & Film Production", emoji: "📷", labelEn: "Photography & Film Production", labelSq: "Fotografi & Prodhim Filmi" },
      { id: "Architecture & Urban Planning", emoji: "🏛️", labelEn: "Architecture & Urban Planning", labelSq: "Arkitekturë & Planifikim Urban" },
      { id: "Medicine & Public Health", emoji: "🩺", labelEn: "Medicine & Public Health", labelSq: "Mjekësi & Shëndet Publik" },
      { id: "Biotechnology & Genetics", emoji: "🧬", labelEn: "Biotechnology & Genetics", labelSq: "Bioteknologji & Gjenetikë" },
      { id: "Pharmacy & Clinical Research", emoji: "💊", labelEn: "Pharmacy & Clinical Research", labelSq: "Farmaci & Kërkim Klinik" },
      { id: "Civil & Structural Engineering", emoji: "🏗️", labelEn: "Civil & Structural Engineering", labelSq: "Inxhinieri Ndërtimi" },
      { id: "Electrical & Energy Engineering", emoji: "🔋", labelEn: "Electrical & Energy Engineering", labelSq: "Inxhinieri Elektrike & Energji" },
      { id: "Robotics & Mechatronics", emoji: "🤖", labelEn: "Robotics & Mechatronics", labelSq: "Robotikë & Mekatronikë" },
      { id: "Journalism & Communications", emoji: "📰", labelEn: "Journalism & Communications", labelSq: "Gazetari & Komunikim" },
      { id: "International Relations", emoji: "🤝", labelEn: "International Relations", labelSq: "Marrëdhënie Ndërkombëtare" },
      { id: "Tourism & Hospitality Management", emoji: "🏖️", labelEn: "Tourism & Hospitality Management", labelSq: "Menaxhim Turizmi & Mikpritje" },
      { id: "Psychology & Behavioral Science", emoji: "🧩", labelEn: "Psychology & Behavioral Science", labelSq: "Psikologji & Shkenca të Sjelljes" },
      { id: "Education & Pedagogy", emoji: "📚", labelEn: "Education & Pedagogy", labelSq: "Edukim & Pedagogji" },
      { id: "Environmental Science", emoji: "🌱", labelEn: "Environmental Science", labelSq: "Shkenca Mjedisore" },
      { id: "Music & Performing Arts", emoji: "🎵", labelEn: "Music & Performing Arts", labelSq: "Muzikë & Arte Skenike" },
      { id: "Graphic & Visual Design", emoji: "✒️", labelEn: "Graphic & Visual Design", labelSq: "Dizajn Grafik & Vizual" },
      { id: "Game Design & Interactive Media", emoji: "🎮", labelEn: "Game Design & Interactive Media", labelSq: "Dizajn Lojërash & Media" },
      { id: "Supply Chain & Logistics", emoji: "🚢", labelEn: "Supply Chain & Logistics", labelSq: "Logjistikë & Zinxhir Furnizimi" },
      { id: "Agriculture & Food Tech", emoji: "🌾", labelEn: "Agriculture & Food Tech", labelSq: "Agrikulturë & Teknologji Ushqimore" },
      { id: "Mathematics & Statistics", emoji: "📐", labelEn: "Mathematics & Statistics", labelSq: "Matematikë & Statistikë" },
      { id: "Foreign Languages & Translation", emoji: "🗣️", labelEn: "Foreign Languages & Translation", labelSq: "Gjuhë të Huaja & Përkthim" }
    ];

    const CAREER_TOPICS = [
      "Cloud & Networks", "AI & Data", "Web & App Dev", "Cybersecurity",
      "Fintech", "Startups", "UI/UX Design", "Research",
      "Software Engineering", "Product Management", "Digital Marketing",
      "Photography & Video", "Robotics & IoT", "Finance & Banking",
      "EU Policy & Law", "Renewable Energy", "Biotech & Health",
      "Architecture", "Journalism", "E-Commerce", "Game Dev",
      "Data Analytics", "Content Strategy", "NGO & Youth Work",
      "Tourism Tech", "Graphic Design", "Blockchain & Web3",
      "DevOps & Linux", "Project Management", "Consulting",
      "Academic Publishing", "Freelancing"
    ];

    const HOBBY_TOPICS = [
      "Hackathons", "Gaming", "Photography", "Robotics",
      "Debate", "Volunteering", "Music", "Chess",
      "Public Speaking", "Writing & Blogging", "Travel", "Sports & Fitness",
      "Podcasting", "Film & Cinema", "Open Source Coding", "Reading",
      "Entrepreneurship", "Sustainability", "Languages", "Art & Sketching",
      "Case Competitions", "Student Clubs"
    ];

    function App() {
      const [lang, setLang] = useState("sq");
      const [dark, setDark] = useState(false);
      const [screen, setScreen] = useState("login");
      const [howOpen, setHowOpen] = useState(false);

      const [authMode, setAuthMode] = useState("signin");
      const [authName, setAuthName] = useState("");
      const [email, setEmail] = useState("");
      const [password, setPassword] = useState("");
      const [showPass, setShowPass] = useState(false);
      const [authLoading, setAuthLoading] = useState(false);
      const [authError, setAuthError] = useState("");
      const [userEmail, setUserEmail] = useState("");

      const [wizardStep, setWizardStep] = useState(0);
      const [fieldSearch, setFieldSearch] = useState("");
      const [topicSearch, setTopicSearch] = useState("");
      const [customTopicInput, setCustomTopicInput] = useState("");
      const [allTopics, setAllTopics] = useState(CAREER_TOPICS);
      const [profile, setProfile] = useState({
        name: "",
        university: "AATT University",
        city: "Tirana",
        year: 1,
        field: "Computing & Information Technologies",
        skills: "",
        problem: "",
        topics: ["Cloud & Networks", "AI & Data", "Fintech"],
        hobbies: ["Hackathons", "Photography", "Robotics"]
      });

      const [loadingMsgIdx, setLoadingMsgIdx] = useState(0);
      const [aiPlanText, setAiPlanText] = useState("");
      const [matches, setMatches] = useState([]);
      const [activeTab, setActiveTab] = useState("all");
      const [paidOnly, setPaidOnly] = useState(false);
      const [careerSearch, setCareerSearch] = useState("");
      const [savedIds, setSavedIds] = useState(["opp-bkt"]);
      const [appliedIds, setAppliedIds] = useState([]);
      const [activeModalOpp, setActiveModalOpp] = useState(null);

      const [aiOpen, setAiOpen] = useState(false);
      const [chatMessages, setChatMessages] = useState([]);
      const [chatInput, setChatInput] = useState("");
      const [chatTyping, setChatTyping] = useState(false);
      const chatEndRef = useRef(null);

      const t = TEXT[lang];

      useEffect(() => {
        if (screen !== "loading") return;
        const interval = setInterval(() => {
          setLoadingMsgIdx((i) => (i + 1) % t.loadingMessages.length);
        }, 900);
        return () => clearInterval(interval);
      }, [screen, t.loadingMessages.length]);

      useEffect(() => {
        chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
      }, [chatMessages, chatTyping, aiOpen]);

      const handlePasswordAuth = async (e) => {
        if (e) e.preventDefault();
        const cleanEmail = email.trim().toLowerCase();
        if (!/^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$/.test(cleanEmail)) {
          setAuthError(t.invalidEmail);
          return;
        }
        if (password.length < 6) {
          setAuthError(t.invalidPass);
          return;
        }
        if (authMode === "signup" && !authName.trim()) {
          setAuthError(t.invalidName);
          return;
        }
        setAuthError("");
        setAuthLoading(true);
        try {
          const endpoint = authMode === "signup" ? "/api/auth/signup" : "/api/auth/login";
          const res = await fetch(endpoint, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name: authName.trim(), email: cleanEmail, password })
          });
          const data = await res.json();
          if (!res.ok) {
            setAuthError(data.detail || t.invalidPass);
            setAuthLoading(false);
            return;
          }
          setUserEmail(cleanEmail);
          if (data.profile) {
            setProfile(data.profile);
          } else {
            setProfile((prev) => ({ ...prev, name: data.name || authName.trim() || cleanEmail.split("@")[0] }));
          }
          setWizardStep(0);
          setScreen("wizard");
        } catch {
          setAuthError(t.invalidEmail);
        } finally {
          setAuthLoading(false);
        }
      };

      const handleLogout = () => {
        setUserEmail("");
        setPassword("");
        setAuthError("");
        setScreen("login");
      };

      const runAdvisorAnalysis = async () => {
        setScreen("loading");
        setLoadingMsgIdx(0);
        const start = Date.now();
        try {
          const res = await fetch(`/api/ai/plan?lang=${lang}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ...profile, email: userEmail })
          });
          const data = await res.json();
          const wait = Math.max(0, 2000 - (Date.now() - start));
          setTimeout(() => {
            setAiPlanText(data.plan || "");
            setMatches(data.matches || []);
            setChatMessages([
              {
                role: "ai",
                text: lang === "sq"
                  ? `Mirë se vini, ${profile.name || "Student"}. Si mund t'ju ndihmoj me aplikimet ose përgatitjen e CV-së?`
                  : `Welcome, ${profile.name || "Student"}. How may I assist you with your applications or CV preparation?`
              }
            ]);
            setScreen("results");
          }, wait);
        } catch {
          setScreen("results");
        }
      };

      const handleSendChat = async (customPrompt) => {
        const q = (customPrompt || chatInput).trim();
        if (!q || chatTyping) return;
        setChatMessages((prev) => [...prev, { role: "user", text: q }]);
        setChatInput("");
        setChatTyping(true);
        try {
          const res = await fetch("/api/ai/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: q, lang, profile: { ...profile, email: userEmail } })
          });
          const data = await res.json();
          setChatMessages((prev) => [...prev, { role: "ai", text: data.reply }]);
        } catch {
          setChatMessages((prev) => [...prev, { role: "ai", text: "Ju lutem provoni përsëri." }]);
        } finally {
          setChatTyping(false);
        }
      };

      const visibleOpportunities = useMemo(() => {
        return matches.filter((opp) => {
          if (activeTab === "saved" && !savedIds.includes(opp.id) && !appliedIds.includes(opp.id)) return false;
          if (activeTab !== "all" && activeTab !== "saved" && opp.category !== activeTab) return false;
          if (paidOnly && opp.payAll <= 0) return false;
          if (careerSearch.trim()) {
            const q = careerSearch.toLowerCase();
            return (
              opp.topic.toLowerCase().includes(q) ||
              opp.field.toLowerCase().includes(q) ||
              opp.titleEn.toLowerCase().includes(q) ||
              opp.titleSq.toLowerCase().includes(q) ||
              opp.orgEn.toLowerCase().includes(q) ||
              opp.city.toLowerCase().includes(q)
            );
          }
          return true;
        });
      }, [matches, activeTab, savedIds, appliedIds, paidOnly, careerSearch]);

      const topMatch = visibleOpportunities[0] || matches[0];
      const gridCards = visibleOpportunities.length > 1 ? visibleOpportunities.slice(1) : visibleOpportunities;

      const toggleSave = (id, e) => {
        if (e) e.stopPropagation();
        setSavedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
      };

      const applyToOpp = (opp, e) => {
        if (e) e.stopPropagation();
        if (!appliedIds.includes(opp.id)) setAppliedIds((prev) => [...prev, opp.id]);
      };

      const DynamicBackdrop = () => (
        <div className="pointer-events-none fixed inset-0 overflow-hidden z-0">
          <div className="absolute inset-0 bg-dot-grid opacity-70" />
          <div className={`orb-one absolute -top-24 -left-24 w-96 h-96 rounded-full blur-3xl ${dark ? "bg-blue-600/20" : "bg-indigo-400/25"}`} />
          <div className={`orb-two absolute top-1/3 -right-24 w-[28rem] h-[28rem] rounded-full blur-3xl ${dark ? "bg-cyan-500/15" : "bg-cyan-300/30"}`} />
          <div className={`orb-one absolute -bottom-24 left-1/3 w-96 h-96 rounded-full blur-3xl ${dark ? "bg-purple-600/20" : "bg-purple-300/25"}`} />
        </div>
      );

      const TopBar = () => (
        <header className={`sticky top-0 z-30 backdrop-blur-xl border-b px-4 sm:px-8 py-3 transition-colors ${dark ? "bg-slate-950/85 border-slate-800 text-white" : "bg-white/95 border-slate-200/80 text-slate-900"}`}>
          <div className="max-w-6xl mx-auto flex flex-wrap items-center justify-between gap-3">
            <GenieLogo size="sm" dark={dark} />
            <div className="flex items-center gap-2 sm:gap-2.5">
              <button type="button" onClick={() => setHowOpen(true)} className={`px-3.5 py-1.5 rounded-full text-xs font-bold border transition ${dark ? "bg-slate-800 border-slate-700 hover:bg-slate-700 text-slate-200" : "bg-white border-slate-200 hover:bg-slate-50 text-slate-700"}`}>
                {t.howItWorksBtn}
              </button>
              {screen === "results" && (
                <button type="button" onClick={() => { setWizardStep(0); setScreen("wizard"); }} className={`px-3.5 py-1.5 rounded-full text-xs font-bold border transition ${dark ? "bg-slate-800 border-slate-700 hover:bg-slate-700 text-slate-200" : "bg-white border-slate-200 hover:bg-slate-50 text-slate-700"}`}>
                  {t.editProfileBtn}
                </button>
              )}
              <div className={`flex rounded-full p-0.5 border ${dark ? "bg-slate-900 border-slate-700" : "bg-white border-slate-200"}`}>
                <button type="button" onClick={() => setLang("sq")} className={`px-2.5 py-1 rounded-full text-xs font-extrabold transition ${lang === "sq" ? "bg-slate-900 text-white" : "opacity-65 hover:opacity-100"}`}>SQ</button>
                <button type="button" onClick={() => setLang("en")} className={`px-2.5 py-1 rounded-full text-xs font-extrabold transition ${lang === "en" ? "bg-slate-900 text-white" : "opacity-65 hover:opacity-100"}`}>EN</button>
              </div>
              <button type="button" onClick={() => setDark((d) => !d)} className={`px-3 py-1.5 rounded-full border text-xs font-bold transition ${dark ? "bg-slate-900 border-slate-700 text-amber-300" : "bg-white border-slate-200 text-slate-700"}`}>
                {dark ? "☀️" : "🌙"}
              </button>
              {userEmail && (
                <button type="button" onClick={handleLogout} className="px-3.5 py-1.5 rounded-full bg-slate-900 hover:bg-rose-600 text-white text-xs font-bold transition">
                  {profile.name || userEmail.split("@")[0]} ⎋
                </button>
              )}
            </div>
          </div>
        </header>
      );

      const HowItWorksModal = () => howOpen && (
        <div onClick={() => setHowOpen(false)} className="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div onClick={(e) => e.stopPropagation()} className={`animate-enter max-w-md w-full rounded-3xl p-6 sm:p-7 shadow-2xl border ${dark ? "bg-slate-900 border-slate-700 text-white" : "bg-white border-slate-200 text-slate-900"}`}>
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-black">{t.howItWorksTitle}</h3>
              <button type="button" onClick={() => setHowOpen(false)} className="px-2.5 py-1 rounded-full hover:bg-slate-500/20 text-xs font-bold">✕</button>
            </div>
            <div className="space-y-3">
              {t.howItWorksSteps.map((s, idx) => (
                <div key={idx} className={`p-3.5 rounded-2xl border ${dark ? "bg-slate-800/70 border-slate-700" : "bg-slate-50 border-slate-200/80"}`}>
                  <div className="font-extrabold text-sm text-blue-600 dark:text-blue-400 mb-0.5">{s.title}</div>
                  <p className={`text-xs leading-relaxed ${dark ? "text-slate-300" : "text-slate-600"}`}>{s.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      );

      if (screen === "login") {
        return (
          <div className={`min-h-screen flex flex-col justify-between relative overflow-hidden ${dark ? "bg-aurora-dark text-white" : "bg-aurora-light text-slate-900"}`}>
            <DynamicBackdrop />
            <TopBar />
            <HowItWorksModal />
            <main className="max-w-md w-full mx-auto my-auto px-4 py-8 relative z-10">
              <div className={`animate-enter rounded-[28px] p-7 sm:p-8 shadow-xl border backdrop-blur-xl ${dark ? "bg-slate-900/85 border-slate-700/80" : "bg-white/90 border-white"}`}>
                <div className="flex flex-col items-center text-center mb-5">
                  <div className="animate-genie mb-2"><GenieLogo size="lg" showWordmark={false} dark={dark} /></div>
                  <span className="px-3 py-1 rounded-full bg-blue-500/10 text-blue-600 dark:text-blue-400 font-mono text-[10px] font-extrabold tracking-wider uppercase mb-2">{t.loginBadge}</span>
                  <h1 className="text-2xl font-black tracking-tight">{t.loginTitle}</h1>
                  <p className={`text-xs mt-1 ${dark ? "text-slate-400" : "text-slate-500"}`}>{t.loginSub}</p>
                </div>
                <div className={`grid grid-cols-2 p-1 rounded-full mb-5 border ${dark ? "bg-slate-800 border-slate-700" : "bg-slate-100 border-slate-200"}`}>
                  <button type="button" onClick={() => { setAuthMode("signin"); setAuthError(""); }} className={`py-2 rounded-full text-xs font-extrabold transition ${authMode === "signin" ? "bg-slate-900 text-white shadow" : "opacity-65 hover:opacity-100"}`}>{t.modeSignIn}</button>
                  <button type="button" onClick={() => { setAuthMode("signup"); setAuthError(""); }} className={`py-2 rounded-full text-xs font-extrabold transition ${authMode === "signup" ? "bg-slate-900 text-white shadow" : "opacity-65 hover:opacity-100"}`}>{t.modeSignUp}</button>
                </div>
                <form onSubmit={handlePasswordAuth} className="space-y-3.5">
                  {authMode === "signup" && (
                    <div>
                      <label className="block text-xs font-extrabold uppercase tracking-wider opacity-70 mb-1">{t.nameInputLabel}</label>
                      <input type="text" value={authName} onChange={(e) => setAuthName(e.target.value)} placeholder={t.namePlaceholder} className={`w-full px-4 py-3 rounded-2xl border text-sm font-bold focus:outline-none focus:ring-2 focus:ring-blue-500 ${dark ? "bg-slate-800 border-slate-700 text-white" : "bg-slate-50 border-slate-200 text-slate-900"}`} />
                    </div>
                  )}
                  <div>
                    <label className="block text-xs font-extrabold uppercase tracking-wider opacity-70 mb-1">{t.emailLabel}</label>
                    <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder={t.emailPlaceholder} autoFocus className={`w-full px-4 py-3 rounded-2xl border text-sm font-bold focus:outline-none focus:ring-2 focus:ring-blue-500 ${dark ? "bg-slate-800 border-slate-700 text-white" : "bg-slate-50 border-slate-200 text-slate-900"}`} />
                  </div>
                  <div>
                    <label className="block text-xs font-extrabold uppercase tracking-wider opacity-70 mb-1">{t.passLabel}</label>
                    <div className="relative">
                      <input type={showPass ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)} placeholder={t.passPlaceholder} className={`w-full px-4 pr-14 py-3 rounded-2xl border text-sm font-bold focus:outline-none focus:ring-2 focus:ring-blue-500 ${dark ? "bg-slate-800 border-slate-700 text-white" : "bg-slate-50 border-slate-200 text-slate-900"}`} />
                      <button type="button" onClick={() => setShowPass((s) => !s)} className="absolute right-3.5 top-1/2 -translate-y-1/2 text-[11px] font-extrabold text-blue-600 dark:text-blue-400">{showPass ? "Hide" : "Show"}</button>
                    </div>
                  </div>
                  {authError && <div className="text-xs font-bold text-rose-500 bg-rose-500/10 px-4 py-2.5 rounded-xl">{authError}</div>}
                  <button type="submit" disabled={authLoading} className="w-full py-3.5 rounded-2xl bg-slate-900 hover:bg-blue-600 text-white font-extrabold text-sm shadow-lg transition disabled:opacity-50">
                    {authLoading ? t.loggingIn : authMode === "signup" ? t.signupBtn : t.loginBtn}
                  </button>
                </form>
              </div>
            </main>
            <footer className="text-center text-xs opacity-60 pb-5 relative z-10">Hapi i parë • Bilingual Student Career Copilot (SQ / EN)</footer>
          </div>
        );
      }

      if (screen === "wizard") {
        const toggleChip = (key, val) => {
          setProfile((prev) => ({
            ...prev,
            [key]: prev[key].includes(val) ? prev[key].filter((x) => x !== val) : [...prev[key], val]
          }));
        };
        const handleAddCustomTopic = (e) => {
          if (e) e.preventDefault();
          const clean = customTopicInput.trim();
          if (!clean) return;
          if (!allTopics.some((tp) => tp.toLowerCase() === clean.toLowerCase())) setAllTopics((prev) => [clean, ...prev]);
          if (!profile.topics.includes(clean)) setProfile((prev) => ({ ...prev, topics: [clean, ...prev.topics] }));
          setCustomTopicInput("");
        };
        const filteredFields = STUDY_FIELDS.filter((f) => f.labelEn.toLowerCase().includes(fieldSearch.toLowerCase()) || f.labelSq.toLowerCase().includes(fieldSearch.toLowerCase()));
        const filteredTopics = allTopics.filter((tp) => tp.toLowerCase().includes(topicSearch.toLowerCase()));

        return (
          <div className={`min-h-screen flex flex-col justify-between relative overflow-hidden ${dark ? "bg-aurora-dark text-white" : "bg-aurora-light text-slate-900"}`}>
            <DynamicBackdrop />
            <TopBar />
            <HowItWorksModal />
            <main className="max-w-3xl w-full mx-auto my-auto px-4 py-6 relative z-10">
              <div key={wizardStep} className={`animate-enter rounded-[28px] p-6 sm:p-9 shadow-xl border backdrop-blur-xl ${dark ? "bg-slate-900/85 border-slate-700/80" : "bg-white/90 border-white"}`}>
                <div className="mb-6">
                  <h1 className="text-2xl font-black tracking-tight">{t.wizardTitle}</h1>
                  <p className={`text-xs sm:text-sm mt-1 ${dark ? "text-slate-400" : "text-slate-500"}`}>{t.wizardSub}</p>
                </div>

                {wizardStep === 0 && (
                  <div className="space-y-4">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                      <div>
                        <label className="block text-xs font-bold opacity-75 mb-1.5">{t.nameLabel}</label>
                        <input type="text" value={profile.name} onChange={(e) => setProfile({ ...profile, name: e.target.value })} placeholder={t.namePlaceholder} className={`w-full px-4 py-2.5 rounded-2xl border text-sm font-semibold focus:outline-none focus:ring-2 focus:ring-indigo-500 ${dark ? "bg-slate-800 border-slate-700" : "bg-slate-50 border-slate-200"}`} />
                      </div>
                      <div>
                        <label className="block text-xs font-bold opacity-75 mb-1.5">{t.uniLabel}</label>
                        <select value={profile.university} onChange={(e) => setProfile({ ...profile, university: e.target.value })} className={`w-full px-4 py-2.5 rounded-2xl border text-sm font-semibold focus:outline-none focus:ring-2 focus:ring-indigo-500 ${dark ? "bg-slate-800 border-slate-700" : "bg-slate-50 border-slate-200"}`}>
                          {UNIVERSITIES.map((u) => <option key={u} value={u}>{u}</option>)}
                        </select>
                      </div>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                      <div>
                        <label className="block text-xs font-bold opacity-75 mb-1.5">{t.cityLabel}</label>
                        <select value={profile.city} onChange={(e) => setProfile({ ...profile, city: e.target.value })} className={`w-full px-4 py-2.5 rounded-2xl border text-sm font-semibold focus:outline-none focus:ring-2 focus:ring-indigo-500 ${dark ? "bg-slate-800 border-slate-700" : "bg-slate-50 border-slate-200"}`}>
                          {["Tirana", "Durrës", "Vlorë", "Shkodër", "Korçë", "Elbasan", "Remote"].map((c) => <option key={c} value={c}>{c}</option>)}
                        </select>
                      </div>
                      <div>
                        <label className="block text-xs font-bold opacity-75 mb-1.5">{t.yearLabel}</label>
                        <div className="grid grid-cols-4 gap-2">
                          {[1, 2, 3, 4].map((yr) => (
                            <button key={yr} type="button" onClick={() => setProfile({ ...profile, year: yr })} className={`py-2.5 rounded-xl font-bold text-xs border transition ${profile.year === yr ? "bg-indigo-600 text-white border-indigo-600 shadow" : dark ? "bg-slate-800 border-slate-700 text-slate-300" : "bg-slate-50 border-slate-200 text-slate-700 hover:bg-slate-100"}`}>Y{yr}</button>
                          ))}
                        </div>
                      </div>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                      <div>
                        <label className="block text-xs font-bold opacity-75 mb-1.5">{t.skillsLabel}</label>
                        <input type="text" value={profile.skills} onChange={(e) => setProfile({ ...profile, skills: e.target.value })} placeholder={t.skillsPlaceholder} className={`w-full px-4 py-2 rounded-2xl border text-xs font-semibold focus:outline-none focus:ring-2 focus:ring-indigo-500 ${dark ? "bg-slate-800 border-slate-700" : "bg-slate-50 border-slate-200"}`} />
                      </div>
                      <div>
                        <label className="block text-xs font-bold opacity-75 mb-1.5">{t.problemLabel}</label>
                        <input type="text" value={profile.problem} onChange={(e) => setProfile({ ...profile, problem: e.target.value })} placeholder={t.problemPlaceholder} className={`w-full px-4 py-2 rounded-2xl border text-xs font-semibold focus:outline-none focus:ring-2 focus:ring-indigo-500 ${dark ? "bg-slate-800 border-slate-700" : "bg-slate-50 border-slate-200"}`} />
                      </div>
                    </div>
                    <div>
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-2">
                        <label className="text-xs font-bold opacity-80">{t.fieldPrompt}</label>
                        <input type="text" value={fieldSearch} onChange={(e) => setFieldSearch(e.target.value)} placeholder={t.searchFields} className={`px-3 py-1.5 rounded-full border text-xs font-semibold w-full sm:w-52 focus:outline-none focus:ring-2 focus:ring-indigo-500 ${dark ? "bg-slate-800 border-slate-700" : "bg-slate-50 border-slate-200"}`} />
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 max-h-56 overflow-y-auto pr-1">
                        {filteredFields.map((f) => {
                          const active = profile.field === f.id;
                          return (
                            <button key={f.id} type="button" onClick={() => setProfile({ ...profile, field: f.id })} className={`px-4 py-3 rounded-2xl border text-left flex items-center gap-3 transition ${active ? "bg-[#0f172a] text-white border-[#0f172a] shadow-md" : dark ? "bg-slate-800/80 border-slate-700 text-slate-200 hover:bg-slate-800" : "bg-slate-50/70 border-slate-200/90 text-slate-800 hover:bg-slate-100"}`}>
                              <span className="text-lg">{f.emoji}</span>
                              <span className="text-xs font-bold">{lang === "en" ? f.labelEn : f.labelSq}</span>
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  </div>
                )}

                {wizardStep === 1 && (
                  <div className="space-y-4">
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                      <label className="text-xs sm:text-sm font-bold opacity-85">{t.topicsPrompt}</label>
                      <div className="flex gap-1.5">
                        <input type="text" value={topicSearch} onChange={(e) => setTopicSearch(e.target.value)} placeholder={t.searchTopics} className={`px-3 py-1.5 rounded-full border text-xs font-semibold w-36 focus:outline-none ${dark ? "bg-slate-800 border-slate-700" : "bg-slate-50 border-slate-200"}`} />
                        <form onSubmit={handleAddCustomTopic} className="flex gap-1">
                          <input type="text" value={customTopicInput} onChange={(e) => setCustomTopicInput(e.target.value)} placeholder={t.addTopicPlaceholder} className={`px-3 py-1.5 rounded-full border text-xs font-semibold w-32 focus:outline-none ${dark ? "bg-slate-800 border-slate-700" : "bg-slate-50 border-slate-200"}`} />
                          <button type="submit" className="px-3 py-1.5 rounded-full bg-slate-900 text-white text-xs font-extrabold hover:bg-blue-600 transition">{t.addTopicBtn}</button>
                        </form>
                      </div>
                    </div>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 max-h-64 overflow-y-auto pr-1">
                      {filteredTopics.map((topic) => {
                        const active = profile.topics.includes(topic);
                        return (
                          <button key={topic} type="button" onClick={() => toggleChip("topics", topic)} className={`py-3 px-3 rounded-2xl text-xs font-extrabold text-center transition shadow-sm ${active ? "bg-gradient-to-r from-[#2563eb] to-[#3b82f6] text-white ring-2 ring-offset-2 ring-blue-500 scale-[1.02]" : "bg-gradient-to-r from-[#2563eb]/90 to-[#3b82f6]/90 text-white/95 hover:opacity-100 opacity-85"}`}>
                            {active ? "✓ " : ""}{topic}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}

                {wizardStep === 2 && (
                  <div className="space-y-4">
                    <label className="block text-xs sm:text-sm font-bold opacity-85">{t.hobbiesPrompt}</label>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 max-h-64 overflow-y-auto pr-1">
                      {HOBBY_TOPICS.map((hobby) => {
                        const active = profile.hobbies.includes(hobby);
                        return (
                          <button key={hobby} type="button" onClick={() => toggleChip("hobbies", hobby)} className={`py-3 px-3 rounded-2xl text-xs font-extrabold text-center transition shadow-sm ${active ? "bg-gradient-to-r from-[#8b5cf6] to-[#6366f1] text-white ring-2 ring-offset-2 ring-purple-500 scale-[1.02]" : "bg-gradient-to-r from-[#8b5cf6]/90 to-[#6366f1]/90 text-white/95 hover:opacity-100 opacity-85"}`}>
                            {active ? "✓ " : ""}{hobby}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}

                <div className="flex items-center justify-between mt-7 pt-4 border-t border-slate-500/10">
                  <button type="button" onClick={() => setWizardStep((s) => Math.max(0, s - 1))} disabled={wizardStep === 0} className={`px-5 py-2.5 rounded-2xl text-xs font-bold transition ${wizardStep === 0 ? "opacity-35 cursor-not-allowed" : dark ? "bg-slate-800 hover:bg-slate-700 text-slate-200" : "bg-slate-100 hover:bg-slate-200 text-slate-700"}`}>{t.backBtn}</button>
                  {wizardStep < 2 ? (
                    <button type="button" onClick={() => setWizardStep((s) => s + 1)} className="px-6 py-2.5 rounded-2xl bg-[#0f172a] hover:bg-blue-700 text-white text-xs font-extrabold shadow-md transition">{t.nextBtn}</button>
                  ) : (
                    <button type="button" onClick={runAdvisorAnalysis} className="px-6 py-3 rounded-2xl bg-gradient-to-r from-[#06b6d4] via-[#3b82f6] to-[#9333ea] hover:opacity-95 text-white text-xs sm:text-sm font-extrabold shadow-lg transition">{t.finishBtn}</button>
                  )}
                </div>
              </div>
            </main>
          </div>
        );
      }

      if (screen === "loading") {
        return (
          <div className={`min-h-screen flex flex-col items-center justify-center p-6 text-center relative overflow-hidden ${dark ? "bg-aurora-dark text-white" : "bg-aurora-light text-slate-900"}`}>
            <DynamicBackdrop />
            <div className="relative z-10 flex flex-col items-center">
              <div className="animate-genie mb-4"><GenieLogo size="lg" showWordmark={false} dark={dark} /></div>
              <h2 className="text-lg sm:text-xl font-black max-w-sm">{t.loadingMessages[loadingMsgIdx]}</h2>
              <div className="w-48 h-1.5 rounded-full bg-slate-500/20 overflow-hidden mt-4">
                <div className="h-full bg-gradient-to-r from-blue-600 to-indigo-600 animate-pulse w-full" />
              </div>
            </div>
          </div>
        );
      }

      return (
        <div className={`min-h-screen pb-24 relative overflow-x-hidden ${dark ? "bg-aurora-dark text-white" : "bg-aurora-light text-slate-900"}`}>
          <DynamicBackdrop />
          <TopBar />
          <HowItWorksModal />

          <main className="max-w-6xl mx-auto px-4 sm:px-8 pt-6 space-y-6 relative z-10">
            <section className={`animate-enter rounded-3xl p-4 sm:px-6 border shadow-sm backdrop-blur-xl flex flex-col md:flex-row items-start md:items-center justify-between gap-4 ${dark ? "bg-slate-900/85 border-slate-700/80" : "bg-white/90 border-white"}`}>
              <div className="flex items-start gap-3.5">
                <GenieLogo size="sm" showWordmark={false} dark={dark} />
                <div>
                  <div className="text-[11px] font-black uppercase tracking-wider text-blue-600 dark:text-blue-400 mb-1">{t.aiPlanTitle}</div>
                  <div className={`text-xs leading-relaxed whitespace-pre-line font-medium ${dark ? "text-slate-200" : "text-slate-700"}`}>{aiPlanText}</div>
                </div>
              </div>
              <button type="button" onClick={() => setAiOpen(true)} className="shrink-0 px-4 py-2 rounded-full bg-slate-900 hover:bg-blue-700 text-white text-xs font-extrabold transition">{t.chatTitle}</button>
            </section>

            <section className="flex flex-wrap items-center justify-between gap-3">
              <div className={`flex flex-wrap gap-1.5 p-1.5 rounded-full border shadow-sm ${dark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200/80"}`}>
                {[
                  { id: "all", label: t.tabs.all },
                  { id: "internship", label: t.tabs.internship },
                  { id: "scholarship", label: t.tabs.scholarship },
                  { id: "competition", label: t.tabs.competition },
                  { id: "saved", label: `${t.tabs.saved} (${savedIds.length + appliedIds.length})` }
                ].map((tab) => (
                  <button key={tab.id} type="button" onClick={() => setActiveTab(tab.id)} className={`px-4 py-2 rounded-full text-xs font-bold transition ${activeTab === tab.id ? "bg-slate-900 text-white shadow" : dark ? "text-slate-300 hover:bg-slate-800" : "text-slate-600 hover:bg-slate-100"}`}>
                    {tab.label}
                  </button>
                ))}
              </div>
              <div className="flex flex-wrap items-center gap-2.5">
                <input type="text" value={careerSearch} onChange={(e) => setCareerSearch(e.target.value)} placeholder={t.searchCareers} className={`px-4 py-2.5 rounded-full border text-xs font-medium w-56 sm:w-64 shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 ${dark ? "bg-slate-900 border-slate-800 text-white" : "bg-white border-slate-200/80 text-slate-900"}`} />
                <button type="button" onClick={() => setPaidOnly(!paidOnly)} className={`px-4 py-2.5 rounded-full text-xs font-extrabold border shadow-sm transition ${paidOnly ? "bg-emerald-600 text-white border-emerald-600" : "bg-emerald-500 hover:bg-emerald-600 text-white border-transparent"}`}>{t.paidOnly}</button>
              </div>
            </section>

            {topMatch && visibleOpportunities.length > 0 && (
              <section onClick={() => setActiveModalOpp(topMatch)} className={`animate-enter rounded-[28px] border overflow-hidden shadow-md hover:shadow-xl transition cursor-pointer grid grid-cols-1 lg:grid-cols-12 ${dark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200/80"}`}>
                <div className="lg:col-span-7 p-6 sm:p-8 flex flex-col justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2 mb-3">
                      <span className="px-3.5 py-1 rounded-full bg-gradient-to-r from-blue-600 to-indigo-600 text-white text-[11px] font-extrabold">{t.topMatchLabel} • {topMatch.score}%</span>
                      <span className={`px-3 py-1 rounded-full text-[11px] font-bold capitalize ${dark ? "bg-slate-800 text-slate-300" : "bg-slate-100 text-slate-700"}`}>{topMatch.category}</span>
                      <span className="text-xs font-semibold opacity-65">📍 {topMatch.city} • {topMatch.mode}</span>
                    </div>
                    <h2 className="text-xl sm:text-2xl font-black mb-1">{lang === "en" ? topMatch.titleEn : topMatch.titleSq}</h2>
                    <div className="text-sm font-bold text-indigo-600 dark:text-indigo-400 mb-3">{lang === "en" ? topMatch.orgEn : topMatch.orgSq}</div>
                    <p className={`text-sm mb-4 ${dark ? "text-slate-300" : "text-slate-600"}`}>{lang === "en" ? topMatch.descEn : topMatch.descSq}</p>
                    <div className="flex flex-wrap items-center gap-2 mb-5">
                      <span className="text-xs font-bold opacity-70">{t.whyMatched}</span>
                      {(lang === "en" ? topMatch.reasonsEn : topMatch.reasonsSq).map((r) => (
                        <span key={r} className="px-3 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 text-[11px] font-bold">✓ {r}</span>
                      ))}
                    </div>
                  </div>
                  <div className="flex items-center justify-between pt-4 border-t border-slate-500/15">
                    <div>
                      <div className="font-mono text-lg font-extrabold text-emerald-600 dark:text-emerald-400">{lang === "en" ? topMatch.payLabelEn : topMatch.payLabelSq}</div>
                      <div className="text-xs opacity-60">⏳ {topMatch.daysLeft} {t.daysLeft}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <button type="button" onClick={(e) => toggleSave(topMatch.id, e)} className={`w-10 h-10 rounded-full border flex items-center justify-center text-sm font-bold transition ${dark ? "bg-slate-800 border-slate-700" : "bg-slate-50 border-slate-200 hover:bg-slate-100"}`}>{savedIds.includes(topMatch.id) ? "♥" : "♡"}</button>
                      <button type="button" onClick={(e) => { e.stopPropagation(); setActiveModalOpp(topMatch); }} className="px-6 py-2.5 rounded-full bg-slate-900 hover:bg-blue-700 text-white text-xs font-extrabold shadow-md transition">{appliedIds.includes(topMatch.id) ? t.appliedBadge : t.applyBtn}</button>
                    </div>
                  </div>
                </div>
                <div className="lg:col-span-5 relative min-h-[250px] bg-slate-900">
                  <img src={topMatch.imageUrl} alt={topMatch.titleEn} className="w-full h-full object-cover" />
                  <div className="absolute inset-0 bg-gradient-to-t from-slate-950/75 via-transparent to-transparent" />
                  <span className="absolute top-3.5 left-3.5 px-3 py-1 rounded-full bg-slate-950/80 text-sky-300 text-[11px] font-bold">📷 {lang === "en" ? topMatch.workplaceEn : topMatch.workplaceSq}</span>
                  <span className="absolute top-3.5 right-3.5 px-3 py-1 rounded-full bg-slate-950/90 text-sky-400 font-mono text-xs font-extrabold border border-sky-400/40">{topMatch.score}%</span>
                </div>
              </section>
            )}

            <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {gridCards.map((opp) => (
                <article key={opp.id} onClick={() => setActiveModalOpp(opp)} className={`rounded-[24px] border overflow-hidden flex flex-col justify-between shadow-sm hover:shadow-xl hover:-translate-y-1 transition cursor-pointer ${dark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200/80"}`}>
                  <div>
                    <div className="relative h-44 bg-slate-900">
                      <img src={opp.imageUrl} alt={opp.titleEn} className="w-full h-full object-cover" />
                      <div className="absolute inset-0 bg-gradient-to-t from-slate-950/80 via-transparent to-transparent" />
                      <span className="absolute top-3 left-3 max-w-[72%] truncate px-2.5 py-1 rounded-full bg-slate-950/80 text-sky-300 text-[10px] font-bold">📷 {lang === "en" ? opp.workplaceEn : opp.workplaceSq}</span>
                      <span className="absolute top-3 right-3 px-2.5 py-1 rounded-full bg-slate-950/90 text-sky-400 font-mono text-[11px] font-bold border border-sky-400/30">{opp.score}%</span>
                      <div className="absolute bottom-2.5 left-3 right-3 flex items-center justify-between">
                        <span className="px-2.5 py-0.5 rounded-full bg-white/95 text-slate-900 text-[10px] font-bold">{opp.topic}</span>
                        <span className="px-2.5 py-0.5 rounded-full bg-slate-950/80 text-white text-[9px] font-bold uppercase">{opp.category}</span>
                      </div>
                    </div>
                    <div className="p-5">
                      <div className="text-xs font-bold text-indigo-600 dark:text-indigo-400 mb-1 truncate">{lang === "en" ? opp.orgEn : opp.orgSq}</div>
                      <h3 className="font-extrabold text-base mb-1.5 line-clamp-2">{lang === "en" ? opp.titleEn : opp.titleSq}</h3>
                      <p className={`text-xs line-clamp-2 ${dark ? "text-slate-400" : "text-slate-500"}`}>{lang === "en" ? opp.descEn : opp.descSq}</p>
                    </div>
                  </div>
                  <div className={`px-5 py-3.5 border-t flex items-center justify-between ${dark ? "bg-slate-950/40 border-slate-800" : "bg-slate-50 border-slate-100"}`}>
                    <div>
                      <div className="font-mono text-xs font-extrabold text-emerald-600 dark:text-emerald-400">{lang === "en" ? opp.payLabelEn : opp.payLabelSq}</div>
                      <div className="text-[11px] opacity-60">{opp.city} • {opp.daysLeft} {t.daysLeft}</div>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <button type="button" onClick={(e) => toggleSave(opp.id, e)} className={`w-8 h-8 rounded-full border flex items-center justify-center text-xs font-bold ${dark ? "bg-slate-800 border-slate-700" : "bg-white border-slate-200"}`}>{savedIds.includes(opp.id) ? "♥" : "♡"}</button>
                      <button type="button" onClick={(e) => { e.stopPropagation(); setActiveModalOpp(opp); }} className="px-3.5 py-1.5 rounded-full bg-slate-900 hover:bg-blue-700 text-white text-[11px] font-extrabold transition">{appliedIds.includes(opp.id) ? t.appliedBadge : t.applyBtn}</button>
                    </div>
                  </div>
                </article>
              ))}
            </section>
          </main>

          {activeModalOpp && (
            <div onClick={() => setActiveModalOpp(null)} className="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-sm flex items-center justify-center p-4">
              <div onClick={(e) => e.stopPropagation()} className={`animate-enter rounded-[28px] max-w-xl w-full overflow-hidden shadow-2xl max-h-[90vh] overflow-y-auto border ${dark ? "bg-slate-900 border-slate-800 text-white" : "bg-white border-slate-200 text-slate-900"}`}>
                <div className="relative h-52 bg-slate-900">
                  <img src={activeModalOpp.imageUrl} alt={activeModalOpp.titleEn} className="w-full h-full object-cover" />
                  <div className="absolute inset-0 bg-gradient-to-t from-slate-950/90 via-slate-950/30 to-transparent" />
                  <button type="button" onClick={() => setActiveModalOpp(null)} className="absolute top-4 right-4 w-8 h-8 rounded-full bg-slate-950/80 text-white text-xs font-bold">✕</button>
                  <div className="absolute bottom-4 left-6 right-6">
                    <span className="px-3 py-0.5 rounded-full bg-sky-400 text-slate-950 text-[10px] font-extrabold uppercase">{activeModalOpp.category} • {activeModalOpp.city}</span>
                    <h2 className="text-xl font-extrabold text-white mt-1">{lang === "en" ? activeModalOpp.titleEn : activeModalOpp.titleSq}</h2>
                  </div>
                </div>
                <div className="p-6 space-y-4">
                  <div className="flex justify-between items-center pb-3 border-b border-slate-500/15">
                    <span className="text-sm font-bold text-indigo-600 dark:text-indigo-400">{lang === "en" ? activeModalOpp.orgEn : activeModalOpp.orgSq}</span>
                    <span className="font-mono text-sm font-extrabold text-emerald-600 dark:text-emerald-400">{lang === "en" ? activeModalOpp.payLabelEn : activeModalOpp.payLabelSq}</span>
                  </div>
                  <p className={`text-sm ${dark ? "text-slate-300" : "text-slate-600"}`}>{lang === "en" ? activeModalOpp.descEn : activeModalOpp.descSq}</p>
                  <div className={`p-4 rounded-2xl space-y-2 ${dark ? "bg-slate-800" : "bg-slate-50"}`}>
                    <div className="text-xs font-extrabold uppercase opacity-60">{t.modalPerks}</div>
                    {(lang === "en" ? activeModalOpp.bulletsEn : activeModalOpp.bulletsSq).map((b, i) => <div key={i} className="text-xs font-medium">✓ {b}</div>)}
                    <div className="text-xs pt-1 text-blue-600 dark:text-blue-400 font-bold">Recommended Course: {activeModalOpp.course}</div>
                  </div>
                  <div className="flex justify-end gap-2 pt-2">
                    <button type="button" onClick={(e) => toggleSave(activeModalOpp.id, e)} className={`px-5 py-2.5 rounded-full text-xs font-bold ${dark ? "bg-slate-800" : "bg-slate-100"}`}>{savedIds.includes(activeModalOpp.id) ? t.modalSaved : t.modalSave}</button>
                    <button type="button" onClick={(e) => applyToOpp(activeModalOpp, e)} className="px-6 py-2.5 rounded-full bg-slate-900 hover:bg-blue-700 text-white text-xs font-extrabold">{appliedIds.includes(activeModalOpp.id) ? t.modalAppliedDone : t.modalApplyNow}</button>
                  </div>
                </div>
              </div>
            </div>
          )}

          <div className="fixed bottom-5 right-5 z-40">
            {aiOpen ? (
              <div className={`animate-enter w-[320px] sm:w-[350px] rounded-3xl border shadow-2xl overflow-hidden flex flex-col ${dark ? "bg-slate-900 border-slate-800 text-white" : "bg-white border-slate-200 text-slate-900"}`}>
                <div className="px-4 py-3 bg-slate-900 text-white flex items-center justify-between">
                  <div className="flex items-center gap-2"><GenieLogo size="sm" showWordmark={false} dark /><span className="font-extrabold text-xs">{t.chatTitle}</span></div>
                  <button type="button" onClick={() => setAiOpen(false)} className="w-7 h-7 rounded-full bg-white/15 text-xs font-bold">✕</button>
                </div>
                <div className={`p-3.5 h-52 overflow-y-auto space-y-2.5 text-xs ${dark ? "bg-slate-950/60" : "bg-slate-50"}`}>
                  {chatMessages.map((m, idx) => (
                    <div key={idx} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                      <div className={`max-w-[85%] px-3.5 py-2 rounded-2xl whitespace-pre-line leading-relaxed ${m.role === "user" ? "bg-blue-600 text-white font-semibold" : dark ? "bg-slate-800 text-slate-100 border border-slate-700" : "bg-white text-slate-800 border border-slate-200/80"}`}>{m.text}</div>
                    </div>
                  ))}
                  {chatTyping && <div className="text-[11px] font-bold text-blue-600 animate-pulse">Preparing response...</div>}
                  <div ref={chatEndRef} />
                </div>
                <div className="px-3 py-2 border-t border-slate-500/15 flex gap-1.5 overflow-x-auto">
                  {t.chatChips.map((chip) => (
                    <button key={chip} type="button" onClick={() => handleSendChat(chip)} className="px-2.5 py-1 rounded-full bg-blue-500/10 text-blue-700 dark:text-blue-300 text-[10px] font-bold whitespace-nowrap">{chip}</button>
                  ))}
                </div>
                <form onSubmit={(e) => { e.preventDefault(); handleSendChat(); }} className="p-2.5 border-t border-slate-500/15 flex gap-1.5">
                  <input type="text" value={chatInput} onChange={(e) => setChatInput(e.target.value)} placeholder={t.chatPlaceholder} className={`flex-1 px-3.5 py-2 rounded-full text-xs font-semibold focus:outline-none ${dark ? "bg-slate-800 text-white" : "bg-slate-100 text-slate-900"}`} />
                  <button type="submit" disabled={chatTyping} className="px-3.5 py-2 rounded-full bg-slate-900 text-white text-xs font-bold hover:bg-blue-600 transition">→</button>
                </form>
              </div>
            ) : (
              <button type="button" onClick={() => setAiOpen(true)} className="px-4 py-2.5 rounded-full bg-slate-900 hover:bg-blue-700 text-white font-extrabold text-xs shadow-2xl flex items-center gap-2 transition hover:scale-105">
                <GenieLogo size="sm" showWordmark={false} dark />
                <span>{t.chatTitle}</span>
              </button>
            )}
          </div>
        </div>
      );
    }

    const root = ReactDOM.createRoot(document.getElementById("root"));
    root.render(<App />);
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def serve_home():
    return HTMLResponse(content=HTML_TEMPLATE)


if __name__ == "__main__":
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
