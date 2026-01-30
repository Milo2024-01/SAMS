# SAMS - Scholarship Application Management System

A web-based Scholarship Application Management System built with Flask (Python). This system allows students to apply for scholarships, coordinators to review applications, and administrators to manage the entire scholarship process.

---

## 📋 Table of Contents

- [Features](#features)
- [System Requirements](#system-requirements)
- [Installation Guide](#installation-guide)
- [Running the Application](#running-the-application)
- [Default Login Credentials](#default-login-credentials)
- [Project Structure](#project-structure)
- [User Roles](#user-roles)
- [Technologies Used](#technologies-used)
- [Troubleshooting](#troubleshooting)

---

## ✨ Features

- **Student Portal**: Apply for scholarships, upload documents, track application status
- **Coordinator Dashboard**: Review applications, schedule interviews, manage scholar compliance
- **Admin Panel**: Manage users, scholarships, view reports and activity logs
- **Document Management**: Upload and manage required documents with OCR simulation
- **Interview Scheduling**: Schedule and manage scholarship interviews
- **Compliance Tracking**: Monitor scholar compliance and requirements
- **Notification System**: Real-time notifications for users
- **Activity Logging**: Track all system activities

---

## 💻 System Requirements

- **Python**: Version 3.11.9 (recommended) or 3.10+
- **Operating System**: Windows, macOS, or Linux
- **Database**: SQLite (included, no separate installation needed)
- **Browser**: Chrome, Firefox, Edge, or Safari (latest versions)

---

## 🚀 Installation Guide

### Step 1: Install Python

1. Download Python 3.11.9 from [python.org](https://www.python.org/downloads/)
2. During installation, **CHECK** the box that says **"Add Python to PATH"**
3. Complete the installation

### Step 2: Clone/Copy the Project

Copy the entire `SAMS` folder to your desired location on the new PC/laptop.

### Step 3: Open Terminal/Command Prompt

Navigate to the project folder:
```bash
cd path/to/SAMS
```

### Step 4: Create Virtual Environment

```bash
# Create virtual environment
python -m venv .venv
```

### Step 5: Activate Virtual Environment

**Windows (PowerShell):**
```powershell
.venv/Scripts/Activate.ps1
```

**Windows (Command Prompt):**
```cmd
.venv\Scripts\activate.bat
```

**macOS/Linux:**
```bash
source .venv/bin/activate
```

> ⚠️ **Note**: If you get an execution policy error on Windows PowerShell, run:
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```

### Step 6: Install Dependencies

```bash
pip install -r requirements.txt
```

---

## ▶️ Running the Application

1. Make sure the virtual environment is activated (you should see `(.venv)` in your terminal)

2. Run the application:
```bash
python app.py
```

3. Open your web browser and go to:
```
http://127.0.0.1:5000
```
or
```
http://localhost:5000
```

4. To stop the server, press `Ctrl + C` in the terminal

---

## 🔐 Default Login Credentials

| Role | Email | Password |
|------|-------|----------|
| **Admin** | admin@sams.edu.ph | admin123 |
| **Coordinator** | coordinator@sams.edu.ph | coord123 |

> ⚠️ **Security Note**: Change these default passwords in a production environment!

---

## 📁 Project Structure

```
SAMS/
├── app.py                 # Main Flask application
├── models.py              # Database models
├── requirements.txt       # Python dependencies
├── README.md              # This file
├── instance/
│   └── sams.db           # SQLite database (auto-created)
├── static/
│   ├── css/
│   │   └── style.css     # Custom styles
│   ├── js/
│   │   └── main.js       # JavaScript functions
│   └── uploads/          # Uploaded documents
└── templates/
    ├── base.html         # Base template
    ├── index.html        # Landing page
    ├── admin/            # Admin templates
    ├── auth/             # Login/Register templates
    ├── coordinator/      # Coordinator templates
    ├── student/          # Student templates
    └── errors/           # Error pages
```

---

## 👥 User Roles

### 1. Student
- Register and login to the system
- Browse available scholarships
- Submit scholarship applications
- Upload required documents
- Track application status
- View compliance requirements

### 2. Coordinator
- Review scholarship applications
- Schedule interviews with applicants
- Approve or reject applications
- Manage scholar compliance
- View scholar records

### 3. Administrator
- Manage all users (create, edit, delete)
- Create and manage scholarship programs
- View system reports and analytics
- Access activity logs
- Configure system settings

---

## 🛠️ Technologies Used

| Technology | Version | Purpose |
|------------|---------|---------|
| Python | 3.11.9 | Backend programming language |
| Flask | 3.0.0 | Web framework |
| Flask-SQLAlchemy | 3.1.1 | Database ORM |
| Flask-Login | 0.6.3 | User session management |
| Werkzeug | 3.0.1 | WSGI utilities & security |
| SQLite | - | Database |
| Jinja2 | - | Template engine |
| HTML/CSS/JS | - | Frontend |

---

## ❓ Troubleshooting

### Problem: "python" is not recognized
**Solution**: Make sure Python is added to PATH. Reinstall Python and check "Add Python to PATH".

### Problem: Virtual environment won't activate (PowerShell)
**Solution**: Run this command first:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### Problem: Module not found error
**Solution**: Make sure you activated the virtual environment and installed requirements:
```bash
.venv/Scripts/Activate.ps1
pip install -r requirements.txt
```

### Problem: Port 5000 already in use
**Solution**: Either close the other application using port 5000, or change the port in `app.py`:
```python
app.run(debug=True, port=5001)
```

### Problem: Database errors after transfer
**Solution**: Delete the `instance/sams.db` file and restart the application. The database will be recreated (note: this will delete all data).

---

## 📧 Support

For issues or questions, please contact the system administrator.

---

## 📝 Quick Start Commands Summary

```bash
# Navigate to project folder
cd path/to/SAMS

# Create virtual environment (first time only)
python -m venv .venv

# Activate virtual environment (every time)
.venv/Scripts/Activate.ps1

# Install dependencies (first time only)
pip install -r requirements.txt

# Run the application
python app.py
```

---

**Last Updated**: January 2026
