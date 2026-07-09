from flask import Flask, render_template, request, jsonify, Response, redirect, session
import mysql.connector

app = Flask(__name__)
app.secret_key = "secret123"

# ================= DATABASE =================
def get_db():
    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="nandu@123#6707",
        database="student"
    )
    return conn, conn.cursor(dictionary=True)


# ================= STUDENT SECTION =================
@app.route("/")
def home():
    return render_template("feedback.html")


@app.route("/get_sections", methods=["POST"])
def get_sections():
    data = request.get_json()
    branch = data.get("branch")

    conn, cursor = get_db()
    cursor.execute("SELECT DISTINCT section FROM subject WHERE branch=%s", (branch,))
    result = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(result)


@app.route("/get_semesters", methods=["POST"])
def get_semesters():
    data = request.get_json()
    branch = data.get("branch")
    section = data.get("section")

    conn, cursor = get_db()
    cursor.execute("SELECT DISTINCT semester FROM subject WHERE branch=%s AND section=%s", (branch, section))
    result = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(result)


@app.route("/get_subjects", methods=["POST"])
def get_subjects():
    data = request.get_json()
    userid = data.get("userid")
    branch = data.get("branch")
    section = data.get("section")
    semester = data.get("semester")

    conn, cursor = get_db()

    # Get student year
    cursor.execute("SELECT year FROM users WHERE userid=%s", (userid,))
    user = cursor.fetchone()

    if not user:
        return jsonify([])

    year = data.get("year")

    print("DEBUG:", branch, section, semester, year)  # 🔥 check in terminal

    cursor.execute("""
        SELECT subjectid AS subject_id, subjectname AS subject_name, faculty
        FROM subject
        WHERE branch=%s AND section=%s AND semester=%s AND year=%s
    """, (branch, section, semester, year))

    result = cursor.fetchall()
    cursor.close()
    conn.close()

    return jsonify(result)


@app.route("/submit_feedback", methods=["POST"])
def submit_feedback():
    data = request.get_json()
    userid = data.get("userid")
    branch = data.get("branch")
    semester = data.get("semester")
    ratings = data.get("ratings", [])

    if not userid or not branch or not semester or not ratings:
        return jsonify({"status": "error", "message": "Fill all fields"})

    conn, cursor = get_db()

    # CHECK USER
    cursor.execute("SELECT branch FROM users WHERE userid=%s", (userid,))
    user = cursor.fetchone()
    if not user:
        return jsonify({"status": "error", "message": "User not found"})
    if user["branch"].lower() != branch.lower():
        return jsonify({"status": "error", "message": "Branch mismatch"})

    # DUPLICATE CHECK
    cursor.execute("SELECT * FROM feedback WHERE userid=%s AND semester=%s", (userid, semester))
    if cursor.fetchone():
        return jsonify({"status": "duplicate"})

    # INSERT FEEDBACK
    for r in ratings:
        subjectid = r.get("subjectid")
        answers = r.get("answers")
        if not subjectid or not answers:
            continue

        cursor.execute("SELECT section FROM subject WHERE subjectid=%s", (subjectid,))
        subj = cursor.fetchone()
        if not subj:
            continue

        cursor.execute("""
            INSERT INTO feedback(
                userid, subjectid, semester, section,
                q1,q2,q3,q4,q5,q6,q7,q8,q9,q10
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            userid, subjectid, semester, subj["section"],
            answers.get("q1"), answers.get("q2"), answers.get("q3"), answers.get("q4"),
            answers.get("q5"), answers.get("q6"), answers.get("q7"), answers.get("q8"),
            answers.get("q9"), answers.get("q10")
        ))

    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({"status": "success"})


# ================= ADMIN SECTION =================
@app.route("/admin")
def admin():
    return render_template("admin_login.html")


@app.route("/admin_login", methods=["POST"])
def admin_login():
    if request.form["username"] == "admin" and request.form["password"] == "1234":
        session["admin"] = True
        return redirect("/dashboard")
    return render_template("admin_login.html", error="Invalid login")

@app.route("/get_feedback/<semester>")
def get_feedback(semester):

    if "admin" not in session:
        return jsonify({"subjects": [], "overall": {}})

    section = request.args.get("section", "all")
    year = request.args.get("year", "all")

    conn, cursor = get_db()

    query = """
        SELECT subject.subjectname, subject.faculty,
        AVG(q1) q1, AVG(q2) q2, AVG(q3) q3,
        AVG(q4) q4, AVG(q5) q5, AVG(q6) q6,
        AVG(q7) q7, AVG(q8) q8, AVG(q9) q9, AVG(q10) q10,
        COUNT(*) total_responses
        FROM feedback
        JOIN subject ON subject.subjectid = feedback.subjectid
        WHERE 1=1
    """

    params = []

    # ✅ SEM FILTER
    if semester and semester.lower() != "all":
        query += " AND feedback.semester=%s"
        params.append(semester)

    # ✅ SECTION FILTER
    if section and section.lower() != "all":
        query += " AND subject.section=%s"
        params.append(section)

    # ✅ YEAR FILTER (VERY IMPORTANT)
    if year and year.lower() != "all":
        query += " AND subject.year=%s"
        params.append(year)

    query += " GROUP BY subject.subjectname, subject.faculty"

    print("DEBUG QUERY:", query)
    print("PARAMS:", params)

    cursor.execute(query, tuple(params))
    subjects = cursor.fetchall()

    # ===== OVERALL =====
    overall_query = """
        SELECT AVG(q1) q1, AVG(q2) q2, AVG(q3) q3,
               AVG(q4) q4, AVG(q5) q5, AVG(q6) q6,
               AVG(q7) q7, AVG(q8) q8, AVG(q9) q9, AVG(q10) q10
        FROM feedback
        JOIN subject ON subject.subjectid = feedback.subjectid
        WHERE 1=1
    """

    overall_params = []

    if semester and semester.lower() != "all":
        overall_query += " AND feedback.semester=%s"
        overall_params.append(semester)

    if section and section.lower() != "all":
        overall_query += " AND subject.section=%s"
        overall_params.append(section)

    if year and year.lower() != "all":
        overall_query += " AND subject.year=%s"
        overall_params.append(year)

    cursor.execute(overall_query, tuple(overall_params))
    overall = cursor.fetchone()

    cursor.close()
    conn.close()

    return jsonify({"subjects": subjects, "overall": overall})
@app.route("/dashboard")
def dashboard():
    if "admin" not in session:
        return redirect("/admin")
    return render_template("dashboard.html")


@app.route("/logout")
def logout():
    session.pop("admin", None)
    return redirect("/admin")


# ================= ADMIN MANAGEMENT =================
@app.route("/admin_management")
def admin_management():
    if "admin" not in session:
        return redirect("/admin")
    return render_template("admin_management.html")


@app.route("/delete_user", methods=["POST"])
def delete_user():
    if "admin" not in session:
        return jsonify({"message":"Unauthorized"}), 403
    data = request.get_json()
    userid = data.get("userid")
    if not userid:
        return jsonify({"message":"User ID is required"})
    conn, cursor = get_db()
    cursor.execute("DELETE FROM users WHERE userid=%s", (userid,))
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({"message": f"User {userid} deleted successfully"})


@app.route("/add_subject", methods=["POST"])
def add_subject():
    if "admin" not in session:
        return jsonify({"message":"Unauthorized"}), 403
    data = request.get_json()
    subjectid = data.get("subjectid")
    subjectname = data.get("subjectname")
    faculty = data.get("faculty")
    branch = data.get("branch")
    section = data.get("section")
    semester = data.get("semester")

    if not all([subjectid, subjectname, faculty, branch, section, semester]):
        return jsonify({"message":"All fields are required"})

    conn, cursor = get_db()
    try:
        cursor.execute("""
            INSERT INTO subject(subjectid, subjectname, faculty, branch, section, semester)
            VALUES (%s,%s,%s,%s,%s,%s)
        """, (subjectid, subjectname, faculty, branch, section, semester))
        conn.commit()
    except mysql.connector.Error as e:
        cursor.close()
        conn.close()
        return jsonify({"message": f"Error: {str(e)}"})
    
    cursor.close()
    conn.close()
    return jsonify({"message": f"Subject {subjectname} added successfully"})


@app.route("/assign_faculty", methods=["POST"])
def assign_faculty():
    if "admin" not in session:
        return jsonify({"message":"Unauthorized"}), 403
    data = request.get_json()
    subjectid = data.get("subjectid")
    faculty = data.get("faculty")
    if not subjectid or not faculty:
        return jsonify({"message":"Both Subject ID and Faculty Name are required"})
    conn, cursor = get_db()
    cursor.execute("UPDATE subject SET faculty=%s WHERE subjectid=%s", (faculty, subjectid))
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({"message": f"Faculty {faculty} assigned to Subject {subjectid}"})


# ================= EXPORT FEEDBACK =================
@app.route("/export_feedback/<semester>")
def export_feedback(semester):

    if "admin" not in session:
        return redirect("/admin")

    section = request.args.get("section", "all")
    year = request.args.get("year", "all")

    conn, cursor = get_db()

    query = """
        SELECT subject.subjectname, subject.faculty,
        ROUND((
            AVG(q1)+AVG(q2)+AVG(q3)+AVG(q4)+AVG(q5)+
            AVG(q6)+AVG(q7)+AVG(q8)+AVG(q9)+AVG(q10)
        )/10,2) AS avg_rating,
        COUNT(*) total_responses
        FROM feedback
        JOIN subject ON subject.subjectid = feedback.subjectid
        WHERE 1=1
    """

    params = []

    # ✅ SEM FILTER
    if semester and semester.lower() != "all":
        query += " AND feedback.semester=%s"
        params.append(semester)

    # ✅ SECTION FILTER
    if section and section.lower() != "all":
        query += " AND subject.section=%s"
        params.append(section)

    # ✅ YEAR FILTER
    if year and year.lower() != "all":
        query += " AND subject.year=%s"
        params.append(year)

    query += " GROUP BY subject.subjectname, subject.faculty"

    print("EXPORT PARAMS:", params)  # 🔍 debug

    cursor.execute(query, tuple(params))
    data = cursor.fetchall()

    cursor.close()
    conn.close()

    if not data:
        return "No data available"

    def generate():
        yield "Subject,Faculty,Average Rating,Total Responses\n"
        for row in data:
            yield f"{row['subjectname']},{row['faculty']},{row['avg_rating']},{row['total_responses']}\n"

    return Response(
        generate(),
        mimetype="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=feedback_{semester}_{section}_{year}.csv"
        }
    )


if __name__ == "__main__":
    app.run(debug=True)