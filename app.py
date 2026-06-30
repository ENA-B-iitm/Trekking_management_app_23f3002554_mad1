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
            gender TEXT NOT NULL DEFAULT 'unspecified'
                CHECK (gender IN ('female', 'male', 'other', 'unspecified')),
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


def get_staff_members(approved_only=False, prioritize_gender=None):
    sql = "SELECT * FROM users WHERE role = 'staff'"
    params = []
    if approved_only:
        sql += " AND status = 'approved'"
    if prioritize_gender:
        sql += " ORDER BY (gender = ?) DESC, name"
        params.append(prioritize_gender)
    else:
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
        gender = request.form.get("gender", "unspecified")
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
                INSERT INTO users (name, email, password_hash, role, contact, gender, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    email,
                    generate_password_hash(password),
                    role,
                    contact,
                    gender,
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
    
    if (
        g.user["gender"] == "female"
        and trek["assigned_staff_id"]
        and request.form.get("confirm_male_staff") != "yes"
    ):
        staff = db.execute(
            "SELECT gender FROM users WHERE id = ?", (trek["assigned_staff_id"],)
        ).fetchone()
        if staff and staff["gender"] != "female":
            alt_treks = db.execute(
                """
                SELECT t.*, u.name AS staff_name
                FROM treks t
                JOIN users u ON u.id = t.assigned_staff_id
                WHERE u.gender = 'female'
                  AND t.status = 'Open'
                  AND t.id != ?
                ORDER BY t.start_date
                """,
                (trek_id,),
            ).fetchall()
            return render_template(
                "confirm_male_staff.html",
                trek=trek,
                alt_treks=alt_treks,
                active_page="browse",
            )


    

    # proceed with booking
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
