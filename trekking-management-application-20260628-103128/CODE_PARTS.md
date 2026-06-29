# Trekking Management Application - Code Parts

This file lists the project code separately by file. The local Bootstrap file is included in the zip at `static/css/bootstrap.min.css` but omitted here because it is third-party vendor CSS.

## app.py
```python
from datetime import date, datetime, timedelta
from functools import wraps
from pathlib import Path
import sqlite3

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash


BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "instance" / "trekking.db"

DIFFICULTIES = ["Easy", "Moderate", "Hard"]
TREK_STATUSES = ["Pending", "Approved", "Open", "Closed", "Completed"]
BOOKING_STATUSES = ["Booked", "Cancelled", "Completed"]


app = Flask(__name__)
app.config["SECRET_KEY"] = "change-this-secret-key-for-production"
app.config["DATABASE"] = DATABASE


def get_db():
    if "db" not in g:
        app.config["DATABASE"].parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('admin', 'staff', 'user')),
            contact TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'approved'
                CHECK (status IN ('approved', 'pending', 'blacklisted', 'rejected')),
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS treks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            location TEXT NOT NULL,
            difficulty TEXT NOT NULL CHECK (difficulty IN ('Easy', 'Moderate', 'Hard')),
            duration_days INTEGER NOT NULL CHECK (duration_days > 0),
            available_slots INTEGER NOT NULL CHECK (available_slots >= 0),
            assigned_staff_id INTEGER,
            status TEXT NOT NULL DEFAULT 'Pending'
                CHECK (status IN ('Pending', 'Approved', 'Open', 'Closed', 'Completed')),
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            description TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (assigned_staff_id) REFERENCES users (id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            trek_id INTEGER NOT NULL,
            booking_date TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Booked'
                CHECK (status IN ('Booked', 'Cancelled', 'Completed')),
            notes TEXT DEFAULT '',
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            FOREIGN KEY (trek_id) REFERENCES treks (id) ON DELETE CASCADE
        );
        """
    )
    seed_db(db)
    db.commit()


def seed_db(db):
    user_count = db.execute("SELECT COUNT(*) AS count FROM users").fetchone()["count"]
    if user_count:
        return

    now = datetime.now().isoformat(timespec="seconds")
    users = [
        ("Admin", "admin@trek.com", "admin123", "admin", "9999999999", "approved"),
        ("Vikas Singh", "staff@trek.com", "staff123", "staff", "9876543210", "approved"),
        ("Neha Joshi", "neha.staff@trek.com", "staff123", "staff", "9123456780", "pending"),
        ("Amit Sharma", "user@trek.com", "user123", "user", "9012345678", "approved"),
        ("Priya Patel", "priya@trek.com", "user123", "user", "9988776655", "approved"),
    ]
    for name, email, password, role, contact, status in users:
        db.execute(
            """
            INSERT INTO users (name, email, password_hash, role, contact, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (name, email, generate_password_hash(password), role, contact, status, now),
        )

    approved_staff = db.execute(
        "SELECT id FROM users WHERE email = ?", ("staff@trek.com",)
    ).fetchone()["id"]

    today = date.today()
    trek_rows = [
        (
            "Everest Base Camp",
            "Nepal",
            "Hard",
            12,
            10,
            approved_staff,
            "Open",
            today + timedelta(days=18),
            today + timedelta(days=30),
            "A high-altitude classic with glacier views, Sherpa villages, and a guided acclimatization plan.",
        ),
        (
            "Roopkund Trek",
            "Uttarakhand",
            "Moderate",
            7,
            7,
            approved_staff,
            "Open",
            today + timedelta(days=32),
            today + timedelta(days=39),
            "A forest-to-alpine trail known for meadows, ridgelines, and dramatic Himalayan scenery.",
        ),
        (
            "Kedarkantha Trek",
            "Uttarakhand",
            "Easy",
            6,
            18,
            approved_staff,
            "Closed",
            today - timedelta(days=30),
            today - timedelta(days=24),
            "A beginner-friendly snow-season route with campsite views and a summit morning.",
        ),
        (
            "Hampta Pass",
            "Himachal",
            "Moderate",
            5,
            8,
            None,
            "Approved",
            today + timedelta(days=47),
            today + timedelta(days=52),
            "A crossover trek from green valleys into the stark landscape near Lahaul.",
        ),
    ]
    for row in trek_rows:
        db.execute(
            """
            INSERT INTO treks (
                name, location, difficulty, duration_days, available_slots,
                assigned_staff_id, status, start_date, end_date, description, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (*row[:7], row[7].isoformat(), row[8].isoformat(), row[9], now),
        )

    user = db.execute("SELECT id FROM users WHERE email = ?", ("user@trek.com",)).fetchone()[
        "id"
    ]
    priya = db.execute("SELECT id FROM users WHERE email = ?", ("priya@trek.com",)).fetchone()[
        "id"
    ]
    everest = db.execute("SELECT id FROM treks WHERE name = ?", ("Everest Base Camp",)).fetchone()[
        "id"
    ]
    roopkund = db.execute("SELECT id FROM treks WHERE name = ?", ("Roopkund Trek",)).fetchone()[
        "id"
    ]
    kedarkantha = db.execute(
        "SELECT id FROM treks WHERE name = ?", ("Kedarkantha Trek",)
    ).fetchone()["id"]

    db.execute(
        """
        INSERT INTO bookings (user_id, trek_id, booking_date, status)
        VALUES (?, ?, ?, ?)
        """,
        (user, kedarkantha, (today - timedelta(days=40)).isoformat(), "Completed"),
    )
    db.execute(
        """
        INSERT INTO bookings (user_id, trek_id, booking_date, status)
        VALUES (?, ?, ?, ?)
        """,
        (user, everest, today.isoformat(), "Booked"),
    )
    db.execute(
        """
        INSERT INTO bookings (user_id, trek_id, booking_date, status)
        VALUES (?, ?, ?, ?)
        """,
        (priya, roopkund, today.isoformat(), "Booked"),
    )


@app.cli.command("init-db")
def init_db_command():
    init_db()
    print("Initialized the trekking database.")


@app.before_request
def ensure_database():
    init_db()


@app.before_request
def load_logged_in_user():
    user_id = session.get("user_id")
    if user_id is None:
        g.user = None
    else:
        g.user = get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


@app.context_processor
def inject_globals():
    return {
        "current_user": g.get("user"),
        "difficulties": DIFFICULTIES,
        "trek_statuses": TREK_STATUSES,
        "booking_statuses": BOOKING_STATUSES,
    }


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        if g.user["status"] == "blacklisted":
            session.clear()
            flash("Your account has been blacklisted. Please contact the admin.", "danger")
            return redirect(url_for("login"))
        return view(**kwargs)

    return wrapped_view


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped_view(**kwargs):
            if g.user["role"] not in roles:
                abort(403)
            if g.user["role"] == "staff" and g.user["status"] != "approved":
                return redirect(url_for("staff_pending"))
            return view(**kwargs)

        return wrapped_view

    return decorator


def dashboard_url_for(user):
    if user["role"] == "admin":
        return url_for("admin_dashboard")
    if user["role"] == "staff":
        if user["status"] == "approved":
            return url_for("staff_dashboard")
        return url_for("staff_pending")
    return url_for("user_dashboard")


def search_clause(column_prefix=""):
    q = request.args.get("q", "").strip()
    like = f"%{q}%"
    prefix = f"{column_prefix}." if column_prefix else ""
    return q, like, prefix


def get_staff_members(approved_only=False):
    sql = "SELECT * FROM users WHERE role = 'staff'"
    params = []
    if approved_only:
        sql += " AND status = 'approved'"
    sql += " ORDER BY name"
    return get_db().execute(sql, params).fetchall()


@app.route("/")
def index():
    if g.user:
        return redirect(dashboard_url_for(g.user))
    return redirect(url_for("login"))


@app.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html")
        if user["status"] == "blacklisted":
            flash("This account is blacklisted. Please contact the admin.", "danger")
            return render_template("login.html")
        if user["status"] == "rejected":
            flash("This staff registration was rejected by the admin.", "danger")
            return render_template("login.html")

        session.clear()
        session["user_id"] = user["id"]
        flash(f"Welcome, {user['name']}!", "success")
        return redirect(dashboard_url_for(user))

    return render_template("login.html")


@app.route("/register", methods=("GET", "POST"))
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        contact = request.form.get("contact", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        role = request.form.get("role", "user")

        errors = []
        if not name:
            errors.append("Full name is required.")
        if role not in {"staff", "user"}:
            errors.append("Please choose Staff or User.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters.")
        if password != confirm_password:
            errors.append("Passwords do not match.")

        existing = get_db().execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            errors.append("An account with that email already exists.")

        if errors:
            for error in errors:
                flash(error, "danger")
            return render_template("register.html")

        status = "pending" if role == "staff" else "approved"
        get_db().execute(
            """
            INSERT INTO users (name, email, password_hash, role, contact, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                email,
                generate_password_hash(password),
                role,
                contact,
                status,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        get_db().commit()
        if role == "staff":
            flash("Registration submitted. An admin must approve your staff account.", "info")
        else:
            flash("Registration successful. You can log in now.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/admin/dashboard")
@role_required("admin")
def admin_dashboard():
    db = get_db()
    stats = {
        "treks": db.execute("SELECT COUNT(*) AS count FROM treks").fetchone()["count"],
        "users": db.execute("SELECT COUNT(*) AS count FROM users WHERE role = 'user'").fetchone()[
            "count"
        ],
        "staff": db.execute("SELECT COUNT(*) AS count FROM users WHERE role = 'staff'").fetchone()[
            "count"
        ],
        "bookings": db.execute("SELECT COUNT(*) AS count FROM bookings").fetchone()["count"],
    }
    recent_bookings = db.execute(
        """
        SELECT b.*, u.name AS user_name, t.name AS trek_name
        FROM bookings b
        JOIN users u ON u.id = b.user_id
        JOIN treks t ON t.id = b.trek_id
        ORDER BY b.id DESC
        LIMIT 6
        """
    ).fetchall()
    return render_template(
        "admin_dashboard.html", stats=stats, bookings=recent_bookings, active_page="dashboard"
    )


@app.route("/admin/treks")
@role_required("admin")
def admin_treks():
    db = get_db()
    q, like, prefix = search_clause("t")
    params = []
    where = ""
    if q:
        where = """
        WHERE CAST(t.id AS TEXT) = ?
           OR t.name LIKE ?
           OR t.location LIKE ?
           OR COALESCE(u.name, '') LIKE ?
        """
        params = [q, like, like, like]
    treks = db.execute(
        f"""
        SELECT t.*, u.name AS staff_name
        FROM treks t
        LEFT JOIN users u ON u.id = t.assigned_staff_id
        {where}
        ORDER BY t.start_date DESC, t.id DESC
        """,
        params,
    ).fetchall()
    return render_template("admin_treks.html", treks=treks, q=q, active_page="treks")


@app.route("/admin/treks/new", methods=("GET", "POST"))
@role_required("admin")
def admin_new_trek():
    if request.method == "POST":
        return save_trek()
    return render_template(
        "trek_form.html",
        trek=None,
        staff_members=get_staff_members(approved_only=True),
        active_page="treks",
    )


@app.route("/admin/treks/<int:trek_id>/edit", methods=("GET", "POST"))
@role_required("admin")
def admin_edit_trek(trek_id):
    trek = get_db().execute("SELECT * FROM treks WHERE id = ?", (trek_id,)).fetchone()
    if trek is None:
        abort(404)
    if request.method == "POST":
        return save_trek(trek_id)
    return render_template(
        "trek_form.html",
        trek=trek,
        staff_members=get_staff_members(approved_only=True),
        active_page="treks",
    )


def save_trek(trek_id=None):
    form = request.form
    name = form.get("name", "").strip()
    location = form.get("location", "").strip()
    difficulty = form.get("difficulty", "")
    duration_days = form.get("duration_days", "0")
    available_slots = form.get("available_slots", "0")
    assigned_staff_id = form.get("assigned_staff_id") or None
    status = form.get("status", "Pending")
    start_date = form.get("start_date", "")
    end_date = form.get("end_date", "")
    description = form.get("description", "").strip()

    errors = []
    try:
        duration_days = int(duration_days)
        available_slots = int(available_slots)
    except ValueError:
        errors.append("Duration and available slots must be numbers.")

    if not name or not location:
        errors.append("Trek name and location are required.")
    if difficulty not in DIFFICULTIES:
        errors.append("Please choose a valid difficulty.")
    if status not in TREK_STATUSES:
        errors.append("Please choose a valid trek status.")
    if not start_date or not end_date:
        errors.append("Start date and end date are required.")
    elif start_date > end_date:
        errors.append("End date must be on or after the start date.")
    if isinstance(duration_days, int) and duration_days < 1:
        errors.append("Duration must be at least 1 day.")
    if isinstance(available_slots, int) and available_slots < 0:
        errors.append("Available slots cannot be negative.")

    if errors:
        for error in errors:
            flash(error, "danger")
        trek = dict(form)
        trek["id"] = trek_id
        return render_template(
            "trek_form.html",
            trek=trek,
            staff_members=get_staff_members(approved_only=True),
            active_page="treks",
        )

    db = get_db()
    if trek_id:
        db.execute(
            """
            UPDATE treks
               SET name = ?, location = ?, difficulty = ?, duration_days = ?,
                   available_slots = ?, assigned_staff_id = ?, status = ?,
                   start_date = ?, end_date = ?, description = ?
             WHERE id = ?
            """,
            (
                name,
                location,
                difficulty,
                duration_days,
                available_slots,
                assigned_staff_id,
                status,
                start_date,
                end_date,
                description,
                trek_id,
            ),
        )
        flash("Trek updated successfully.", "success")
    else:
        db.execute(
            """
            INSERT INTO treks (
                name, location, difficulty, duration_days, available_slots,
                assigned_staff_id, status, start_date, end_date, description, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                location,
                difficulty,
                duration_days,
                available_slots,
                assigned_staff_id,
                status,
                start_date,
                end_date,
                description,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        flash("Trek added successfully.", "success")
    db.commit()
    return redirect(url_for("admin_treks"))


@app.route("/admin/treks/<int:trek_id>/delete", methods=("POST",))
@role_required("admin")
def admin_delete_trek(trek_id):
    get_db().execute("DELETE FROM treks WHERE id = ?", (trek_id,))
    get_db().commit()
    flash("Trek removed.", "info")
    return redirect(url_for("admin_treks"))


@app.route("/admin/staff")
@role_required("admin")
def admin_staff():
    status_filter = request.args.get("status", "pending")
    q, like, prefix = search_clause()
    valid_statuses = ["pending", "approved", "blacklisted", "rejected", "all"]
    if status_filter not in valid_statuses:
        status_filter = "pending"

    where = ["role = 'staff'"]
    params = []
    if status_filter != "all":
        where.append("status = ?")
        params.append(status_filter)
    if q:
        where.append("(CAST(id AS TEXT) = ? OR name LIKE ? OR email LIKE ? OR contact LIKE ?)")
        params.extend([q, like, like, like])
    staff = get_db().execute(
        f"SELECT * FROM users WHERE {' AND '.join(where)} ORDER BY created_at DESC",
        params,
    ).fetchall()
    counts = {
        status: get_db()
        .execute(
            "SELECT COUNT(*) AS count FROM users WHERE role = 'staff' AND status = ?",
            (status,),
        )
        .fetchone()["count"]
        for status in ["pending", "approved", "blacklisted", "rejected"]
    }
    return render_template(
        "admin_staff.html",
        staff=staff,
        status_filter=status_filter,
        counts=counts,
        q=q,
        active_page="staff",
    )


@app.route("/admin/staff/<int:staff_id>/<action>", methods=("POST",))
@role_required("admin")
def admin_staff_action(staff_id, action):
    actions = {
        "approve": "approved",
        "reject": "rejected",
        "blacklist": "blacklisted",
        "restore": "approved",
    }
    if action not in actions:
        abort(404)
    get_db().execute(
        "UPDATE users SET status = ? WHERE id = ? AND role = 'staff'",
        (actions[action], staff_id),
    )
    get_db().commit()
    flash("Staff status updated.", "success")
    return redirect(request.referrer or url_for("admin_staff"))


@app.route("/admin/users")
@role_required("admin")
def admin_users():
    q, like, prefix = search_clause()
    params = []
    where = "WHERE role = 'user'"
    if q:
        where += " AND (CAST(id AS TEXT) = ? OR name LIKE ? OR email LIKE ? OR contact LIKE ?)"
        params = [q, like, like, like]
    users = get_db().execute(
        f"SELECT * FROM users {where} ORDER BY created_at DESC", params
    ).fetchall()
    return render_template("admin_users.html", users=users, q=q, active_page="users")


@app.route("/admin/users/<int:user_id>/<action>", methods=("POST",))
@role_required("admin")
def admin_user_action(user_id, action):
    if action not in {"blacklist", "restore"}:
        abort(404)
    status = "blacklisted" if action == "blacklist" else "approved"
    get_db().execute(
        "UPDATE users SET status = ? WHERE id = ? AND role = 'user'", (status, user_id)
    )
    get_db().commit()
    flash("User status updated.", "success")
    return redirect(request.referrer or url_for("admin_users"))


@app.route("/admin/bookings")
@role_required("admin")
def admin_bookings():
    q, like, prefix = search_clause()
    params = []
    where = ""
    if q:
        where = """
        WHERE CAST(b.id AS TEXT) = ?
           OR u.name LIKE ?
           OR t.name LIKE ?
           OR b.status LIKE ?
        """
        params = [q, like, like, like]
    bookings = get_db().execute(
        f"""
        SELECT b.*, u.name AS user_name, u.email AS user_email, t.name AS trek_name
        FROM bookings b
        JOIN users u ON u.id = b.user_id
        JOIN treks t ON t.id = b.trek_id
        {where}
        ORDER BY b.booking_date DESC, b.id DESC
        """,
        params,
    ).fetchall()
    return render_template("admin_bookings.html", bookings=bookings, q=q, active_page="bookings")


@app.route("/admin/search")
@role_required("admin")
def admin_search():
    q, like, prefix = search_clause()
    treks = users = staff = []
    if q:
        treks = get_db().execute(
            """
            SELECT id, name, location, status
            FROM treks
            WHERE CAST(id AS TEXT) = ? OR name LIKE ? OR location LIKE ?
            ORDER BY id DESC
            """,
            (q, like, like),
        ).fetchall()
        users = get_db().execute(
            """
            SELECT id, name, email, status
            FROM users
            WHERE role = 'user'
              AND (CAST(id AS TEXT) = ? OR name LIKE ? OR email LIKE ?)
            ORDER BY id DESC
            """,
            (q, like, like),
        ).fetchall()
        staff = get_db().execute(
            """
            SELECT id, name, email, status
            FROM users
            WHERE role = 'staff'
              AND (CAST(id AS TEXT) = ? OR name LIKE ? OR email LIKE ?)
            ORDER BY id DESC
            """,
            (q, like, like),
        ).fetchall()
    return render_template(
        "admin_search.html",
        q=q,
        treks=treks,
        users=users,
        staff=staff,
        active_page="search",
    )


@app.route("/staff/pending")
@login_required
def staff_pending():
    if g.user["role"] != "staff":
        return redirect(dashboard_url_for(g.user))
    if g.user["status"] == "approved":
        return redirect(url_for("staff_dashboard"))
    return render_template("staff_pending.html", active_page="dashboard")


@app.route("/staff/dashboard")
@role_required("staff")
def staff_dashboard():
    db = get_db()
    treks = db.execute(
        """
        SELECT t.*,
               (SELECT COUNT(*) FROM bookings b
                 WHERE b.trek_id = t.id AND b.status IN ('Booked', 'Completed')) AS participants
        FROM treks t
        WHERE t.assigned_staff_id = ?
        ORDER BY t.start_date
        """,
        (g.user["id"],),
    ).fetchall()
    stats = {
        "assigned": len(treks),
        "participants": sum(row["participants"] for row in treks),
        "open": sum(1 for row in treks if row["status"] == "Open"),
    }
    return render_template(
        "staff_dashboard.html", treks=treks, stats=stats, active_page="dashboard"
    )


@app.route("/staff/treks/<int:trek_id>", methods=("GET", "POST"))
@role_required("staff")
def staff_trek_detail(trek_id):
    db = get_db()
    trek = db.execute(
        "SELECT * FROM treks WHERE id = ? AND assigned_staff_id = ?", (trek_id, g.user["id"])
    ).fetchone()
    if trek is None:
        abort(404)

    if request.method == "POST":
        try:
            available_slots = int(request.form.get("available_slots", "0"))
        except ValueError:
            flash("Available slots must be a number.", "danger")
            return redirect(url_for("staff_trek_detail", trek_id=trek_id))
        status = request.form.get("status", "")
        if available_slots < 0:
            flash("Available slots cannot be negative.", "danger")
        elif status not in ["Open", "Closed", "Completed"]:
            flash("Staff can set trek status to Open, Closed, or Completed.", "danger")
        else:
            db.execute(
                "UPDATE treks SET available_slots = ?, status = ? WHERE id = ?",
                (available_slots, status, trek_id),
            )
            if status == "Completed":
                db.execute(
                    "UPDATE bookings SET status = 'Completed' WHERE trek_id = ? AND status = 'Booked'",
                    (trek_id,),
                )
            db.commit()
            flash("Trek details updated.", "success")
        return redirect(url_for("staff_trek_detail", trek_id=trek_id))

    participants = db.execute(
        """
        SELECT b.*, u.name AS user_name, u.email AS user_email, u.contact AS user_contact
        FROM bookings b
        JOIN users u ON u.id = b.user_id
        WHERE b.trek_id = ?
        ORDER BY b.booking_date DESC
        """,
        (trek_id,),
    ).fetchall()
    return render_template(
        "staff_trek_detail.html",
        trek=trek,
        participants=participants,
        active_page="my_treks",
    )


@app.route("/staff/participants")
@role_required("staff")
def staff_participants():
    participants = get_db().execute(
        """
        SELECT b.*, u.name AS user_name, u.email AS user_email, u.contact AS user_contact,
               t.name AS trek_name
        FROM bookings b
        JOIN users u ON u.id = b.user_id
        JOIN treks t ON t.id = b.trek_id
        WHERE t.assigned_staff_id = ?
        ORDER BY t.start_date, u.name
        """,
        (g.user["id"],),
    ).fetchall()
    return render_template(
        "staff_participants.html", participants=participants, active_page="participants"
    )


@app.route("/staff/profile")
@role_required("staff")
def staff_profile():
    return render_template("profile.html", active_page="profile")


@app.route("/user/dashboard")
@role_required("user")
def user_dashboard():
    db = get_db()
    q = request.args.get("q", "").strip()
    difficulty = request.args.get("difficulty", "")
    location = request.args.get("location", "")
    where = ["status IN ('Approved', 'Open')"]
    params = []
    if q:
        where.append("(name LIKE ? OR location LIKE ?)")
        params.extend([f"%{q}%", f"%{q}%"])
    if difficulty:
        where.append("difficulty = ?")
        params.append(difficulty)
    if location:
        where.append("location = ?")
        params.append(location)

    treks = db.execute(
        f"SELECT * FROM treks WHERE {' AND '.join(where)} ORDER BY start_date",
        params,
    ).fetchall()
    locations = db.execute(
        "SELECT DISTINCT location FROM treks WHERE status IN ('Approved', 'Open') ORDER BY location"
    ).fetchall()
    bookings = db.execute(
        """
        SELECT b.*, t.name AS trek_name, t.start_date, t.end_date
        FROM bookings b
        JOIN treks t ON t.id = b.trek_id
        WHERE b.user_id = ?
        ORDER BY b.id DESC
        LIMIT 5
        """,
        (g.user["id"],),
    ).fetchall()
    return render_template(
        "user_dashboard.html",
        treks=treks,
        bookings=bookings,
        locations=locations,
        q=q,
        difficulty=difficulty,
        location=location,
        active_page="dashboard",
    )


@app.route("/user/treks/<int:trek_id>")
@role_required("user")
def user_trek_detail(trek_id):
    trek = get_db().execute("SELECT * FROM treks WHERE id = ?", (trek_id,)).fetchone()
    if trek is None:
        abort(404)
    existing = get_db().execute(
        """
        SELECT * FROM bookings
        WHERE user_id = ? AND trek_id = ? AND status = 'Booked'
        """,
        (g.user["id"], trek_id),
    ).fetchone()
    return render_template(
        "user_trek_detail.html", trek=trek, existing=existing, active_page="browse"
    )


@app.route("/user/treks/<int:trek_id>/book", methods=("POST",))
@role_required("user")
def user_book_trek(trek_id):
    db = get_db()
    trek = db.execute(
        "SELECT * FROM treks WHERE id = ? AND status = 'Open'", (trek_id,)
    ).fetchone()
    if trek is None:
        flash("This trek is not open for booking.", "warning")
        return redirect(url_for("user_dashboard"))
    if trek["available_slots"] <= 0:
        flash("No slots are available for this trek.", "warning")
        return redirect(url_for("user_trek_detail", trek_id=trek_id))

    existing = db.execute(
        """
        SELECT * FROM bookings
        WHERE user_id = ? AND trek_id = ? AND status = 'Booked'
        """,
        (g.user["id"], trek_id),
    ).fetchone()
    if existing:
        flash("You already have an active booking for this trek.", "info")
        return redirect(url_for("user_bookings"))

    db.execute(
        """
        INSERT INTO bookings (user_id, trek_id, booking_date, status)
        VALUES (?, ?, ?, 'Booked')
        """,
        (g.user["id"], trek_id, date.today().isoformat()),
    )
    db.execute(
        "UPDATE treks SET available_slots = available_slots - 1 WHERE id = ?",
        (trek_id,),
    )
    db.commit()
    flash("Trek booked successfully.", "success")
    return redirect(url_for("user_bookings"))


@app.route("/user/bookings")
@role_required("user")
def user_bookings():
    bookings = get_db().execute(
        """
        SELECT b.*, t.name AS trek_name, t.location, t.start_date, t.end_date, t.status AS trek_status
        FROM bookings b
        JOIN treks t ON t.id = b.trek_id
        WHERE b.user_id = ?
        ORDER BY b.booking_date DESC, b.id DESC
        """,
        (g.user["id"],),
    ).fetchall()
    return render_template("user_bookings.html", bookings=bookings, active_page="bookings")


@app.route("/user/bookings/<int:booking_id>/cancel", methods=("POST",))
@role_required("user")
def user_cancel_booking(booking_id):
    db = get_db()
    booking = db.execute(
        "SELECT * FROM bookings WHERE id = ? AND user_id = ?", (booking_id, g.user["id"])
    ).fetchone()
    if booking is None:
        abort(404)
    if booking["status"] != "Booked":
        flash("Only booked treks can be cancelled.", "warning")
        return redirect(url_for("user_bookings"))
    db.execute("UPDATE bookings SET status = 'Cancelled' WHERE id = ?", (booking_id,))
    db.execute(
        """
        UPDATE treks
           SET available_slots = available_slots + 1
         WHERE id = ? AND status IN ('Open', 'Closed')
        """,
        (booking["trek_id"],),
    )
    db.commit()
    flash("Booking cancelled.", "info")
    return redirect(url_for("user_bookings"))


@app.route("/user/history")
@role_required("user")
def user_history():
    bookings = get_db().execute(
        """
        SELECT b.*, t.name AS trek_name, t.location, t.start_date, t.end_date
        FROM bookings b
        JOIN treks t ON t.id = b.trek_id
        WHERE b.user_id = ? AND b.status = 'Completed'
        ORDER BY t.end_date DESC
        """,
        (g.user["id"],),
    ).fetchall()
    return render_template("user_history.html", bookings=bookings, active_page="history")


@app.route("/user/profile")
@role_required("user")
def user_profile():
    return render_template("profile.html", active_page="profile")


@app.errorhandler(403)
def forbidden(error):
    return render_template("error.html", code=403, message="You do not have access to this page."), 403


@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404, message="The requested page was not found."), 404


if __name__ == "__main__":
    with app.app_context():
        init_db()
    app.run(debug=True)

```

## requirements.txt
```text
Flask>=3.0,<4

```

## README.md
```markdown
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

Open `http://127.0.0.1:5000`.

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

```

## static/css/styles.css
```css
:root {
    --app-bg: #f5f7fb;
    --panel-bg: #ffffff;
    --border: #d9dee8;
    --text: #1f2937;
    --muted: #64748b;
    --accent: #2563eb;
    --accent-dark: #1d4ed8;
    --success: #12805c;
    --sidebar: #ffffff;
}

* {
    letter-spacing: 0;
}

body {
    min-height: 100vh;
    background: var(--app-bg);
    color: var(--text);
}

a {
    text-decoration: none;
}

.app-shell {
    display: flex;
    min-height: 100vh;
}

.sidebar {
    width: 248px;
    flex: 0 0 248px;
    background: var(--sidebar);
    border-right: 1px solid var(--border);
    padding: 18px 14px;
}

.brand {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 6px 8px 18px;
    border-bottom: 1px solid var(--border);
    margin-bottom: 14px;
}

.brand small,
.user-chip small,
.eyebrow,
.panel p,
.form-text {
    color: var(--muted);
}

.brand-mark {
    display: inline-flex;
    width: 42px;
    height: 42px;
    align-items: center;
    justify-content: center;
    border-radius: 8px;
    color: #ffffff;
    background: linear-gradient(135deg, #2563eb, #12805c);
    font-weight: 800;
}

.sidebar .nav-link {
    color: #334155;
    border-radius: 8px;
    padding: 10px 12px;
    margin: 2px 0;
    font-weight: 600;
}

.sidebar .nav-link:hover,
.sidebar .nav-link.active {
    background: #eaf1ff;
    color: var(--accent-dark);
}

.main-panel {
    flex: 1;
    min-width: 0;
    padding: 22px;
}

.topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 18px;
    margin-bottom: 18px;
}

.topbar h1 {
    margin: 4px 0 0;
    font-size: 1.55rem;
    font-weight: 800;
}

.eyebrow {
    font-size: 0.78rem;
    font-weight: 700;
    text-transform: uppercase;
}

.user-chip {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    min-width: 180px;
    padding: 8px 12px;
    border: 1px solid var(--border);
    border-radius: 8px;
    background: #ffffff;
}

.flash-stack {
    margin-bottom: 16px;
}

.metric-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(150px, 1fr));
    gap: 14px;
    margin-bottom: 16px;
}

.metric-grid.compact {
    grid-template-columns: repeat(3, minmax(160px, 1fr));
}

.metric-card,
.panel,
.auth-card {
    background: var(--panel-bg);
    border: 1px solid var(--border);
    border-radius: 8px;
    box-shadow: 0 8px 20px rgba(15, 23, 42, 0.04);
}

.metric-card {
    padding: 18px;
}

.metric-card span {
    display: block;
    color: var(--muted);
    font-size: 0.9rem;
    margin-bottom: 8px;
}

.metric-card strong {
    display: block;
    font-size: 1.9rem;
    line-height: 1;
}

.panel {
    padding: 18px;
    margin-bottom: 16px;
}

.panel-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    margin-bottom: 14px;
}

.panel h2 {
    font-size: 1.05rem;
    font-weight: 800;
    margin: 0;
}

.panel p {
    margin: 4px 0 0;
}

.table {
    margin-bottom: 0;
}

.table thead th {
    color: #475569;
    background: #f8fafc;
    font-size: 0.82rem;
    white-space: nowrap;
}

.table td {
    vertical-align: middle;
}

.table-actions {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
    flex-wrap: wrap;
}

.search-row,
.filter-row {
    display: grid;
    grid-template-columns: minmax(180px, 1fr) auto;
    gap: 10px;
    margin-bottom: 14px;
}

.filter-row {
    grid-template-columns: minmax(180px, 1fr) minmax(150px, 200px) minmax(150px, 200px) auto;
}

.tabs {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    margin-bottom: 14px;
}

.tab {
    padding: 8px 12px;
    border: 1px solid var(--border);
    border-radius: 8px;
    color: #334155;
    background: #ffffff;
    font-weight: 700;
}

.tab.active {
    color: var(--accent-dark);
    background: #eaf1ff;
    border-color: #c7d8ff;
}

.form-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 16px;
}

.form-grid-full,
.form-grid-actions {
    grid-column: 1 / -1;
}

.form-grid-actions {
    display: flex;
    justify-content: flex-end;
    gap: 10px;
}

.detail-grid {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(260px, 360px);
    gap: 24px;
}

.detail-list {
    display: grid;
    grid-template-columns: 150px minmax(0, 1fr);
    gap: 10px 16px;
    margin: 14px 0 0;
}

.detail-list dt {
    color: var(--muted);
    font-weight: 700;
}

.detail-list dd {
    margin: 0;
}

.status-form {
    display: grid;
    gap: 12px;
    align-content: start;
}

.result-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 16px;
}

.auth-page {
    min-height: 100vh;
    display: grid;
    place-items: center;
    padding: 24px;
    background:
        linear-gradient(rgba(245, 247, 251, 0.92), rgba(245, 247, 251, 0.92)),
        url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='900' height='600' viewBox='0 0 900 600'%3E%3Cpath fill='%23d7e7ff' d='M0 450 180 250l110 130 95-210 185 280 95-120 235 190v80H0z'/%3E%3Cpath fill='%23d3eee1' d='M0 520 160 340l130 100 100-155 160 210 130-115 220 130v90H0z'/%3E%3C/svg%3E");
    background-size: cover;
    background-position: center bottom;
}

.auth-card {
    width: min(100%, 430px);
    padding: 28px;
}

.auth-card.wide {
    width: min(100%, 660px);
}

.auth-heading {
    text-align: center;
    margin-bottom: 22px;
}

.auth-heading h1 {
    margin: 12px 0 4px;
    font-size: 1.55rem;
    font-weight: 800;
}

.auth-heading p,
.auth-switch,
.demo-logins {
    color: var(--muted);
}

.auth-switch {
    text-align: center;
    margin: 18px 0 0;
}

.demo-logins {
    display: grid;
    gap: 3px;
    padding-top: 16px;
    margin-top: 16px;
    border-top: 1px solid var(--border);
}

.demo-logins span {
    color: var(--text);
    font-weight: 800;
}

.empty-state {
    display: grid;
    justify-items: start;
    gap: 12px;
    min-height: 220px;
    align-content: center;
}

.trek-detail {
    display: grid;
    grid-template-columns: 280px minmax(0, 1fr);
    gap: 28px;
    margin-top: 12px;
}

.trek-visual {
    position: relative;
    min-height: 180px;
    border-radius: 8px;
    background: linear-gradient(180deg, #d7e7ff, #eef6ff);
    overflow: hidden;
}

.mountain-shape::before,
.mountain-shape::after {
    content: "";
    position: absolute;
    bottom: 24px;
    width: 0;
    height: 0;
    border-left: 90px solid transparent;
    border-right: 90px solid transparent;
}

.mountain-shape::before {
    left: 24px;
    border-bottom: 120px solid #64748b;
}

.mountain-shape::after {
    left: 104px;
    border-bottom: 150px solid #475569;
}

.description-block {
    margin-top: 18px;
}

.back-link {
    display: inline-block;
    margin-bottom: 6px;
    font-weight: 700;
}

.profile-panel {
    max-width: 640px;
}

.btn,
.form-control,
.form-select,
.alert,
.badge {
    border-radius: 8px;
}

.btn-primary {
    background: var(--accent);
    border-color: var(--accent);
}

.btn-primary:hover,
.btn-primary:focus {
    background: var(--accent-dark);
    border-color: var(--accent-dark);
}

@media (max-width: 1050px) {
    .metric-grid,
    .metric-grid.compact,
    .result-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .filter-row {
        grid-template-columns: 1fr 1fr;
    }
}

@media (max-width: 820px) {
    .app-shell {
        display: block;
    }

    .sidebar {
        width: 100%;
        border-right: 0;
        border-bottom: 1px solid var(--border);
    }

    .sidebar .nav {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 4px;
    }

    .main-panel {
        padding: 16px;
    }

    .topbar,
    .panel-header {
        align-items: flex-start;
        flex-direction: column;
    }

    .user-chip {
        align-items: flex-start;
        width: 100%;
    }

    .metric-grid,
    .metric-grid.compact,
    .form-grid,
    .detail-grid,
    .trek-detail,
    .result-grid,
    .filter-row,
    .search-row {
        grid-template-columns: 1fr;
    }

    .form-grid-actions {
        justify-content: stretch;
    }

    .form-grid-actions .btn,
    .form-grid-actions form,
    .form-grid-actions button {
        width: 100%;
    }

    .detail-list {
        grid-template-columns: 1fr;
        gap: 4px;
    }
}

```

## templates/base.html
```html
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{% block title %}Trekking Management Application{% endblock %}</title>
    <link rel="stylesheet" href="{{ url_for('static', filename='css/bootstrap.min.css') }}">
    <link rel="stylesheet" href="{{ url_for('static', filename='css/styles.css') }}">
</head>
<body>
{% macro badge(status) -%}
    {% set style = {
        'Open': 'success', 'Approved': 'primary', 'Pending': 'warning',
        'Closed': 'secondary', 'Completed': 'info',
        'Booked': 'success', 'Cancelled': 'danger',
        'approved': 'success', 'pending': 'warning',
        'blacklisted': 'danger', 'rejected': 'secondary'
    }.get(status, 'secondary') %}
    <span class="badge text-bg-{{ style }}">{{ status }}</span>
{%- endmacro %}

{% macro nav_item(endpoint, label, key) -%}
    <a class="nav-link {% if active_page == key %}active{% endif %}" href="{{ url_for(endpoint) }}">{{ label }}</a>
{%- endmacro %}

{% if current_user %}
<div class="app-shell">
    <aside class="sidebar">
        <div class="brand">
            <span class="brand-mark">TM</span>
            <div>
                <strong>Trekking Management</strong>
                <small>{{ current_user.role|title }}</small>
            </div>
        </div>
        <nav class="nav flex-column">
            {% if current_user.role == 'admin' %}
                {{ nav_item('admin_dashboard', 'Dashboard', 'dashboard') }}
                {{ nav_item('admin_treks', 'Treks', 'treks') }}
                {{ nav_item('admin_staff', 'Staff', 'staff') }}
                {{ nav_item('admin_users', 'Users', 'users') }}
                {{ nav_item('admin_bookings', 'Bookings', 'bookings') }}
                {{ nav_item('admin_search', 'Search', 'search') }}
            {% elif current_user.role == 'staff' %}
                {{ nav_item('staff_dashboard', 'Dashboard', 'dashboard') }}
                {% if current_user.status == 'approved' %}
                    {{ nav_item('staff_dashboard', 'My Treks', 'my_treks') }}
                    {{ nav_item('staff_participants', 'Participants', 'participants') }}
                    {{ nav_item('staff_profile', 'Profile', 'profile') }}
                {% endif %}
            {% else %}
                {{ nav_item('user_dashboard', 'Dashboard', 'dashboard') }}
                {{ nav_item('user_dashboard', 'Browse Treks', 'browse') }}
                {{ nav_item('user_bookings', 'My Bookings', 'bookings') }}
                {{ nav_item('user_history', 'History', 'history') }}
                {{ nav_item('user_profile', 'Profile', 'profile') }}
            {% endif %}
            <a class="nav-link" href="{{ url_for('logout') }}">Logout</a>
        </nav>
    </aside>

    <main class="main-panel">
        <header class="topbar">
            <div>
                <span class="eyebrow">Trekking Management Application</span>
                <h1>{% block page_title %}{% endblock %}</h1>
            </div>
            <div class="user-chip">
                <span>{{ current_user.name }}</span>
                <small>{{ current_user.email }}</small>
            </div>
        </header>
        {% include "_flash.html" %}
        {% block content %}{% endblock %}
    </main>
</div>
{% else %}
<main class="auth-page">
    {% include "_flash.html" %}
    {% block auth_content %}{% endblock %}
</main>
{% endif %}
</body>
</html>

```

## templates/_flash.html
```html
{% with messages = get_flashed_messages(with_categories=true) %}
    {% if messages %}
        <div class="flash-stack">
            {% for category, message in messages %}
                <div class="alert alert-{{ category }} mb-2" role="alert">{{ message }}</div>
            {% endfor %}
        </div>
    {% endif %}
{% endwith %}

```

## templates/login.html
```html
{% extends "base.html" %}
{% block title %}Login - Trekking Management{% endblock %}
{% block auth_content %}
<section class="auth-card">
    <div class="auth-heading">
        <span class="brand-mark mx-auto">TM</span>
        <h1>Login</h1>
        <p>Trekking Management Application</p>
    </div>
    <form method="post" class="vstack gap-3">
        <div>
            <label class="form-label" for="email">Email</label>
            <input class="form-control" id="email" name="email" type="email" required autofocus>
        </div>
        <div>
            <label class="form-label" for="password">Password</label>
            <input class="form-control" id="password" name="password" type="password" required>
        </div>
        <button class="btn btn-primary w-100" type="submit">Login</button>
    </form>
    <p class="auth-switch">Do not have an account? <a href="{{ url_for('register') }}">Register here</a></p>
    <div class="demo-logins">
        <span>Demo logins</span>
        <small>Admin: admin@trek.com / admin123</small>
        <small>Staff: staff@trek.com / staff123</small>
        <small>User: user@trek.com / user123</small>
    </div>
</section>
{% endblock %}

```

## templates/register.html
```html
{% extends "base.html" %}
{% block title %}Register - Trekking Management{% endblock %}
{% block auth_content %}
<section class="auth-card wide">
    <div class="auth-heading">
        <span class="brand-mark mx-auto">TM</span>
        <h1>Register</h1>
        <p>Create a trekker or staff account</p>
    </div>
    <form method="post" class="vstack gap-3">
        <div>
            <label class="form-label" for="name">Full Name</label>
            <input class="form-control" id="name" name="name" required>
        </div>
        <div class="row g-3">
            <div class="col-md-6">
                <label class="form-label" for="email">Email</label>
                <input class="form-control" id="email" name="email" type="email" required>
            </div>
            <div class="col-md-6">
                <label class="form-label" for="contact">Contact Details</label>
                <input class="form-control" id="contact" name="contact">
            </div>
        </div>
        <div class="row g-3">
            <div class="col-md-6">
                <label class="form-label" for="password">Password</label>
                <input class="form-control" id="password" name="password" type="password" minlength="6" required>
            </div>
            <div class="col-md-6">
                <label class="form-label" for="confirm_password">Confirm Password</label>
                <input class="form-control" id="confirm_password" name="confirm_password" type="password" minlength="6" required>
            </div>
        </div>
        <div>
            <label class="form-label" for="role">I am a</label>
            <select class="form-select" id="role" name="role" required>
                <option value="user">User (Trekker)</option>
                <option value="staff">Trek Staff</option>
            </select>
            <div class="form-text">Staff accounts are reviewed by the admin before dashboard access.</div>
        </div>
        <button class="btn btn-primary w-100" type="submit">Register</button>
    </form>
    <p class="auth-switch">Already have an account? <a href="{{ url_for('login') }}">Login here</a></p>
</section>
{% endblock %}

```

## templates/error.html
```html
{% extends "base.html" %}
{% block title %}{{ code }} - Trekking Management{% endblock %}
{% block page_title %}{{ code }}{% endblock %}
{% block content %}
<section class="panel empty-state">
    <h2>{{ message }}</h2>
    <a class="btn btn-primary" href="{{ url_for('index') }}">Go to dashboard</a>
</section>
{% endblock %}

```

## templates/admin_dashboard.html
```html
{% extends "base.html" %}
{% block title %}Admin Dashboard - Trekking Management{% endblock %}
{% block page_title %}Dashboard{% endblock %}
{% block content %}
<section class="metric-grid">
    <div class="metric-card">
        <span>Total Treks</span>
        <strong>{{ stats.treks }}</strong>
    </div>
    <div class="metric-card">
        <span>Total Users</span>
        <strong>{{ stats.users }}</strong>
    </div>
    <div class="metric-card">
        <span>Total Staff</span>
        <strong>{{ stats.staff }}</strong>
    </div>
    <div class="metric-card">
        <span>Total Bookings</span>
        <strong>{{ stats.bookings }}</strong>
    </div>
</section>

<section class="panel">
    <div class="panel-header">
        <h2>Recent Bookings</h2>
        <a class="btn btn-outline-primary btn-sm" href="{{ url_for('admin_bookings') }}">View All</a>
    </div>
    <div class="table-responsive">
        <table class="table align-middle">
            <thead>
                <tr>
                    <th>Booking ID</th>
                    <th>User</th>
                    <th>Trek</th>
                    <th>Booking Date</th>
                    <th>Status</th>
                </tr>
            </thead>
            <tbody>
                {% for booking in bookings %}
                <tr>
                    <td>B{{ "%03d"|format(booking.id) }}</td>
                    <td>{{ booking.user_name }}</td>
                    <td>{{ booking.trek_name }}</td>
                    <td>{{ booking.booking_date }}</td>
                    <td>{{ badge(booking.status) }}</td>
                </tr>
                {% else %}
                <tr><td colspan="5" class="text-center text-muted">No bookings yet.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</section>
{% endblock %}

```

## templates/admin_treks.html
```html
{% extends "base.html" %}
{% block title %}Manage Treks - Trekking Management{% endblock %}
{% block page_title %}Treks{% endblock %}
{% block content %}
<section class="panel">
    <div class="panel-header">
        <div>
            <h2>Manage Treks</h2>
            <p>Search by trek ID, name, location, or assigned staff.</p>
        </div>
        <a class="btn btn-primary" href="{{ url_for('admin_new_trek') }}">Add New Trek</a>
    </div>
    <form class="search-row" method="get">
        <input class="form-control" name="q" value="{{ q }}" placeholder="Search treks">
        <button class="btn btn-outline-primary" type="submit">Search</button>
    </form>
    <div class="table-responsive">
        <table class="table align-middle">
            <thead>
                <tr>
                    <th>ID</th>
                    <th>Trek Name</th>
                    <th>Location</th>
                    <th>Difficulty</th>
                    <th>Slots</th>
                    <th>Staff</th>
                    <th>Status</th>
                    <th>Dates</th>
                    <th class="text-end">Actions</th>
                </tr>
            </thead>
            <tbody>
                {% for trek in treks %}
                <tr>
                    <td>{{ trek.id }}</td>
                    <td>{{ trek.name }}</td>
                    <td>{{ trek.location }}</td>
                    <td>{{ trek.difficulty }}</td>
                    <td>{{ trek.available_slots }}</td>
                    <td>{{ trek.staff_name or 'Unassigned' }}</td>
                    <td>{{ badge(trek.status) }}</td>
                    <td>{{ trek.start_date }} to {{ trek.end_date }}</td>
                    <td>
                        <div class="table-actions">
                            <a class="btn btn-outline-primary btn-sm" href="{{ url_for('admin_edit_trek', trek_id=trek.id) }}">Edit</a>
                            <form method="post" action="{{ url_for('admin_delete_trek', trek_id=trek.id) }}">
                                <button class="btn btn-outline-danger btn-sm" type="submit">Remove</button>
                            </form>
                        </div>
                    </td>
                </tr>
                {% else %}
                <tr><td colspan="9" class="text-center text-muted">No treks found.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</section>
{% endblock %}

```

## templates/trek_form.html
```html
{% extends "base.html" %}
{% block title %}{% if trek %}Edit{% else %}Add{% endif %} Trek - Trekking Management{% endblock %}
{% block page_title %}{% if trek %}Edit Trek{% else %}Add New Trek{% endif %}{% endblock %}
{% block content %}
<section class="panel">
    <form method="post" class="form-grid">
        <div>
            <label class="form-label" for="name">Trek Name</label>
            <input class="form-control" id="name" name="name" value="{{ trek.name if trek else '' }}" required>
        </div>
        <div>
            <label class="form-label" for="location">Location</label>
            <input class="form-control" id="location" name="location" value="{{ trek.location if trek else '' }}" required>
        </div>
        <div>
            <label class="form-label" for="difficulty">Difficulty</label>
            <select class="form-select" id="difficulty" name="difficulty" required>
                {% for option in difficulties %}
                    <option value="{{ option }}" {% if trek and trek.difficulty == option %}selected{% endif %}>{{ option }}</option>
                {% endfor %}
            </select>
        </div>
        <div>
            <label class="form-label" for="duration_days">Duration (Days)</label>
            <input class="form-control" id="duration_days" name="duration_days" type="number" min="1" value="{{ trek.duration_days if trek else '' }}" required>
        </div>
        <div>
            <label class="form-label" for="available_slots">Available Slots</label>
            <input class="form-control" id="available_slots" name="available_slots" type="number" min="0" value="{{ trek.available_slots if trek else '' }}" required>
        </div>
        <div>
            <label class="form-label" for="assigned_staff_id">Assign Staff</label>
            <select class="form-select" id="assigned_staff_id" name="assigned_staff_id">
                <option value="">Unassigned</option>
                {% for staff in staff_members %}
                    <option value="{{ staff.id }}" {% if trek and trek.assigned_staff_id == staff.id %}selected{% endif %}>{{ staff.name }} (S{{ "%03d"|format(staff.id) }})</option>
                {% endfor %}
            </select>
        </div>
        <div>
            <label class="form-label" for="status">Status</label>
            <select class="form-select" id="status" name="status" required>
                {% for option in trek_statuses %}
                    <option value="{{ option }}" {% if trek and trek.status == option %}selected{% endif %}>{{ option }}</option>
                {% endfor %}
            </select>
        </div>
        <div>
            <label class="form-label" for="start_date">Start Date</label>
            <input class="form-control" id="start_date" name="start_date" type="date" value="{{ trek.start_date if trek else '' }}" required>
        </div>
        <div>
            <label class="form-label" for="end_date">End Date</label>
            <input class="form-control" id="end_date" name="end_date" type="date" value="{{ trek.end_date if trek else '' }}" required>
        </div>
        <div class="form-grid-full">
            <label class="form-label" for="description">Description</label>
            <textarea class="form-control" id="description" name="description" rows="4">{{ trek.description if trek else '' }}</textarea>
        </div>
        <div class="form-grid-actions">
            <a class="btn btn-outline-secondary" href="{{ url_for('admin_treks') }}">Cancel</a>
            <button class="btn btn-primary" type="submit">Save</button>
        </div>
    </form>
</section>
{% endblock %}

```

## templates/admin_staff.html
```html
{% extends "base.html" %}
{% block title %}Manage Staff - Trekking Management{% endblock %}
{% block page_title %}Staff{% endblock %}
{% block content %}
<section class="panel">
    <div class="panel-header">
        <div>
            <h2>Staff Requests</h2>
            <p>Approve, reject, blacklist, or restore trek staff accounts.</p>
        </div>
    </div>
    <div class="tabs">
        {% for key, label in [('pending', 'Pending'), ('approved', 'Approved'), ('blacklisted', 'Blacklisted'), ('rejected', 'Rejected'), ('all', 'All')] %}
            <a class="tab {% if status_filter == key %}active{% endif %}" href="{{ url_for('admin_staff', status=key, q=q) }}">
                {{ label }}{% if key in counts %} ({{ counts[key] }}){% endif %}
            </a>
        {% endfor %}
    </div>
    <form class="search-row" method="get">
        <input type="hidden" name="status" value="{{ status_filter }}">
        <input class="form-control" name="q" value="{{ q }}" placeholder="Search staff by ID, name, email, or contact">
        <button class="btn btn-outline-primary" type="submit">Search</button>
    </form>
    <div class="table-responsive">
        <table class="table align-middle">
            <thead>
                <tr>
                    <th>Staff ID</th>
                    <th>Name</th>
                    <th>Email</th>
                    <th>Contact</th>
                    <th>Status</th>
                    <th class="text-end">Action</th>
                </tr>
            </thead>
            <tbody>
                {% for member in staff %}
                <tr>
                    <td>S{{ "%03d"|format(member.id) }}</td>
                    <td>{{ member.name }}</td>
                    <td>{{ member.email }}</td>
                    <td>{{ member.contact or '-' }}</td>
                    <td>{{ badge(member.status) }}</td>
                    <td>
                        <div class="table-actions">
                            {% if member.status == 'pending' or member.status == 'rejected' %}
                            <form method="post" action="{{ url_for('admin_staff_action', staff_id=member.id, action='approve') }}">
                                <button class="btn btn-success btn-sm" type="submit">Approve</button>
                            </form>
                            {% endif %}
                            {% if member.status == 'pending' %}
                            <form method="post" action="{{ url_for('admin_staff_action', staff_id=member.id, action='reject') }}">
                                <button class="btn btn-outline-danger btn-sm" type="submit">Reject</button>
                            </form>
                            {% endif %}
                            {% if member.status != 'blacklisted' %}
                            <form method="post" action="{{ url_for('admin_staff_action', staff_id=member.id, action='blacklist') }}">
                                <button class="btn btn-outline-danger btn-sm" type="submit">Blacklist</button>
                            </form>
                            {% else %}
                            <form method="post" action="{{ url_for('admin_staff_action', staff_id=member.id, action='restore') }}">
                                <button class="btn btn-outline-primary btn-sm" type="submit">Restore</button>
                            </form>
                            {% endif %}
                        </div>
                    </td>
                </tr>
                {% else %}
                <tr><td colspan="6" class="text-center text-muted">No staff found.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</section>
{% endblock %}

```

## templates/admin_users.html
```html
{% extends "base.html" %}
{% block title %}Manage Users - Trekking Management{% endblock %}
{% block page_title %}Users{% endblock %}
{% block content %}
<section class="panel">
    <div class="panel-header">
        <div>
            <h2>Trekkers</h2>
            <p>View all users and blacklist accounts when required.</p>
        </div>
    </div>
    <form class="search-row" method="get">
        <input class="form-control" name="q" value="{{ q }}" placeholder="Search users by ID, name, email, or contact">
        <button class="btn btn-outline-primary" type="submit">Search</button>
    </form>
    <div class="table-responsive">
        <table class="table align-middle">
            <thead>
                <tr>
                    <th>User ID</th>
                    <th>Name</th>
                    <th>Email</th>
                    <th>Contact</th>
                    <th>Status</th>
                    <th class="text-end">Action</th>
                </tr>
            </thead>
            <tbody>
                {% for user in users %}
                <tr>
                    <td>U{{ "%03d"|format(user.id) }}</td>
                    <td>{{ user.name }}</td>
                    <td>{{ user.email }}</td>
                    <td>{{ user.contact or '-' }}</td>
                    <td>{{ badge(user.status) }}</td>
                    <td>
                        <div class="table-actions">
                            {% if user.status == 'blacklisted' %}
                            <form method="post" action="{{ url_for('admin_user_action', user_id=user.id, action='restore') }}">
                                <button class="btn btn-outline-primary btn-sm" type="submit">Restore</button>
                            </form>
                            {% else %}
                            <form method="post" action="{{ url_for('admin_user_action', user_id=user.id, action='blacklist') }}">
                                <button class="btn btn-outline-danger btn-sm" type="submit">Blacklist</button>
                            </form>
                            {% endif %}
                        </div>
                    </td>
                </tr>
                {% else %}
                <tr><td colspan="6" class="text-center text-muted">No users found.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</section>
{% endblock %}

```

## templates/admin_bookings.html
```html
{% extends "base.html" %}
{% block title %}Bookings - Trekking Management{% endblock %}
{% block page_title %}Bookings{% endblock %}
{% block content %}
<section class="panel">
    <div class="panel-header">
        <div>
            <h2>All Bookings</h2>
            <p>View every trek booking and booking status.</p>
        </div>
    </div>
    <form class="search-row" method="get">
        <input class="form-control" name="q" value="{{ q }}" placeholder="Search by booking ID, user, trek, or status">
        <button class="btn btn-outline-primary" type="submit">Search</button>
    </form>
    <div class="table-responsive">
        <table class="table align-middle">
            <thead>
                <tr>
                    <th>Booking ID</th>
                    <th>User</th>
                    <th>Email</th>
                    <th>Trek</th>
                    <th>Booking Date</th>
                    <th>Status</th>
                </tr>
            </thead>
            <tbody>
                {% for booking in bookings %}
                <tr>
                    <td>B{{ "%03d"|format(booking.id) }}</td>
                    <td>{{ booking.user_name }}</td>
                    <td>{{ booking.user_email }}</td>
                    <td>{{ booking.trek_name }}</td>
                    <td>{{ booking.booking_date }}</td>
                    <td>{{ badge(booking.status) }}</td>
                </tr>
                {% else %}
                <tr><td colspan="6" class="text-center text-muted">No bookings found.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</section>
{% endblock %}

```

## templates/admin_search.html
```html
{% extends "base.html" %}
{% block title %}Search - Trekking Management{% endblock %}
{% block page_title %}Search{% endblock %}
{% block content %}
<section class="panel">
    <div class="panel-header">
        <div>
            <h2>Search Records</h2>
            <p>Find treks, staff, or users by name or ID.</p>
        </div>
    </div>
    <form class="search-row" method="get">
        <input class="form-control" name="q" value="{{ q }}" placeholder="Enter name, ID, email, or location">
        <button class="btn btn-primary" type="submit">Search</button>
    </form>
</section>

{% if q %}
<section class="result-grid">
    <div class="panel">
        <h2>Treks</h2>
        <div class="table-responsive">
            <table class="table align-middle">
                <thead><tr><th>ID</th><th>Name</th><th>Location</th><th>Status</th></tr></thead>
                <tbody>
                    {% for trek in treks %}
                    <tr>
                        <td>{{ trek.id }}</td>
                        <td>{{ trek.name }}</td>
                        <td>{{ trek.location }}</td>
                        <td>{{ badge(trek.status) }}</td>
                    </tr>
                    {% else %}
                    <tr><td colspan="4" class="text-muted">No trek matches.</td></tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>
    <div class="panel">
        <h2>Staff</h2>
        <div class="table-responsive">
            <table class="table align-middle">
                <thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Status</th></tr></thead>
                <tbody>
                    {% for member in staff %}
                    <tr>
                        <td>S{{ "%03d"|format(member.id) }}</td>
                        <td>{{ member.name }}</td>
                        <td>{{ member.email }}</td>
                        <td>{{ badge(member.status) }}</td>
                    </tr>
                    {% else %}
                    <tr><td colspan="4" class="text-muted">No staff matches.</td></tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>
    <div class="panel">
        <h2>Users</h2>
        <div class="table-responsive">
            <table class="table align-middle">
                <thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Status</th></tr></thead>
                <tbody>
                    {% for user in users %}
                    <tr>
                        <td>U{{ "%03d"|format(user.id) }}</td>
                        <td>{{ user.name }}</td>
                        <td>{{ user.email }}</td>
                        <td>{{ badge(user.status) }}</td>
                    </tr>
                    {% else %}
                    <tr><td colspan="4" class="text-muted">No users match.</td></tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>
</section>
{% endif %}
{% endblock %}

```

## templates/staff_pending.html
```html
{% extends "base.html" %}
{% block title %}Staff Approval Pending - Trekking Management{% endblock %}
{% block page_title %}Approval Pending{% endblock %}
{% block content %}
<section class="panel empty-state">
    <h2>Your staff account is waiting for admin approval.</h2>
    <p>Status: {{ badge(current_user.status) }}</p>
    <p>Once approved, you will be able to view assigned treks and manage participants.</p>
</section>
{% endblock %}

```

## templates/staff_dashboard.html
```html
{% extends "base.html" %}
{% block title %}Staff Dashboard - Trekking Management{% endblock %}
{% block page_title %}My Dashboard{% endblock %}
{% block content %}
<section class="metric-grid compact">
    <div class="metric-card">
        <span>Assigned Treks</span>
        <strong>{{ stats.assigned }}</strong>
    </div>
    <div class="metric-card">
        <span>Total Participants</span>
        <strong>{{ stats.participants }}</strong>
    </div>
    <div class="metric-card">
        <span>Open Treks</span>
        <strong>{{ stats.open }}</strong>
    </div>
</section>

<section class="panel">
    <div class="panel-header">
        <div>
            <h2>My Assigned Treks</h2>
            <p>Update slots, open or close a trek, and view registered users.</p>
        </div>
    </div>
    <div class="table-responsive">
        <table class="table align-middle">
            <thead>
                <tr>
                    <th>Trek Name</th>
                    <th>Location</th>
                    <th>Participants</th>
                    <th>Slots</th>
                    <th>Status</th>
                    <th class="text-end">Actions</th>
                </tr>
            </thead>
            <tbody>
                {% for trek in treks %}
                <tr>
                    <td>{{ trek.name }}</td>
                    <td>{{ trek.location }}</td>
                    <td>{{ trek.participants }}</td>
                    <td>{{ trek.available_slots }}</td>
                    <td>{{ badge(trek.status) }}</td>
                    <td class="text-end">
                        <a class="btn btn-outline-primary btn-sm" href="{{ url_for('staff_trek_detail', trek_id=trek.id) }}">Manage</a>
                    </td>
                </tr>
                {% else %}
                <tr><td colspan="6" class="text-center text-muted">No treks have been assigned yet.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</section>
{% endblock %}

```

## templates/staff_trek_detail.html
```html
{% extends "base.html" %}
{% block title %}Manage Trek - Trekking Management{% endblock %}
{% block page_title %}{{ trek.name }}{% endblock %}
{% block content %}
<section class="panel">
    <div class="detail-grid">
        <div>
            <h2>Trek Information</h2>
            <dl class="detail-list">
                <dt>Location</dt><dd>{{ trek.location }}</dd>
                <dt>Difficulty</dt><dd>{{ trek.difficulty }}</dd>
                <dt>Duration</dt><dd>{{ trek.duration_days }} days</dd>
                <dt>Dates</dt><dd>{{ trek.start_date }} to {{ trek.end_date }}</dd>
            </dl>
        </div>
        <form method="post" class="status-form">
            <div>
                <label class="form-label" for="available_slots">Available Slots</label>
                <input class="form-control" id="available_slots" name="available_slots" type="number" min="0" value="{{ trek.available_slots }}" required>
            </div>
            <div>
                <label class="form-label" for="status">Status</label>
                <select class="form-select" id="status" name="status" required>
                    {% for option in ['Open', 'Closed', 'Completed'] %}
                        <option value="{{ option }}" {% if trek.status == option %}selected{% endif %}>{{ option }}</option>
                    {% endfor %}
                </select>
            </div>
            <button class="btn btn-primary" type="submit">Update Trek</button>
        </form>
    </div>
</section>

<section class="panel">
    <div class="panel-header">
        <h2>Participants ({{ participants|length }})</h2>
    </div>
    <div class="table-responsive">
        <table class="table align-middle">
            <thead>
                <tr>
                    <th>User Name</th>
                    <th>Email</th>
                    <th>Contact</th>
                    <th>Booking Date</th>
                    <th>Status</th>
                </tr>
            </thead>
            <tbody>
                {% for participant in participants %}
                <tr>
                    <td>{{ participant.user_name }}</td>
                    <td>{{ participant.user_email }}</td>
                    <td>{{ participant.user_contact or '-' }}</td>
                    <td>{{ participant.booking_date }}</td>
                    <td>{{ badge(participant.status) }}</td>
                </tr>
                {% else %}
                <tr><td colspan="5" class="text-center text-muted">No users have booked this trek yet.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</section>
{% endblock %}

```

## templates/staff_participants.html
```html
{% extends "base.html" %}
{% block title %}Participants - Trekking Management{% endblock %}
{% block page_title %}Participants{% endblock %}
{% block content %}
<section class="panel">
    <div class="panel-header">
        <div>
            <h2>Registered Users</h2>
            <p>Participants across all treks assigned to you.</p>
        </div>
    </div>
    <div class="table-responsive">
        <table class="table align-middle">
            <thead>
                <tr>
                    <th>Trek</th>
                    <th>User Name</th>
                    <th>Email</th>
                    <th>Contact</th>
                    <th>Booking Date</th>
                    <th>Status</th>
                </tr>
            </thead>
            <tbody>
                {% for participant in participants %}
                <tr>
                    <td>{{ participant.trek_name }}</td>
                    <td>{{ participant.user_name }}</td>
                    <td>{{ participant.user_email }}</td>
                    <td>{{ participant.user_contact or '-' }}</td>
                    <td>{{ participant.booking_date }}</td>
                    <td>{{ badge(participant.status) }}</td>
                </tr>
                {% else %}
                <tr><td colspan="6" class="text-center text-muted">No participants found.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</section>
{% endblock %}

```

## templates/user_dashboard.html
```html
{% extends "base.html" %}
{% block title %}Trekker Dashboard - Trekking Management{% endblock %}
{% block page_title %}Welcome, {{ current_user.name.split()[0] }}{% endblock %}
{% block content %}
<section class="panel">
    <div class="panel-header">
        <div>
            <h2>Available Treks</h2>
            <p>Browse open treks and filter by location or difficulty.</p>
        </div>
    </div>
    <form class="filter-row" method="get">
        <input class="form-control" name="q" value="{{ q }}" placeholder="Search treks or locations">
        <select class="form-select" name="difficulty">
            <option value="">Difficulty: All</option>
            {% for option in difficulties %}
                <option value="{{ option }}" {% if difficulty == option %}selected{% endif %}>{{ option }}</option>
            {% endfor %}
        </select>
        <select class="form-select" name="location">
            <option value="">Location: All</option>
            {% for row in locations %}
                <option value="{{ row.location }}" {% if location == row.location %}selected{% endif %}>{{ row.location }}</option>
            {% endfor %}
        </select>
        <button class="btn btn-outline-primary" type="submit">Filter</button>
    </form>
    <div class="table-responsive">
        <table class="table align-middle">
            <thead>
                <tr>
                    <th>Trek Name</th>
                    <th>Location</th>
                    <th>Difficulty</th>
                    <th>Duration</th>
                    <th>Available Slots</th>
                    <th>Status</th>
                    <th class="text-end">Action</th>
                </tr>
            </thead>
            <tbody>
                {% for trek in treks %}
                <tr>
                    <td><a href="{{ url_for('user_trek_detail', trek_id=trek.id) }}">{{ trek.name }}</a></td>
                    <td>{{ trek.location }}</td>
                    <td>{{ trek.difficulty }}</td>
                    <td>{{ trek.duration_days }} days</td>
                    <td>{{ trek.available_slots }}</td>
                    <td>{{ badge(trek.status) }}</td>
                    <td class="text-end">
                        {% if trek.status == 'Open' %}
                            <form method="post" action="{{ url_for('user_book_trek', trek_id=trek.id) }}">
                                <button class="btn btn-primary btn-sm" type="submit" {% if trek.available_slots == 0 %}disabled{% endif %}>Book Now</button>
                            </form>
                        {% else %}
                            <a class="btn btn-outline-primary btn-sm" href="{{ url_for('user_trek_detail', trek_id=trek.id) }}">View</a>
                        {% endif %}
                    </td>
                </tr>
                {% else %}
                <tr><td colspan="7" class="text-center text-muted">No approved or open treks match your filters.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</section>

<section class="panel">
    <div class="panel-header">
        <h2>My Bookings</h2>
        <a class="btn btn-outline-primary btn-sm" href="{{ url_for('user_bookings') }}">View All</a>
    </div>
    <div class="table-responsive">
        <table class="table align-middle">
            <thead>
                <tr>
                    <th>Trek Name</th>
                    <th>Booking Date</th>
                    <th>Status</th>
                    <th class="text-end">Action</th>
                </tr>
            </thead>
            <tbody>
                {% for booking in bookings %}
                <tr>
                    <td>{{ booking.trek_name }}</td>
                    <td>{{ booking.booking_date }}</td>
                    <td>{{ badge(booking.status) }}</td>
                    <td class="text-end"><a class="btn btn-outline-primary btn-sm" href="{{ url_for('user_trek_detail', trek_id=booking.trek_id) }}">View Details</a></td>
                </tr>
                {% else %}
                <tr><td colspan="4" class="text-center text-muted">No bookings yet.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</section>
{% endblock %}

```

## templates/user_trek_detail.html
```html
{% extends "base.html" %}
{% block title %}{{ trek.name }} - Trekking Management{% endblock %}
{% block page_title %}{{ trek.name }}{% endblock %}
{% block content %}
<section class="panel">
    <a class="back-link" href="{{ url_for('user_dashboard') }}">Back to Treks</a>
    <div class="trek-detail">
        <div class="trek-visual">
            <div class="mountain-shape"></div>
        </div>
        <div>
            <dl class="detail-list">
                <dt>Location</dt><dd>{{ trek.location }}</dd>
                <dt>Difficulty</dt><dd>{{ trek.difficulty }}</dd>
                <dt>Duration</dt><dd>{{ trek.duration_days }} days</dd>
                <dt>Start Date</dt><dd>{{ trek.start_date }}</dd>
                <dt>End Date</dt><dd>{{ trek.end_date }}</dd>
                <dt>Available Slots</dt><dd>{{ trek.available_slots }}</dd>
                <dt>Status</dt><dd>{{ badge(trek.status) }}</dd>
            </dl>
        </div>
    </div>
    <div class="description-block">
        <h2>Description</h2>
        <p>{{ trek.description or 'No description has been added for this trek yet.' }}</p>
    </div>
    <div class="form-grid-actions">
        {% if existing %}
            <a class="btn btn-outline-primary" href="{{ url_for('user_bookings') }}">View Existing Booking</a>
        {% elif trek.status == 'Open' %}
            <form method="post" action="{{ url_for('user_book_trek', trek_id=trek.id) }}">
                <button class="btn btn-primary" type="submit" {% if trek.available_slots == 0 %}disabled{% endif %}>Book Now</button>
            </form>
        {% else %}
            <button class="btn btn-secondary" disabled>Not Open for Booking</button>
        {% endif %}
    </div>
</section>
{% endblock %}

```

## templates/user_bookings.html
```html
{% extends "base.html" %}
{% block title %}My Bookings - Trekking Management{% endblock %}
{% block page_title %}My Bookings{% endblock %}
{% block content %}
<section class="panel">
    <div class="panel-header">
        <div>
            <h2>Booking Status</h2>
            <p>Track upcoming, cancelled, and completed trek bookings.</p>
        </div>
    </div>
    <div class="table-responsive">
        <table class="table align-middle">
            <thead>
                <tr>
                    <th>Trek Name</th>
                    <th>Booking Date</th>
                    <th>Trek Dates</th>
                    <th>Status</th>
                    <th class="text-end">Action</th>
                </tr>
            </thead>
            <tbody>
                {% for booking in bookings %}
                <tr>
                    <td>{{ booking.trek_name }}</td>
                    <td>{{ booking.booking_date }}</td>
                    <td>{{ booking.start_date }} to {{ booking.end_date }}</td>
                    <td>{{ badge(booking.status) }}</td>
                    <td>
                        <div class="table-actions">
                            <a class="btn btn-outline-primary btn-sm" href="{{ url_for('user_trek_detail', trek_id=booking.trek_id) }}">View Details</a>
                            {% if booking.status == 'Booked' %}
                            <form method="post" action="{{ url_for('user_cancel_booking', booking_id=booking.id) }}">
                                <button class="btn btn-outline-danger btn-sm" type="submit">Cancel</button>
                            </form>
                            {% endif %}
                        </div>
                    </td>
                </tr>
                {% else %}
                <tr><td colspan="5" class="text-center text-muted">No bookings yet.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</section>
{% endblock %}

```

## templates/user_history.html
```html
{% extends "base.html" %}
{% block title %}Trekking History - Trekking Management{% endblock %}
{% block page_title %}Trekking History{% endblock %}
{% block content %}
<section class="panel">
    <div class="panel-header">
        <div>
            <h2>Completed Treks</h2>
            <p>Your completed trekking history.</p>
        </div>
    </div>
    <div class="table-responsive">
        <table class="table align-middle">
            <thead>
                <tr>
                    <th>Trek Name</th>
                    <th>Location</th>
                    <th>Trek Dates</th>
                    <th>Completed On</th>
                    <th>Status</th>
                </tr>
            </thead>
            <tbody>
                {% for booking in bookings %}
                <tr>
                    <td>{{ booking.trek_name }}</td>
                    <td>{{ booking.location }}</td>
                    <td>{{ booking.start_date }} to {{ booking.end_date }}</td>
                    <td>{{ booking.end_date }}</td>
                    <td>{{ badge(booking.status) }}</td>
                </tr>
                {% else %}
                <tr><td colspan="5" class="text-center text-muted">No completed treks yet.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</section>
{% endblock %}

```

## templates/profile.html
```html
{% extends "base.html" %}
{% block title %}Profile - Trekking Management{% endblock %}
{% block page_title %}Profile{% endblock %}
{% block content %}
<section class="panel profile-panel">
    <h2>{{ current_user.name }}</h2>
    <dl class="detail-list">
        <dt>ID</dt>
        <dd>
            {% if current_user.role == 'staff' %}S{% elif current_user.role == 'user' %}U{% else %}A{% endif %}{{ "%03d"|format(current_user.id) }}
        </dd>
        <dt>Email</dt><dd>{{ current_user.email }}</dd>
        <dt>Contact</dt><dd>{{ current_user.contact or '-' }}</dd>
        <dt>Role</dt><dd>{{ current_user.role|title }}</dd>
        <dt>Status</dt><dd>{{ badge(current_user.status) }}</dd>
    </dl>
</section>
{% endblock %}

```

