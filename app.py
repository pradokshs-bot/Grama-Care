
import os
import re
import json
import sqlite3
import math
from functools import wraps
from flask import (
    Flask, render_template, request, jsonify,
    render_template_string, redirect, session, url_for
)
from urllib.request import Request, urlopen
from urllib.parse import urlencode, quote
from werkzeug.security import check_password_hash, generate_password_hash
from database import create_tables, get_db_connection


# =====================================================
# FLASK CONFIGURATION
# =====================================================
app = Flask(__name__)

app.secret_key = os.environ.get("GRAMACARE_SECRET_KEY")

if not app.secret_key:
    raise RuntimeError(
        "Please set the GRAMACARE_SECRET_KEY environment variable."
    )

create_tables()


# =====================================================
# COMMON FUNCTIONS
# =====================================================

def fetch_json(url, params=None, timeout=30):
    if params:
        url += ("&" if "?" in url else "?") + urlencode(params)

    req = Request(
        url,
        headers={"User-Agent": "GramaCareStudentProject/1.0"}
    )

    with urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def valid_coordinates(latitude, longitude):
    return (
        math.isfinite(latitude)
        and math.isfinite(longitude)
        and -90 <= latitude <= 90
        and -180 <= longitude <= 180
    )


def calculate_distance(lat1, lon1, lat2, lon2):
    """Calculate straight-line distance in kilometres."""
    earth_radius = 6371

    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(delta_lon / 2) ** 2
    )

    a = max(0, min(1, a))

    return earth_radius * 2 * math.atan2(
        math.sqrt(a), math.sqrt(1 - a)
    )


def get_road_route(start_lat, start_lon, end_lat, end_lon):
    """Get a driving route from OSRM."""
    route_url = (
        "https://router.project-osrm.org/route/v1/driving/"
        f"{start_lon},{start_lat};{end_lon},{end_lat}"
    )

    data = fetch_json(
        route_url,
        {
            "overview": "full",
            "geometries": "geojson",
            "steps": "false"
        },
        timeout=20
    )

    routes = data.get("routes", [])

    if not routes:
        return None

    route = routes[0]

    return {
        "distance_km": round(route["distance"] / 1000, 2),
        "duration_minutes": round(route["duration"] / 60),
        "geometry": route["geometry"]
    }


# =====================================================
# AUTHENTICATION DECORATORS
# =====================================================

def admin_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "admin_id" not in session:
            return redirect("/admin/login")
        return function(*args, **kwargs)
    return wrapper


def driver_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "driver_id" not in session:
            return redirect("/driver/login")
        return function(*args, **kwargs)
    return wrapper


def doctor_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "doctor_id" not in session:
            return redirect("/doctor/login")
        return function(*args, **kwargs)
    return wrapper


# =====================================================
# HOME PAGE
# =====================================================

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/ambulance")
def ambulance():
    return render_template("ambulance.html")


@app.route("/hospitals")
def hospitals():
    return render_template("hospitals.html")


@app.route("/google-hospitals")
def google_hospitals():
    place = request.args.get("place", "").strip()
    search_query = f"Hospitals near {place}" if place else "Hospitals near me"

    google_url = (
        "https://www.google.com/maps/search/"
        "?api=1&query=" + quote(search_query)
    )

    return redirect(google_url)


# =====================================================
# HEALTH GUIDE
# =====================================================

@app.route("/health-guide")
def health_guide():
    return render_template("health_chatbot.html")


@app.route("/api/health-chat", methods=["POST"])
def health_chat():
    data = request.get_json(silent=True) or {}

    message = str(
        data.get("message")
        or data.get("question")
        or data.get("text")
        or ""
    ).strip()

    language = str(data.get("language", "en")).lower()

    if language not in ("en", "kn", "hi"):
        language = "en"

    if not message:
        return jsonify({"error": "Please enter your question."}), 400

    if len(message) > 500:
        return jsonify({"error": "Please keep your question under 500 characters."}), 400

    text = message.casefold()

    emergency_terms = [
        "chest pain", "difficulty breathing", "trouble breathing",
        "shortness of breath", "can't breathe", "cannot breathe",
        "unconscious", "passed out", "seizure", "severe bleeding",
        "heavy bleeding", "stroke", "sudden weakness",
        "ಉಸಿರಾಟದ ತೊಂದರೆ", "ಎದೆನೋವು", "ತೀವ್ರ ರಕ್ತಸ್ರಾವ",
        "बेहोश", "सांस लेने में कठिनाई", "सीने में दर्द",
        "दौरे", "तेज रक्तस्राव", "लकवा"
    ]

    emergency = any(term in text for term in emergency_terms)

    if emergency:
        replies = {
            "en": "This may be an emergency. Call 112 now or go to the nearest hospital. Do not wait for online advice.",
            "kn": "ಇದು ತುರ್ತು ಪರಿಸ್ಥಿತಿಯಾಗಿರಬಹುದು. ಈಗಲೇ 112 ಕರೆ ಮಾಡಿ ಅಥವಾ ಹತ್ತಿರದ ಆಸ್ಪತ್ರೆಗೆ ಹೋಗಿ.",
            "hi": "यह आपातकाल हो सकता है। अभी 112 पर कॉल करें या नजदीकी अस्पताल जाएं।"
        }
        reply = replies[language]

    else:
        categories = {
            "fever": [
                "fever", "temperature", "ಜ್ವರ", "ಬಿಸಿ ಜ್ವರ", "ಬुखार", "ताप"
            ],
            "cold": [
                "cold", "runny nose", "sneezing", "ಶೀತ", "ನೆಗಡಿ",
                "ಜुकाम", "सर्दी", "नाक बहना"
            ],
            "cough": [
                "cough", "ಕೆಮ್ಮು", "ಖಾಸಿ", "खांसी"
            ],
            "headache": [
                "headache", "ತಲೆನೋವು", "ತಲೆ ನೋವು", "सिरदर्द"
            ],
            "diarrhea": [
                "diarrhea", "diarrhoea", "loose motion",
                "ಅತಿಸಾರ", "ಭೇದಿ", "दस्त", "डायरिया"
            ],
            "stomach": [
                "stomach", "stomach pain", "abdominal pain",
                "ಹೊಟ್ಟೆ", "ಹೊಟ್ಟೆನೋವು", "ಪೆಟ್ಟಿನೋವು",
                "पेट दर्द", "vomit", "vomiting", "ವಾಂತಿ", "उल्टी"
            ]
        }

        category = "general"

        for name, terms in categories.items():
            if any(term in text for term in terms):
                category = name
                break

        replies = {
            "fever": {
                "en": "For a mild fever, rest, drink enough water and monitor your temperature. Contact a doctor if fever is high, lasts more than 2–3 days or worsens. Seek urgent help for breathing difficulty, confusion or seizures. I cannot prescribe tablets or doses.",
                "kn": "ಸಾಧಾರಣ ಜ್ವರ ಇದ್ದರೆ ವಿಶ್ರಾಂತಿ ತೆಗೆದುಕೊಳ್ಳಿ, ಸಾಕಷ್ಟು ನೀರು ಕುಡಿಯಿರಿ ಮತ್ತು ತಾಪಮಾನ ಗಮನಿಸಿ. ಜ್ವರ ಹೆಚ್ಚು ಇದ್ದರೆ ಅಥವಾ 2–3 ದಿನಗಳಿಗಿಂತ ಹೆಚ್ಚು ಮುಂದುವರಿದರೆ ವೈದ್ಯರನ್ನು ಸಂಪರ್ಕಿಸಿ. ನಾನು ಮಾತ್ರೆ ಅಥವಾ ಡೋಸ್ ಸೂಚಿಸಲು ಸಾಧ್ಯವಿಲ್ಲ.",
                "hi": "हल्का बुखार होने पर आराम करें, पर्याप्त पानी पिएं और तापमान देखते रहें। बुखार तेज हो या 2–3 दिन से अधिक रहे तो डॉक्टर से संपर्क करें। मैं दवा या खुराक निर्धारित नहीं कर सकता।"
            },
            "cold": {
                "en": "For common cold symptoms, rest, drink fluids and wash your hands often. Consult a doctor if symptoms worsen, fever persists or breathing becomes difficult. Ask a doctor or pharmacist before taking medicines.",
                "kn": "ಶೀತದ ಲಕ್ಷಣಗಳಿದ್ದರೆ ವಿಶ್ರಾಂತಿ ತೆಗೆದುಕೊಳ್ಳಿ, ದ್ರವ ಪದಾರ್ಥಗಳನ್ನು ಕುಡಿಯಿರಿ ಮತ್ತು ಕೈಗಳನ್ನು ತೊಳೆಯಿರಿ. ಲಕ್ಷಣಗಳು ಹೆಚ್ಚಾದರೆ ವೈದ್ಯರನ್ನು ಸಂಪರ್ಕಿಸಿ.",
                "hi": "सर्दी में आराम करें, पर्याप्त तरल पदार्थ पिएं और हाथ धोएं। लक्षण बढ़ें या सांस लेने में कठिनाई हो तो डॉक्टर से मिलें।"
            },
            "cough": {
                "en": "For a mild cough, rest and drink fluids. Avoid smoke and dust. Seek medical advice if cough persists or is accompanied by fever, blood, chest pain or breathing difficulty. Do not start antibiotics without a doctor's prescription.",
                "kn": "ಸಾಧಾರಣ ಕೆಮ್ಮಿಗೆ ವಿಶ್ರಾಂತಿ ತೆಗೆದುಕೊಳ್ಳಿ ಮತ್ತು ದ್ರವ ಪದಾರ್ಥಗಳನ್ನು ಕುಡಿಯಿರಿ. ಹೊಗೆ ಮತ್ತು ಧೂಳನ್ನು ತಪ್ಪಿಸಿ. ಕೆಮ್ಮು ಮುಂದುವರಿದರೆ ವೈದ್ಯರನ್ನು ಸಂಪರ್ಕಿಸಿ.",
                "hi": "हल्की खांसी में आराम करें और तरल पदार्थ पिएं। धुएं और धूल से बचें। खांसी बनी रहे तो डॉक्टर से मिलें।"
            },
            "headache": {
                "en": "For a mild headache, rest in a quiet place, drink water and take a break from screens. Seek urgent care for a sudden extremely severe headache, head injury, weakness, confusion or vision loss.",
                "kn": "ಸಾಧಾರಣ ತಲೆನೋವಿಗೆ ಶಾಂತ ಸ್ಥಳದಲ್ಲಿ ವಿಶ್ರಾಂತಿ ತೆಗೆದುಕೊಳ್ಳಿ ಮತ್ತು ನೀರು ಕುಡಿಯಿರಿ. ಏಕಾಏಕಿ ತೀವ್ರ ತಲೆನೋವು ಅಥವಾ ದೃಷ್ಟಿ ಕಡಿಮೆಯಾದರೆ ತುರ್ತು ಸಹಾಯ ಪಡೆಯಿರಿ.",
                "hi": "हल्के सिरदर्द में आराम करें और पानी पिएं। अचानक बहुत तेज सिरदर्द या दृष्टि में कमी हो तो तुरंत चिकित्सा सहायता लें।"
            },
            "stomach": {
                "en": "For mild stomach discomfort, sip water, eat light food and avoid oily or spicy foods for now. Seek medical care for severe pain, persistent vomiting, blood in vomit or stool, high fever or dehydration.",
                "kn": "ಸಾಧಾರಣ ಹೊಟ್ಟೆ ಅಸ್ವಸ್ಥತೆಗೆ ಸ್ವಲ್ಪಸ್ವಲ್ಪವಾಗಿ ನೀರು ಕುಡಿಯಿರಿ ಮತ್ತು ಹಗುರವಾದ ಆಹಾರ ಸೇವಿಸಿ. ತೀವ್ರ ನೋವು ಅಥವಾ ನಿರಂತರ ವಾಂತಿ ಇದ್ದರೆ ವೈದ್ಯರನ್ನು ಸಂಪರ್ಕಿಸಿ.",
                "hi": "हल्की पेट की परेशानी में थोड़ा-थोड़ा पानी पिएं और हल्का भोजन करें। तेज दर्द या लगातार उल्टी होने पर डॉक्टर से मिलें।"
            },
            "diarrhea": {
                "en": "Drink safe fluids frequently. ORS can help replace lost fluids; prepare it exactly as directed on the packet. Seek medical care for blood in stool, severe dehydration, persistent vomiting or high fever.",
                "kn": "ಸುರಕ್ಷಿತ ದ್ರವ ಪದಾರ್ಥಗಳನ್ನು ಆಗಾಗ ಕುಡಿಯಿರಿ. ORS ಅನ್ನು ಪ್ಯಾಕೆಟ್‌ನ ಸೂಚನೆಯಂತೆ ತಯಾರಿಸಿ. ಮಲದಲ್ಲಿ ರಕ್ತ ಅಥವಾ ತೀವ್ರ ನಿರ್ಜಲೀಕರಣ ಇದ್ದರೆ ವೈದ್ಯರನ್ನು ಸಂಪರ್ಕಿಸಿ.",
                "hi": "बार-बार सुरक्षित तरल पदार्थ पिएं। ORS को पैकेट के निर्देशों के अनुसार बनाएं। मल में खून या गंभीर निर्जलीकरण हो तो डॉक्टर से मिलें।"
            },
            "general": {
                "en": "I can share general health information, not diagnose an illness. Please describe the main symptom, how long it has been present and the person's age. For medicine or dosage advice, consult a qualified doctor or pharmacist. For severe symptoms, call 112.",
                "kn": "ನಾನು ಸಾಮಾನ್ಯ ಆರೋಗ್ಯ ಮಾಹಿತಿ ಮಾತ್ರ ನೀಡಬಲ್ಲೆ. ಮುಖ್ಯ ಲಕ್ಷಣ, ಅದು ಎಷ್ಟು ದಿನಗಳಿಂದ ಇದೆ ಮತ್ತು ವ್ಯಕ್ತಿಯ ವಯಸ್ಸನ್ನು ತಿಳಿಸಿ. ಔಷಧಿ ಅಥವಾ ಡೋಸ್ ಕುರಿತು ವೈದ್ಯರನ್ನು ಸಂಪರ್ಕಿಸಿ. ತೀವ್ರ ಲಕ್ಷಣಗಳಿದ್ದರೆ 112 ಕರೆ ಮಾಡಿ.",
                "hi": "मैं केवल सामान्य स्वास्थ्य जानकारी दे सकता हूं। मुख्य लक्षण, कितने समय से है और व्यक्ति की उम्र बताएं। दवा या खुराक के लिए डॉक्टर से सलाह लें। गंभीर लक्षण होने पर 112 पर कॉल करें।"
            }
        }

        reply = replies[category][language]

    return jsonify({
        "reply": reply,
        "response": reply,
        "emergency": emergency,
        "language": language
    })


# =====================================================
# HOSPITAL SEARCH API
# =====================================================

@app.route("/api/hospitals")
def search_hospitals():
    place = request.args.get("place", "").strip()

    if not place:
        return jsonify({"error": "Enter a village, town or PIN code."}), 400

    try:
        coordinates = place.split(",")

        if len(coordinates) == 2:
            try:
                lat = float(coordinates[0].strip())
                lon = float(coordinates[1].strip())

                if not valid_coordinates(lat, lon):
                    raise ValueError()

                location_name = "Your current location"

            except ValueError:
                coordinates = None
        else:
            coordinates = None

        if coordinates is None:
            locations = fetch_json(
                "https://nominatim.openstreetmap.org/search",
                {
                    "q": place + ", India",
                    "format": "jsonv2",
                    "limit": 1,
                    "countrycodes": "in"
                },
                timeout=25
            )

            if not locations:
                return jsonify({"error": "Location not found."}), 404

            lat = float(locations[0]["lat"])
            lon = float(locations[0]["lon"])
            location_name = locations[0]["display_name"]

        query = f"""
        [out:json][timeout:30];
        (
          node["amenity"~"^(hospital|clinic|doctors)$"](around:10000,{lat},{lon});
          way["amenity"~"^(hospital|clinic|doctors)$"](around:10000,{lat},{lon});
          relation["amenity"~"^(hospital|clinic|doctors)$"](around:10000,{lat},{lon});
          node["healthcare"~"^(hospital|clinic|centre|doctor)$"](around:10000,{lat},{lon});
          way["healthcare"~"^(hospital|clinic|centre|doctor)$"](around:10000,{lat},{lon});
          relation["healthcare"~"^(hospital|clinic|centre|doctor)$"](around:10000,{lat},{lon});
        );
        out center tags;
        """

        servers = [
            "https://overpass.kumi.systems/api/interpreter",
            "https://overpass.private.coffee/api/interpreter",
            "https://overpass-api.de/api/interpreter"
        ]

        results = None

        for server in servers:
            try:
                results = fetch_json(server, {"data": query}, timeout=45)
                break
            except Exception as error:
                app.logger.warning("Overpass server failed: %s", error)

        if results is None:
            return jsonify({
                "error": "Hospital data service is temporarily unavailable. Try Google Maps."
            }), 503

        facilities = []
        seen = set()

        for item in results.get("elements", []):
            tags = item.get("tags", {})
            name = tags.get("name") or tags.get("name:en")

            if not name:
                continue

            center = item.get("center") or {}
            item_lat = item.get("lat", center.get("lat"))
            item_lon = item.get("lon", center.get("lon"))

            if item_lat is None or item_lon is None:
                continue

            unique_key = (item.get("type"), item.get("id"))

            if unique_key in seen:
                continue

            seen.add(unique_key)

            facilities.append({
                "name": name,
                "type": tags.get("amenity", tags.get("healthcare", "healthcare")),
                "address": ", ".join(filter(None, [
                    tags.get("addr:street"),
                    tags.get("addr:city") or tags.get("addr:suburb")
                ])) or "Address not listed",
                "lat": item_lat,
                "lon": item_lon,
                "map_url": f"https://www.openstreetmap.org/?mlat={item_lat}&mlon={item_lon}"
            })

        return jsonify({
            "location": location_name,
            "center": {"lat": lat, "lon": lon},
            "total": len(facilities),
            "hospitals": facilities
        })

    except Exception:
        app.logger.exception("Hospital search failed")
        return jsonify({"error": "Hospital search is temporarily unavailable."}), 503


# =====================================================
# DOCTOR REGISTRATION
# =====================================================

@app.route("/doctor/register", methods=["GET", "POST"])
def doctor_register():
    if request.method == "GET":
        return render_template("doctor_register.html")

    name = request.form.get("name", "").strip()
    specialization = request.form.get("specialization", "").strip()
    qualification = request.form.get("qualification", "").strip()
    registration_number = request.form.get("registration_number", "").strip()
    phone = request.form.get("phone", "").strip()
    village = request.form.get("village", "").strip()
    availability = request.form.get("availability", "").strip()
    visiting_date = request.form.get("visiting_date", "").strip()
    visiting_time = request.form.get("visiting_time", "").strip()
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    if not all([
        name, specialization, qualification, registration_number,
        phone, village, availability, visiting_date, visiting_time,
        username, password, confirm_password
    ]):
        return "Please fill in all required fields.", 400

    if not re.fullmatch(r"[0-9]{10}", phone):
        return "Please enter a valid 10-digit phone number.", 400

    if not re.fullmatch(r"[A-Za-z0-9_]{4,30}", username):
        return "Username must be 4–30 characters using letters, numbers or underscores.", 400

    if len(password) < 8:
        return "Password must contain at least 8 characters.", 400

    if password != confirm_password:
        return "Passwords do not match.", 400

    if availability not in ["Available", "Not Available"]:
        return "Please select a valid availability.", 400

    conn = get_db_connection()

    try:
        conn.execute("""
            INSERT INTO doctors (
                name, specialization, qualification, registration_number,
                phone, village, visiting_date, visiting_time,
                status, availability, username, password_hash
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?, ?, ?)
        """, (
            name, specialization, qualification, registration_number,
            phone, village, visiting_date, visiting_time,
            availability, username, generate_password_hash(password)
        ))

        conn.commit()

        return render_template_string("""
        <div style="font-family:Arial;text-align:center;padding:40px">
            <h2>Registration Submitted!</h2>
            <p>Your doctor account is waiting for admin approval.</p>
            <p>After approval, log in using your username and password.</p>
            <a href="/doctor/login">Doctor Login</a><br><br>
            <a href="/">Back to Home</a>
        </div>
        """)

    except sqlite3.IntegrityError:
        return "This username or medical registration number is already registered.", 409

    except Exception:
        app.logger.exception("Doctor registration failed")
        return "Registration failed. Please try again later.", 500

    finally:
        conn.close()


# =====================================================
# PUBLIC DOCTOR DIRECTORY
# =====================================================

@app.route("/doctors")
def doctors():
    village = request.args.get("village", "").strip()
    conn = get_db_connection()

    try:
        if village:
            doctor_list = conn.execute("""
                SELECT id, name, specialization, qualification,
                       phone, village, visiting_date, visiting_time,
                       availability
                FROM doctors
                WHERE status = 'Approved' AND village LIKE ?
                ORDER BY name
            """, (f"%{village}%",)).fetchall()
        else:
            doctor_list = conn.execute("""
                SELECT id, name, specialization, qualification,
                       phone, village, visiting_date, visiting_time,
                       availability
                FROM doctors
                WHERE status = 'Approved'
                ORDER BY name
            """).fetchall()
    finally:
        conn.close()

    return render_template(
        "doctors.html",
        doctors=doctor_list,
        village=village
    )


# =====================================================
# AMBULANCE REGISTRATION
# =====================================================

@app.route("/ambulance/register", methods=["GET", "POST"])
def ambulance_register():
    if request.method == "GET":
        return render_template("ambulance_register.html")

    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    village = request.form.get("village", "").strip()
    vehicle_number = request.form.get("vehicle_number", "").strip()
    ambulance_type = request.form.get("ambulance_type", "").strip()
    availability = request.form.get("availability", "").strip()
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")
    consent = request.form.get("consent")

    if not all([name, phone, village, username, password, confirm_password]):
        return "Please fill in all required fields.", 400

    if not re.fullmatch(r"[0-9]{10}", phone):
        return "Please enter a valid 10-digit phone number.", 400

    if not re.fullmatch(r"[A-Za-z0-9_]{4,30}", username):
        return "Username must be 4–30 characters.", 400

    if len(password) < 8:
        return "Password must contain at least 8 characters.", 400

    if password != confirm_password:
        return "Passwords do not match.", 400

    if not consent:
        return "Public location sharing consent is required.", 400

    if ambulance_type not in [
        "Basic Life Support", "Advanced Life Support", "Patient Transport"
    ]:
        return "Please select a valid ambulance type.", 400

    if availability not in ["Available", "Unavailable"]:
        return "Invalid availability selection.", 400

    conn = get_db_connection()

    try:
        conn.execute("""
            INSERT INTO ambulance_drivers (
                name, phone, village, vehicle_number,
                ambulance_type, availability, status,
                registration_method, consent, username, password_hash
            )
            VALUES (?, ?, ?, ?, ?, ?, 'Pending', 'Self', 1, ?, ?)
        """, (
            name, phone, village, vehicle_number,
            ambulance_type, availability, username,
            generate_password_hash(password)
        ))

        conn.commit()

        return render_template_string("""
        <div style="font-family:Arial;text-align:center;padding:40px">
            <h2>Registration Submitted!</h2>
            <p>Your ambulance registration is pending admin approval.</p>
            <a href="/driver/login">Driver Login</a><br><br>
            <a href="/ambulance">Back to Ambulance Page</a>
        </div>
        """)

    except sqlite3.IntegrityError:
        return "This username is already registered.", 409

    except Exception:
        app.logger.exception("Ambulance registration failed")
        return "Registration failed. Please try again later.", 500

    finally:
        conn.close()


# =====================================================
# PUBLIC AMBULANCE DIRECTORY
# =====================================================

@app.route("/ambulance/drivers")
def ambulance_drivers():
    village = request.args.get("village", "").strip()
    conn = get_db_connection()

    try:
        if village:
            drivers = conn.execute("""
                SELECT id, name, phone, village, vehicle_number, ambulance_type
                FROM ambulance_drivers
                WHERE status = 'Approved'
                AND consent = 1
                AND availability = 'Available'
                AND village LIKE ?
                ORDER BY village, name
            """, (f"%{village}%",)).fetchall()
        else:
            drivers = conn.execute("""
                SELECT id, name, phone, village, vehicle_number, ambulance_type
                FROM ambulance_drivers
                WHERE status = 'Approved'
                AND consent = 1
                AND availability = 'Available'
                ORDER BY village, name
            """).fetchall()
    finally:
        conn.close()

    return render_template(
        "ambulance_drivers.html",
        drivers=drivers,
        village=village
    )


# =====================================================
# DRIVER LOGIN
# =====================================================

@app.route("/driver/login", methods=["GET", "POST"])
def driver_login():
    if request.method == "GET":
        if "driver_id" in session:
            return redirect("/driver/dashboard")

        return render_template_string("""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Driver Login | GramaCare</title>
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <style>
                body {font-family:Arial;background:#f0f7f4;padding:30px 15px}
                .box {max-width:420px;margin:50px auto;background:white;padding:30px;border-radius:15px}
                h2 {color:#16865d;text-align:center}
                input {width:100%;padding:13px;margin:10px 0;box-sizing:border-box}
                button {width:100%;padding:13px;background:#16865d;color:white;border:0;border-radius:7px}
                a {color:#16865d;text-decoration:none}
            </style>
        </head>
        <body>
            <div class="box">
                <h2>Ambulance Driver Login</h2>
                <form method="POST">
                    <input name="username" placeholder="Username" required>
                    <input name="password" type="password" placeholder="Password" required>
                    <button type="submit">Login</button>
                </form>
                <p>Not registered? <a href="/ambulance/register">Register here</a></p>
                <a href="/ambulance">Back to Ambulance Page</a>
            </div>
        </body>
        </html>
        """)

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    conn = get_db_connection()

    try:
        driver = conn.execute("""
            SELECT * FROM ambulance_drivers WHERE username = ?
        """, (username,)).fetchone()
    finally:
        conn.close()

    if not driver or not driver["password_hash"]:
        return "Invalid username or password. <a href='/driver/login'>Try again</a>", 401

    if not check_password_hash(driver["password_hash"], password):
        return "Invalid username or password. <a href='/driver/login'>Try again</a>", 401

    if driver["status"] != "Approved":
        return "Your registration is pending admin approval.", 403

    session.clear()
    session["driver_id"] = driver["id"]
    session["driver_name"] = driver["name"]

    return redirect("/driver/dashboard")


# =====================================================
# DRIVER DASHBOARD
# =====================================================

@app.route("/driver/dashboard")
@driver_required
def driver_dashboard():
    conn = get_db_connection()

    try:
        driver = conn.execute("""
            SELECT id, name, phone, village, vehicle_number,
                   ambulance_type, availability, status, consent
            FROM ambulance_drivers WHERE id = ?
        """, (session["driver_id"],)).fetchone()
    finally:
        conn.close()

    if not driver or driver["status"] != "Approved":
        session.pop("driver_id", None)
        session.pop("driver_name", None)
        return redirect("/driver/login")

    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Driver Dashboard | GramaCare</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {font-family:Arial;background:#f0f7f4;margin:0;padding:20px}
            .box {max-width:600px;margin:25px auto;background:white;padding:25px;border-radius:15px}
            h2 {color:#16865d}
            .details,#status {background:#f4f8f6;padding:15px;border-radius:10px;line-height:1.8}
            button {padding:13px 18px;border:0;border-radius:7px;color:white;margin:6px;cursor:pointer}
            #start {background:#16865d}
            #stop {background:#d9534f}
            a {color:#16865d;text-decoration:none}
            .warning {background:#fff3cd;padding:12px;border-radius:8px}
        </style>
    </head>
    <body>
        <div class="box">
            <h2>Welcome, {{ driver["name"] }}</h2>
            <p>GramaCare Ambulance Driver Dashboard</p>

            <div class="details">
                <b>Village:</b> {{ driver["village"] }}<br>
                <b>Vehicle:</b> {{ driver["vehicle_number"] or "Not provided" }}<br>
                <b>Ambulance type:</b> {{ driver["ambulance_type"] }}<br>
                <b>Availability:</b> {{ driver["availability"] }}<br>
                <b>Approval:</b> {{ driver["status"] }}
            </div>

            <h3>Live GPS Location Sharing</h3>
            <p class="warning">Location sharing starts only when you press Start. Keep this page open while sharing.</p>

            <button id="start" onclick="startSharing()">Start Sharing Location</button>
            <button id="stop" onclick="stopSharing()">Stop Sharing</button>
            <div id="status">Location sharing is stopped.</div>

            <p><a href="/ambulance">Ambulance Page</a></p>
            <form method="POST" action="/driver/logout">
                <button style="background:#555" type="submit">Logout</button>
            </form>
        </div>

        <script>
            let watchId = null;
            const statusBox = document.getElementById("status");

            async function sendPosition(position) {
                try {
                    const response = await fetch("/api/driver/location/update", {
                        method: "POST",
                        headers: {"Content-Type": "application/json"},
                        credentials: "same-origin",
                        body: JSON.stringify({
                            latitude: position.coords.latitude,
                            longitude: position.coords.longitude
                        })
                    });

                    const data = await response.json();
                    if (!response.ok) throw new Error(data.error || "Update failed.");

                    statusBox.textContent =
                        "Location sharing ACTIVE. GPS accuracy: "
                        + Math.round(position.coords.accuracy) + " metres.";
                } catch (error) {
                    statusBox.textContent = error.message;
                }
            }

            function startSharing() {
                if (!navigator.geolocation) {
                    statusBox.textContent = "GPS is not supported.";
                    return;
                }
                if (watchId !== null) return;

                statusBox.textContent = "Requesting GPS permission...";

                watchId = navigator.geolocation.watchPosition(
                    sendPosition,
                    function(error) {
                        statusBox.textContent = "GPS error: " + error.message;
                        watchId = null;
                    },
                    {enableHighAccuracy:true, maximumAge:5000, timeout:20000}
                );
            }

            async function stopSharing() {
                if (watchId !== null) {
                    navigator.geolocation.clearWatch(watchId);
                    watchId = null;
                }

                try {
                    const response = await fetch("/api/driver/location/stop", {
                        method:"POST",
                        credentials:"same-origin"
                    });
                    const data = await response.json();
                    if (!response.ok) throw new Error(data.error || "Could not stop.");

                    statusBox.textContent = "Location sharing has been stopped.";
                } catch (error) {
                    statusBox.textContent = error.message;
                }
            }
        </script>
    </body>
    </html>
    """, driver=driver)


# =====================================================
# DRIVER LOGOUT
# =====================================================

@app.route("/driver/logout", methods=["POST"])
@driver_required
def driver_logout():
    conn = get_db_connection()

    try:
        conn.execute("""
            UPDATE provider_tracking
            SET latitude = NULL,
                longitude = NULL,
                is_sharing = 0,
                updated_at = NULL
            WHERE provider_type = 'ambulance'
            AND provider_id = ?
        """, (session["driver_id"],))

        conn.commit()
    finally:
        conn.close()

    session.pop("driver_id", None)
    session.pop("driver_name", None)

    return redirect("/driver/login")


# =====================================================
# DOCTOR LOGIN
# =====================================================

@app.route("/doctor/login", methods=["GET", "POST"])
def doctor_login():
    if request.method == "GET":
        if "doctor_id" in session:
            return redirect("/doctor/dashboard")

        return render_template_string("""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Doctor Login | GramaCare</title>
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <style>
                body {font-family:Arial;background:#f0f7f4;padding:30px 15px}
                .box {max-width:420px;margin:50px auto;background:white;padding:30px;border-radius:15px}
                h2 {color:#16865d;text-align:center}
                input {width:100%;padding:13px;margin:10px 0;box-sizing:border-box}
                button {width:100%;padding:13px;background:#16865d;color:white;border:0;border-radius:7px}
                a {color:#16865d;text-decoration:none}
            </style>
        </head>
        <body>
            <div class="box">
                <h2>Doctor Login</h2>
                <form method="POST">
                    <input name="username" placeholder="Username" required>
                    <input name="password" type="password" placeholder="Password" required>
                    <button type="submit">Login</button>
                </form>
                <p>Not registered? <a href="/doctor/register">Register here</a></p>
                <a href="/">Back to Home</a>
            </div>
        </body>
        </html>
        """)

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    conn = get_db_connection()

    try:
        doctor = conn.execute("""
            SELECT id, name, username, password_hash, status
            FROM doctors WHERE username = ?
        """, (username,)).fetchone()
    finally:
        conn.close()

    if (
        not doctor
        or not doctor["password_hash"]
        or not check_password_hash(doctor["password_hash"], password)
    ):
        return "Invalid username or password. <a href='/doctor/login'>Try again</a>", 401

    if doctor["status"] != "Approved":
        return "Your doctor registration is waiting for admin approval.", 403

    session.clear()
    session["doctor_id"] = doctor["id"]
    session["doctor_name"] = doctor["name"]

    return redirect("/doctor/dashboard")


# =====================================================
# DOCTOR DASHBOARD
# =====================================================

@app.route("/doctor/dashboard")
@doctor_required
def doctor_dashboard():
    conn = get_db_connection()

    try:
        doctor = conn.execute("""
            SELECT id, name, specialization, qualification,
                   phone, village, visiting_date, visiting_time,
                   availability, status
            FROM doctors WHERE id = ?
        """, (session["doctor_id"],)).fetchone()
    finally:
        conn.close()

    if not doctor or doctor["status"] != "Approved":
        session.pop("doctor_id", None)
        session.pop("doctor_name", None)
        return redirect("/doctor/login")

    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Doctor Dashboard | GramaCare</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {font-family:Arial;background:#f0f7f4;margin:0;padding:20px}
            .box {max-width:650px;margin:25px auto;background:white;padding:25px;border-radius:15px}
            h2 {color:#16865d}
            .details,#status {background:#f4f8f6;padding:15px;border-radius:10px;line-height:1.9}
            button {padding:13px 18px;border:0;border-radius:7px;color:white;margin:6px;cursor:pointer}
            #start {background:#16865d}
            #stop {background:#d9534f}
            a {color:#16865d;text-decoration:none}
            .warning {background:#fff3cd;padding:12px;border-radius:8px}
        </style>
    </head>
    <body>
        <div class="box">
            <h2>Welcome, {{ doctor["name"] }}</h2>
            <p>GramaCare Doctor Dashboard</p>

            <div class="details">
                <b>Specialization:</b> {{ doctor["specialization"] }}<br>
                <b>Qualification:</b> {{ doctor["qualification"] }}<br>
                <b>Village:</b> {{ doctor["village"] }}<br>
                <b>Phone:</b> {{ doctor["phone"] }}<br>
                <b>Availability:</b> {{ doctor["availability"] }}<br>
                <b>Visiting Date:</b> {{ doctor["visiting_date"] }}<br>
                <b>Visiting Time:</b> {{ doctor["visiting_time"] }}<br>
                <b>Approval:</b> {{ doctor["status"] }}
            </div>

            <h3>Live GPS Location Sharing</h3>
            <p class="warning">
                Your location is shared with patients only after you press
                Start Sharing Location. Keep this dashboard open while sharing.
            </p>

            <button id="start" onclick="startSharing()">Start Sharing Location</button>
            <button id="stop" onclick="stopSharing()">Stop Sharing</button>
            <div id="status">Location sharing is stopped.</div>

            <p><a href="/doctors">View Doctor Directory</a></p>

            <form method="POST" action="/doctor/logout">
                <button style="background:#555">Logout</button>
            </form>
        </div>

        <script>
            let watchId = null;
            const statusBox = document.getElementById("status");

            async function sendPosition(position) {
                try {
                    const response = await fetch("/api/doctor/location/update", {
                        method:"POST",
                        headers:{"Content-Type":"application/json"},
                        credentials:"same-origin",
                        body:JSON.stringify({
                            latitude:position.coords.latitude,
                            longitude:position.coords.longitude
                        })
                    });

                    const data = await response.json();
                    if (!response.ok) throw new Error(data.error || "Update failed.");

                    statusBox.textContent =
                        "Location sharing ACTIVE. GPS accuracy: "
                        + Math.round(position.coords.accuracy) + " metres.";
                } catch(error) {
                    statusBox.textContent = error.message;
                }
            }

            function startSharing() {
                if (!navigator.geolocation) {
                    statusBox.textContent = "GPS is not supported.";
                    return;
                }
                if (watchId !== null) return;

                statusBox.textContent = "Requesting GPS permission...";

                watchId = navigator.geolocation.watchPosition(
                    sendPosition,
                    function(error) {
                        statusBox.textContent = "GPS error: " + error.message;
                        watchId = null;
                    },
                    {enableHighAccuracy:true, maximumAge:5000, timeout:20000}
                );
            }

            async function stopSharing() {
                if (watchId !== null) {
                    navigator.geolocation.clearWatch(watchId);
                    watchId = null;
                }

                try {
                    const response = await fetch("/api/doctor/location/stop", {
                        method:"POST",
                        credentials:"same-origin"
                    });
                    const data = await response.json();
                    if (!response.ok) throw new Error(data.error || "Could not stop.");

                    statusBox.textContent = "Location sharing has been stopped.";
                } catch(error) {
                    statusBox.textContent = error.message;
                }
            }
        </script>
    </body>
    </html>
    """, doctor=doctor)


# =====================================================
# DOCTOR GPS UPDATE API
# =====================================================

@app.route("/api/doctor/location/update", methods=["POST"])
@doctor_required
def doctor_location_update():
    data = request.get_json(silent=True) or {}

    try:
        latitude = float(data.get("latitude"))
        longitude = float(data.get("longitude"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid GPS coordinates."}), 400

    if not valid_coordinates(latitude, longitude):
        return jsonify({"error": "GPS coordinates are out of range."}), 400

    conn = get_db_connection()

    try:
        doctor = conn.execute("""
            SELECT id, status, availability
            FROM doctors WHERE id = ?
        """, (session["doctor_id"],)).fetchone()

        if (
            not doctor
            or doctor["status"] != "Approved"
            or doctor["availability"] != "Available"
        ):
            return jsonify({
                "error": "Your account must be approved and marked Available to share location."
            }), 403

        conn.execute("""
            INSERT INTO provider_tracking (
                provider_type, provider_id, token_hash,
                latitude, longitude, is_sharing, updated_at
            )
            VALUES ('doctor', ?, NULL, ?, ?, 1, CURRENT_TIMESTAMP)
            ON CONFLICT(provider_type, provider_id)
            DO UPDATE SET
                token_hash = NULL,
                latitude = excluded.latitude,
                longitude = excluded.longitude,
                is_sharing = 1,
                updated_at = CURRENT_TIMESTAMP
        """, (doctor["id"], latitude, longitude))

        conn.commit()

        return jsonify({
            "success": True,
            "message": "Doctor location updated successfully."
        })

    finally:
        conn.close()


# =====================================================
# DOCTOR GPS STOP API
# =====================================================

@app.route("/api/doctor/location/stop", methods=["POST"])
@doctor_required
def doctor_location_stop():
    conn = get_db_connection()

    try:
        conn.execute("""
            UPDATE provider_tracking
            SET latitude = NULL,
                longitude = NULL,
                is_sharing = 0,
                updated_at = NULL
            WHERE provider_type = 'doctor'
            AND provider_id = ?
        """, (session["doctor_id"],))

        conn.commit()

        return jsonify({
            "success": True,
            "message": "Doctor location sharing stopped."
        })

    finally:
        conn.close()


# =====================================================
# DOCTOR LOGOUT
# =====================================================

@app.route("/doctor/logout", methods=["POST"])
@doctor_required
def doctor_logout():
    conn = get_db_connection()

    try:
        conn.execute("""
            UPDATE provider_tracking
            SET latitude = NULL,
                longitude = NULL,
                is_sharing = 0,
                updated_at = NULL
            WHERE provider_type = 'doctor'
            AND provider_id = ?
        """, (session["doctor_id"],))

        conn.commit()
    finally:
        conn.close()

    session.pop("doctor_id", None)
    session.pop("doctor_name", None)

    return redirect("/doctor/login")


# =====================================================
# DRIVER GPS UPDATE API
# =====================================================

@app.route("/api/driver/location/update", methods=["POST"])
@driver_required
def driver_location_update():
    data = request.get_json(silent=True) or {}

    try:
        latitude = float(data.get("latitude"))
        longitude = float(data.get("longitude"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid GPS coordinates."}), 400

    if not valid_coordinates(latitude, longitude):
        return jsonify({"error": "GPS coordinates are out of range."}), 400

    conn = get_db_connection()

    try:
        driver = conn.execute("""
            SELECT id, status, availability, consent
            FROM ambulance_drivers WHERE id = ?
        """, (session["driver_id"],)).fetchone()

        if (
            not driver
            or driver["status"] != "Approved"
            or driver["availability"] != "Available"
            or driver["consent"] != 1
        ):
            return jsonify({
                "error": "Your account must be approved, available and consented to share location."
            }), 403

        conn.execute("""
            INSERT INTO provider_tracking (
                provider_type, provider_id, token_hash,
                latitude, longitude, is_sharing, updated_at
            )
            VALUES ('ambulance', ?, NULL, ?, ?, 1, CURRENT_TIMESTAMP)
            ON CONFLICT(provider_type, provider_id)
            DO UPDATE SET
                token_hash = NULL,
                latitude = excluded.latitude,
                longitude = excluded.longitude,
                is_sharing = 1,
                updated_at = CURRENT_TIMESTAMP
        """, (driver["id"], latitude, longitude))

        conn.commit()

        return jsonify({
            "success": True,
            "message": "Ambulance location updated."
        })

    finally:
        conn.close()


# =====================================================
# DRIVER GPS STOP API
# =====================================================

@app.route("/api/driver/location/stop", methods=["POST"])
@driver_required
def driver_location_stop():
    conn = get_db_connection()

    try:
        conn.execute("""
            UPDATE provider_tracking
            SET latitude = NULL,
                longitude = NULL,
                is_sharing = 0,
                updated_at = NULL
            WHERE provider_type = 'ambulance'
            AND provider_id = ?
        """, (session["driver_id"],))

        conn.commit()

        return jsonify({
            "success": True,
            "message": "Location sharing stopped."
        })

    finally:
        conn.close()


# =====================================================
# PATIENT: FIND NEAREST DOCTORS API
# =====================================================

@app.route("/api/doctors/nearest", methods=["POST"])
def nearest_doctors():
    data = request.get_json(silent=True) or {}

    try:
        patient_lat = float(data.get("latitude"))
        patient_lon = float(data.get("longitude"))
    except (TypeError, ValueError):
        return jsonify({"error": "Patient GPS coordinates are required."}), 400

    if not valid_coordinates(patient_lat, patient_lon):
        return jsonify({"error": "Invalid patient GPS coordinates."}), 400

    conn = get_db_connection()

    try:
        doctors_list = conn.execute("""
            SELECT
                d.id,
                d.name,
                d.specialization,
                d.qualification,
                d.village,
                d.visiting_date,
                d.visiting_time,
                t.latitude,
                t.longitude,
                t.updated_at
            FROM doctors d
            JOIN provider_tracking t
                ON t.provider_id = d.id
                AND t.provider_type = 'doctor'
            WHERE d.status = 'Approved'
                AND d.availability = 'Available'
                AND t.is_sharing = 1
                AND t.latitude IS NOT NULL
                AND t.longitude IS NOT NULL
                AND t.updated_at >= datetime('now', '-2 minutes')
        """).fetchall()
    finally:
        conn.close()

    if not doctors_list:
        return jsonify({
            "success": False,
            "error": "No approved and available doctors are currently sharing their live location."
        }), 404

    candidates = []

    for doctor in doctors_list:
        distance = calculate_distance(
            patient_lat,
            patient_lon,
            float(doctor["latitude"]),
            float(doctor["longitude"])
        )

        candidates.append({
            "id": doctor["id"],
            "name": doctor["name"],
            "specialization": doctor["specialization"],
            "qualification": doctor["qualification"],
            "village": doctor["village"],
            "visiting_date": doctor["visiting_date"],
            "visiting_time": doctor["visiting_time"],
            "latitude": doctor["latitude"],
            "longitude": doctor["longitude"],
            "distance_km": round(distance, 2)
        })

    candidates.sort(key=lambda item: item["distance_km"])
    nearest = candidates[0]

    route = None

    try:
        route = get_road_route(
            patient_lat,
            patient_lon,
            nearest["latitude"],
            nearest["longitude"]
        )
    except Exception:
        app.logger.exception("Doctor road route lookup failed")

    return jsonify({
        "success": True,
        "patient": {
            "latitude": patient_lat,
            "longitude": patient_lon
        },
        "doctors": candidates[:10],
        "nearest_doctor": nearest,
        "route_available": route is not None,
        "route": route
    })


# =====================================================
# PATIENT: FIND NEARBY DOCTORS PAGE
# =====================================================

@app.route("/find-doctors")
def find_doctors():
    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Find Nearby Doctors | GramaCare</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">

        <link rel="stylesheet"
              href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">

        <style>
            * {box-sizing:border-box}
            body {margin:0;font-family:Arial;background:#f0f7f4;color:#333}
            header {background:#16865d;color:white;padding:18px;text-align:center}
            .container {max-width:1000px;margin:20px auto;padding:15px}
            .panel {background:white;padding:20px;border-radius:12px;margin-bottom:15px}
            button {background:#16865d;color:white;border:0;padding:13px 20px;border-radius:7px;cursor:pointer}
            #map {height:430px;width:100%;border-radius:10px}
            #status {padding:12px;background:#f4f8f6;border-radius:8px;margin-top:12px}
            .doctor {background:#f7faf8;padding:15px;border-radius:9px;margin:10px 0}
            .doctor h3 {color:#16865d;margin-top:0}
            a {color:#16865d;text-decoration:none}
        </style>
    </head>

    <body>
        <header>
            <h2>Find Nearby Doctors</h2>
            <p>Locate doctors who are currently sharing their location.</p>
        </header>

        <div class="container">
            <div class="panel">
                <h3>Find doctors near your location</h3>
                <p>Allow location permission to find nearby available doctors.</p>
                <button onclick="findDoctors()">Find Nearby Doctors</button>
                <div id="status">Your location has not been checked yet.</div>
            </div>

            <div class="panel">
                <h3>Doctor Location Map</h3>
                <div id="map"></div>
            </div>

            <div class="panel">
                <h3>Nearby Available Doctors</h3>
                <div id="doctorList">Click Find Nearby Doctors to search.</div>
            </div>

            <p><a href="/doctors">Doctor Directory</a> |
               <a href="/">Back to Home</a></p>
        </div>

        <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>

        <script>
            const map = L.map("map").setView([15.3, 75.1], 7);

            L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
                attribution:"&copy; OpenStreetMap contributors"
            }).addTo(map);

            const markers = L.layerGroup().addTo(map);
            let routeLayer = null;

            function showStatus(message) {
                document.getElementById("status").textContent = message;
            }

            function escapeHTML(value) {
                return String(value ?? "").replace(/[&<>"']/g, function(char) {
                    return {
                        "&":"&amp;",
                        "<":"&lt;",
                        ">":"&gt;",
                        '"':"&quot;",
                        "'":"&#39;"
                    }[char];
                });
            }

            function findDoctors() {
                if (!navigator.geolocation) {
                    showStatus("GPS is not supported by this browser.");
                    return;
                }

                showStatus("Getting your current location...");

                navigator.geolocation.getCurrentPosition(
                    searchDoctors,
                    function(error) {
                        showStatus("Location error: " + error.message);
                    },
                    {
                        enableHighAccuracy:true,
                        timeout:20000,
                        maximumAge:5000
                    }
                );
            }

            async function searchDoctors(position) {
                const latitude = position.coords.latitude;
                const longitude = position.coords.longitude;

                showStatus("Searching for nearby doctors...");

                try {
                    const response = await fetch("/api/doctors/nearest", {
                        method:"POST",
                        headers:{"Content-Type":"application/json"},
                        body:JSON.stringify({
                            latitude:latitude,
                            longitude:longitude
                        })
                    });

                    const data = await response.json();

                    if (!response.ok) {
                        throw new Error(data.error || "Unable to find doctors.");
                    }

                    markers.clearLayers();

                    if (routeLayer) {
                        map.removeLayer(routeLayer);
                        routeLayer = null;
                    }

                    const bounds = [];

                    const patientPosition = [latitude, longitude];

                    L.marker(patientPosition)
                        .addTo(markers)
                        .bindPopup("<b>Your Location</b>")
                        .openPopup();

                    bounds.push(patientPosition);

                    data.doctors.forEach(function(doctor) {
                        const doctorPosition = [
                            Number(doctor.latitude),
                            Number(doctor.longitude)
                        ];

                        L.marker(doctorPosition)
                            .addTo(markers)
                            .bindPopup(
                                "<b>" + escapeHTML(doctor.name) + "</b><br>" +
                                escapeHTML(doctor.specialization) + "<br>" +
                                "Distance: " + doctor.distance_km + " km"
                            );

                        bounds.push(doctorPosition);
                    });

                    if (
                        data.route_available &&
                        data.route &&
                        data.route.geometry
                    ) {
                        routeLayer = L.geoJSON(data.route.geometry, {
                            style:{color:"#16865d",weight:5}
                        }).addTo(map);
                    }

                    map.fitBounds(bounds, {
                        padding:[35,35],
                        maxZoom:15
                    });

                    const list = document.getElementById("doctorList");
                    list.innerHTML = "";

                    data.doctors.forEach(function(doctor, index) {
                        const card = document.createElement("div");
                        card.className = "doctor";

                        card.innerHTML =
                            "<h3>" + (index + 1) + ". " +
                            escapeHTML(doctor.name) + "</h3>" +
                            "<p><b>Specialization:</b> " +
                            escapeHTML(doctor.specialization) + "</p>" +
                            "<p><b>Qualification:</b> " +
                            escapeHTML(doctor.qualification) + "</p>" +
                            "<p><b>Village:</b> " +
                            escapeHTML(doctor.village) + "</p>" +
                            "<p><b>Distance:</b> " +
                            doctor.distance_km + " km (straight-line)</p>" +
                            "<p><b>Visiting date:</b> " +
                            escapeHTML(doctor.visiting_date) + "</p>" +
                            "<p><b>Visiting time:</b> " +
                            escapeHTML(doctor.visiting_time) + "</p>";

                        if (
                            index === 0 &&
                            data.route_available &&
                            data.route
                        ) {
                            card.innerHTML +=
                                "<p><b>Road distance:</b> " +
                                data.route.distance_km + " km</p>" +
                                "<p><b>Estimated travel time:</b> " +
                                data.route.duration_minutes + " minutes</p>";
                        }

                        list.appendChild(card);
                    });

                    showStatus(
                        data.doctors.length +
                        " doctor(s) found. Nearest doctor: " +
                        data.nearest_doctor.name
                    );

                } catch(error) {
                    showStatus(error.message);
                    document.getElementById("doctorList").textContent =
                        "No live doctors found. Please try again later.";
                }
            }
        </script>
    </body>
    </html>
    """)


# =====================================================
# PATIENT: FIND NEAREST AVAILABLE AMBULANCE API
# =====================================================

@app.route("/api/ambulance/nearest", methods=["POST"])
def nearest_ambulance():
    data = request.get_json(silent=True) or {}

    try:
        patient_lat = float(data.get("latitude"))
        patient_lon = float(data.get("longitude"))
    except (TypeError, ValueError):
        return jsonify({"error": "Patient GPS coordinates are required."}), 400

    if not valid_coordinates(patient_lat, patient_lon):
        return jsonify({"error": "Invalid patient GPS coordinates."}), 400

    conn = get_db_connection()

    try:
        drivers = conn.execute("""
            SELECT
                a.id, a.name, a.village, a.ambulance_type,
                a.vehicle_number, t.latitude, t.longitude
            FROM ambulance_drivers a
            JOIN provider_tracking t
                ON t.provider_id = a.id
                AND t.provider_type = 'ambulance'
            WHERE a.status = 'Approved'
                AND a.availability = 'Available'
                AND a.consent = 1
                AND t.is_sharing = 1
                AND t.latitude IS NOT NULL
                AND t.longitude IS NOT NULL
                AND t.updated_at >= datetime('now', '-2 minutes')
        """).fetchall()
    finally:
        conn.close()

    if not drivers:
        return jsonify({
            "success": False,
            "error": "No approved ambulance is currently sharing a fresh location.",
            "emergency_number": "112"
        }), 404

    candidates = []

    for driver in drivers:
        distance = calculate_distance(
            patient_lat,
            patient_lon,
            float(driver["latitude"]),
            float(driver["longitude"])
        )
        candidates.append((distance, driver))

    candidates.sort(key=lambda item: item[0])
    straight_distance, nearest = candidates[0]

    result = {
        "success": True,
        "driver": {
            "id": nearest["id"],
            "name": nearest["name"],
            "village": nearest["village"],
            "ambulance_type": nearest["ambulance_type"],
            "vehicle_number": nearest["vehicle_number"],
            "latitude": nearest["latitude"],
            "longitude": nearest["longitude"]
        },
        "straight_line_distance_km": round(straight_distance, 2),
        "patient": {
            "latitude": patient_lat,
            "longitude": patient_lon
        },
        "route_available": False,
        "route": None
    }

    try:
        result["route"] = get_road_route(
            nearest["latitude"],
            nearest["longitude"],
            patient_lat,
            patient_lon
        )
        result["route_available"] = result["route"] is not None
    except Exception:
        app.logger.exception("Ambulance road route lookup failed")

    return jsonify(result)


# =====================================================
# PUBLIC DOCTOR LIVE LOCATIONS API
# =====================================================

@app.route("/api/live-locations")
def live_locations():
    conn = get_db_connection()

    try:
        doctors_list = conn.execute("""
            SELECT
                d.id, d.name, d.specialization, d.village,
                t.latitude, t.longitude, t.updated_at
            FROM doctors d
            JOIN provider_tracking t
                ON t.provider_id = d.id
                AND t.provider_type = 'doctor'
            WHERE d.status = 'Approved'
                AND d.availability = 'Available'
                AND t.is_sharing = 1
                AND t.latitude IS NOT NULL
                AND t.longitude IS NOT NULL
                AND t.updated_at >= datetime('now', '-2 minutes')
        """).fetchall()

        locations = []

        for doctor in doctors_list:
            locations.append({
                "id": doctor["id"],
                "name": doctor["name"],
                "type": "doctor",
                "village": doctor["village"],
                "latitude": doctor["latitude"],
                "longitude": doctor["longitude"],
                "updated_at": doctor["updated_at"],
                "specialization": doctor["specialization"]
            })

        return jsonify({
            "success": True,
            "total": len(locations),
            "locations": locations
        })

    finally:
        conn.close()


# =====================================================
# PUBLIC DOCTOR LIVE MAP
# =====================================================

@app.route("/live-map")
def live_map():
    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Live Doctor Locations | GramaCare</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
        <style>
            body {margin:0;font-family:Arial;background:#f0f7f4}
            header {background:#16865d;color:white;padding:18px;text-align:center}
            #map {height:70vh;width:100%}
            .info {padding:15px;text-align:center;background:white}
            a {color:#16865d;text-decoration:none}
        </style>
    </head>
    <body>
        <header><h2>GramaCare Doctor Locations</h2></header>
        <div class="info">
            <p id="status">Loading doctor locations...</p>
            <a href="/">Back to Home</a>
        </div>
        <div id="map"></div>

        <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
        <script>
            const map = L.map("map").setView([15.3,75.1],7);

            L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
                attribution:"&copy; OpenStreetMap contributors"
            }).addTo(map);

            const markers = L.layerGroup().addTo(map);

            async function loadLocations() {
                try {
                    const response = await fetch("/api/live-locations");
                    const data = await response.json();

                    markers.clearLayers();

                    if (!data.locations.length) {
                        document.getElementById("status").textContent =
                            "No doctors are currently sharing their location.";
                        return;
                    }

                    const bounds = [];

                    data.locations.forEach(function(doctor) {
                        const position = [doctor.latitude,doctor.longitude];

                        L.marker(position).addTo(markers).bindPopup(
                            "<b>Doctor: " + doctor.name + "</b><br>" +
                            "Specialization: " + doctor.specialization + "<br>" +
                            "Village: " + doctor.village
                        );

                        bounds.push(position);
                    });

                    map.fitBounds(bounds,{padding:[30,30],maxZoom:15});

                    document.getElementById("status").textContent =
                        data.total + " doctor(s) sharing location.";

                } catch(error) {
                    document.getElementById("status").textContent =
                        "Unable to load doctor locations.";
                }
            }

            loadLocations();
            setInterval(loadLocations,15000);
        </script>
    </body>
    </html>
    """)


# =====================================================
# ADMIN LOGIN
# =====================================================

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "GET":
        if "admin_id" in session:
            return redirect("/admin/dashboard")
        return render_template("admin_login.html")

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    conn = get_db_connection()

    try:
        admin = conn.execute("""
            SELECT * FROM admins WHERE username = ?
        """, (username,)).fetchone()
    finally:
        conn.close()

    if admin and check_password_hash(admin["password_hash"], password):
        session.clear()
        session["admin_id"] = admin["id"]
        session["admin_username"] = admin["username"]
        return redirect("/admin/dashboard")

    return render_template(
        "admin_login.html",
        error="Invalid username or password."
    ), 401


# =====================================================
# ADMIN DASHBOARD
# =====================================================

@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    conn = get_db_connection()

    try:
        all_drivers = conn.execute("""
            SELECT * FROM ambulance_drivers ORDER BY created_at DESC
        """).fetchall()

        all_doctors = conn.execute("""
            SELECT * FROM doctors ORDER BY created_at DESC
        """).fetchall()

        driver_approved_count = conn.execute("""
            SELECT COUNT(*) FROM ambulance_drivers WHERE status = 'Approved'
        """).fetchone()[0]

        driver_pending_count = conn.execute("""
            SELECT COUNT(*) FROM ambulance_drivers WHERE status = 'Pending'
        """).fetchone()[0]

        driver_rejected_count = conn.execute("""
            SELECT COUNT(*) FROM ambulance_drivers WHERE status = 'Rejected'
        """).fetchone()[0]

        doctor_approved_count = conn.execute("""
            SELECT COUNT(*) FROM doctors WHERE status = 'Approved'
        """).fetchone()[0]

        doctor_pending_count = conn.execute("""
            SELECT COUNT(*) FROM doctors WHERE status = 'Pending'
        """).fetchone()[0]

        doctor_rejected_count = conn.execute("""
            SELECT COUNT(*) FROM doctors WHERE status = 'Rejected'
        """).fetchone()[0]

    finally:
        conn.close()

    return render_template(
        "admin_dashboard.html",
        all_drivers=all_drivers,
        all_doctors=all_doctors,
        driver_approved_count=driver_approved_count,
        driver_pending_count=driver_pending_count,
        driver_rejected_count=driver_rejected_count,
        doctor_approved_count=doctor_approved_count,
        doctor_pending_count=doctor_pending_count,
        doctor_rejected_count=doctor_rejected_count
    )


# =====================================================
# ADMIN: APPROVE AMBULANCE
# =====================================================

@app.route("/admin/ambulance/approve/<int:driver_id>", methods=["POST"])
@admin_required
def approve_ambulance(driver_id):
    conn = get_db_connection()

    try:
        conn.execute("""
            UPDATE ambulance_drivers
            SET status = 'Approved'
            WHERE id = ? AND status = 'Pending' AND consent = 1
        """, (driver_id,))

        conn.commit()
    finally:
        conn.close()

    return redirect("/admin/dashboard")


# =====================================================
# ADMIN: REJECT AMBULANCE
# =====================================================

@app.route("/admin/ambulance/reject/<int:driver_id>", methods=["POST"])
@admin_required
def reject_ambulance(driver_id):
    conn = get_db_connection()

    try:
        conn.execute("""
            UPDATE ambulance_drivers
            SET status = 'Rejected'
            WHERE id = ? AND status = 'Pending'
        """, (driver_id,))

        conn.execute("""
            UPDATE provider_tracking
            SET latitude = NULL, longitude = NULL,
                is_sharing = 0, updated_at = NULL
            WHERE provider_type = 'ambulance' AND provider_id = ?
        """, (driver_id,))

        conn.commit()
    finally:
        conn.close()

    return redirect("/admin/dashboard")


# =====================================================
# ADMIN: ADD AMBULANCE DRIVER
# =====================================================

@app.route("/admin/ambulance/add", methods=["POST"])
@admin_required
def admin_add_ambulance():
    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    village = request.form.get("village", "").strip()
    vehicle_number = request.form.get("vehicle_number", "").strip()
    ambulance_type = request.form.get("ambulance_type", "").strip()
    availability = request.form.get("availability", "Available").strip()
    consent = request.form.get("consent")

    if not all([name, phone, village]):
        return "Name, phone and village are required.", 400

    if not re.fullmatch(r"[0-9]{10}", phone):
        return "Enter a valid 10-digit phone number.", 400

    if not consent:
        return "Driver consent is required.", 400

    if ambulance_type not in [
        "Basic Life Support", "Advanced Life Support", "Patient Transport"
    ]:
        return "Invalid ambulance type.", 400

    if availability not in ["Available", "Unavailable"]:
        return "Invalid availability selection.", 400

    conn = get_db_connection()

    try:
        conn.execute("""
            INSERT INTO ambulance_drivers (
                name, phone, village, vehicle_number,
                ambulance_type, availability, status,
                registration_method, consent
            )
            VALUES (?, ?, ?, ?, ?, ?, 'Approved', 'Admin', 1)
        """, (
            name, phone, village, vehicle_number,
            ambulance_type, availability
        ))

        conn.commit()

    except Exception:
        app.logger.exception("Admin ambulance registration failed")
        return "Could not add ambulance driver.", 500

    finally:
        conn.close()

    return redirect("/admin/dashboard")


# =====================================================
# ADMIN: APPROVE DOCTOR
# =====================================================

@app.route("/admin/doctor/approve/<int:doctor_id>", methods=["POST"])
@admin_required
def approve_doctor(doctor_id):
    conn = get_db_connection()

    try:
        conn.execute("""
            UPDATE doctors
            SET status = 'Approved'
            WHERE id = ? AND status = 'Pending'
        """, (doctor_id,))

        conn.commit()
    finally:
        conn.close()

    return redirect("/admin/dashboard")


# =====================================================
# ADMIN: REJECT DOCTOR
# =====================================================

@app.route("/admin/doctor/reject/<int:doctor_id>", methods=["POST"])
@admin_required
def reject_doctor(doctor_id):
    conn = get_db_connection()

    try:
        conn.execute("""
            UPDATE doctors
            SET status = 'Rejected'
            WHERE id = ? AND status = 'Pending'
        """, (doctor_id,))

        conn.execute("""
            UPDATE provider_tracking
            SET latitude = NULL, longitude = NULL,
                is_sharing = 0, updated_at = NULL
            WHERE provider_type = 'doctor' AND provider_id = ?
        """, (doctor_id,))

        conn.commit()
    finally:
        conn.close()

    return redirect("/admin/dashboard")


# =====================================================
# ADMIN: DELETE DOCTOR
# =====================================================

@app.route("/admin/doctor/delete/<int:doctor_id>", methods=["POST"])
@admin_required
def delete_doctor(doctor_id):
    conn = get_db_connection()

    try:
        conn.execute("""
            DELETE FROM provider_tracking
            WHERE provider_type = 'doctor' AND provider_id = ?
        """, (doctor_id,))

        conn.execute(
            "DELETE FROM doctors WHERE id = ?",
            (doctor_id,)
        )

        conn.commit()
    finally:
        conn.close()

    return redirect("/admin/dashboard")


# =====================================================
# ADMIN: DELETE AMBULANCE DRIVER
# =====================================================

@app.route("/admin/ambulance/delete/<int:driver_id>", methods=["POST"])
@admin_required
def delete_ambulance_driver(driver_id):
    conn = get_db_connection()

    try:
        conn.execute("""
            DELETE FROM provider_tracking
            WHERE provider_type = 'ambulance' AND provider_id = ?
        """, (driver_id,))

        conn.execute(
            "DELETE FROM ambulance_drivers WHERE id = ?",
            (driver_id,)
        )

        conn.commit()
    finally:
        conn.close()

    return redirect("/admin/dashboard")


# =====================================================
# ADMIN LOGOUT
# =====================================================

@app.route("/admin/logout", methods=["GET", "POST"])
@admin_required
def admin_logout():
    session.clear()
    return redirect("/admin/login")


# =====================================================
# RUN APPLICATION
# =====================================================

if __name__ == "__main__":
    app.run(
        debug=True,
        host="0.0.0.0",
        port=5000
    )
