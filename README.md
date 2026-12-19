# GramaCare – Rural Healthcare & Emergency Assistance System

<p align="center">
  <strong>Your Health, Our Priority</strong>
</p>

<p align="center">
  A web-based platform designed to improve access to healthcare information, nearby medical facilities, doctors, and ambulance assistance in rural communities.
</p>

## Project Team

**Developed by – Department of Information Science and Engineering**

| Team Member | USN |
|---|---|
| Apeksha G Bhardwaj | 4GM24IS003 |
| Gnyanadeepti M N | 4GM24IS011 |
| Kavana N | 4GM24IS013 |
| Pradoksh | 4GM24IS032 |

**Project Mentor:** Mr. Deekshith R

---

## 1. Project Introduction

**GramaCare** is a rural healthcare and emergency assistance system developed to help people in rural and underserved areas connect with essential healthcare services.

The platform provides features for discovering nearby hospitals, finding doctors, locating available ambulance services, and accessing basic health information. It also includes separate interfaces for administrators, doctors, and ambulance drivers to manage registrations and service availability.

The project aims to make essential healthcare information more accessible through a simple, user-friendly web application.

## 2. Problem Statement

People living in rural areas may face difficulties accessing timely healthcare information and emergency services. Common challenges include:

- Limited awareness of nearby hospitals and healthcare facilities.
- Difficulty finding available doctors.
- Challenges identifying accessible ambulance services.
- Lack of a centralized platform for healthcare-related information.
- Limited access to basic health guidance in familiar languages.

GramaCare addresses these challenges by bringing important healthcare discovery and assistance features together in one platform.

## 3. Project Objectives

The main objectives of GramaCare are:

1. To provide a centralized platform for rural healthcare assistance.
2. To help users discover nearby hospitals and medical facilities.
3. To make it easier to find registered doctors.
4. To connect users with registered ambulance services.
5. To support provider registration and administrative approval.
6. To provide basic health information in multiple languages.
7. To explore location-based features for improving access to healthcare providers.
8. To develop a simple and accessible interface for users.

## 4. Key Features

### Patient Features

- **Hospital Discovery:** Search for nearby hospitals and healthcare facilities.
- **Find Doctors:** Browse approved doctors and view their available information.
- **Ambulance Assistance:** Find registered ambulance drivers and their availability.
- **Basic Health Guide:** Access general health information in English, Kannada, and Hindi.
- **Location-Based Assistance:** Explore provider location and distance-related features where browser location access is available.

### Doctor Features

- Doctor registration with professional details.
- Availability information.
- Doctor login and dashboard.
- Registration approval workflow.

### Ambulance Features

- Ambulance driver registration.
- Vehicle and ambulance type information.
- Availability management.
- Driver login and dashboard.
- Location-sharing functionality.

### Admin Features

- Administrator login.
- Dashboard for managing registrations.
- Doctor and ambulance registration management.
- Approval-based provider management.

### Multilingual Support

The application provides language options for:

- English
- Kannada
- Hindi

## 5. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web application framework |
| SQLite | Database management |
| HTML5 | Web page structure |
| CSS3 | Styling and responsive layouts |
| JavaScript | Client-side functionality |
| OpenStreetMap services | Location and map-related functionality |
| Nominatim | Location search and geocoding |
| Overpass API | Map data retrieval |

## 6. Project Structure

The main repository structure is:

```text
Grama-Care/
│
├── app.py
├── database.py
├── setup_admin.py
├── .gitignore
│
└── templates/
    ├── index.html
    ├── admin_dashboard.html
    ├── admin_login.html
    ├── ambulance.html
    ├── ambulance_drivers.html
    ├── ambulance_register.html
    ├── doctor_register.html
    ├── doctors.html
    └── health_chatbot.html
```

**Main files:**

- `app.py` – Main Flask application, routes, and application logic.
- `database.py` – Database connection and table creation functions.
- `setup_admin.py` – Utility for setting up the administrator account.
- `templates/` – HTML templates used by the application.
- `.gitignore` – Excludes local databases, environment files, and unnecessary development files.

## 7. Installation and Execution

Follow these steps to run GramaCare on your local computer.

### Prerequisites

- Python 3.x
- Git
- Visual Studio Code (recommended)
- Internet connection for external map and location services

### Step 1: Clone the repository

```bash
git clone https://github.com/pradokshs-bot/Grama-Care.git
```

### Step 2: Open the project folder

```bash
cd Grama-Care
```

### Step 3: Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### Step 4: Install dependencies

```bash
pip install Flask Werkzeug
```

### Step 5: Configure the Flask secret key

For Windows PowerShell, generate a secret key for the current terminal session:

```powershell
$env:GRAMACARE_SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
```

Do not publish or share this secret key.

### Step 6: Run the application

```bash
python app.py
```

### Step 7: Open GramaCare

Open your browser and visit:

```text
http://127.0.0.1:5000/
```

The application should now be accessible locally.

**Note:** The Flask application initializes its database tables through the application code. Location-based features may require browser location permission and a secure browser context. External map services require internet access.

## 8. Application Screenshots

Screenshots of the actual application can be added here to demonstrate its interface and functionality.

Recommended screenshots:

1. Home page
2. Hospital discovery page
3. Find Doctors page
4. Ambulance services page
5. Basic Health Guide
6. Admin dashboard
7. Doctor dashboard
8. Ambulance driver dashboard

To organize screenshots, create this folder:

```text
docs/
└── screenshots/
```

After adding the actual screenshot files, embed them in this section. For example:

```markdown
![GramaCare Home Page](docs/screenshots/home-page.png)
```

## 9. Future Enhancements

Possible future improvements include:

- Improved offline access to essential healthcare information.
- Reliable GPS tracking and navigation across mobile devices.
- Real-time ambulance tracking and emergency coordination.
- Integration with verified healthcare providers.
- Improved mobile responsiveness.
- Notifications for emergency service requests and provider availability.
- Additional regional language support.
- Enhanced security and deployment infrastructure.

## 10. Team Members and Credits

**Project:** GramaCare – Rural Healthcare & Emergency Assistance System

**Department:** Information Science and Engineering

**Project Mentor:** Mr. Deekshith R

**Team Members:**

| Name | USN |
|---|---|
| Apeksha G Bhardwaj | 4GM24IS003 |
| Gnyanadeepti M N | 4GM24IS011 |
| Kavana N | 4GM24IS013 |
| Pradoksh | 4GM24IS032 |

---

## Repository

**GitHub:** https://github.com/pradokshs-bot/Grama-Care

---

<p align="center">
  <strong>GramaCare – Your Health, Our Priority</strong><br>
  CARE • CONNECT • SUPPORT
</p>
