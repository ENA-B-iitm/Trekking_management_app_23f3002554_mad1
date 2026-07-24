# Trekking Management Application

A local Flask web application for managing trekking activities across three roles: Admin, Trek Staff, and User/Trekker.

## Tech Stack

- Flask backend
- Jinja2 templates
- HTML, CSS, Bootstrap
- SQLite database created programmatically
- No JavaScript is used for core requirements

## Run Locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:2709`.

## Demo Accounts

- Admin: `admin@trek.com` / `admin123`
- Staff: `staff@trek.com` / `staff123`
- User: `user@trek.com` / `user123`

The SQLite database is created automatically at `instance/trekking.db` when the app starts. Seed data includes sample treks, users, staff, and bookings.

## Implemented Features

- Admin can add, edit, remove, search, and assign treks.
- Admin can approve, reject, blacklist, and restore trek staff.
- Admin can view and search users, staff, treks, and bookings.
- Trek Staff can register, wait for approval, view assigned treks, update slots/status, and view participants.
- Users can register, browse open treks, filter by difficulty/location, book treks, cancel bookings, and view trekking history.
