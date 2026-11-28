import os
from datetime import date
from decimal import Decimal, InvalidOperation

import mysql.connector
from flask import Flask, render_template, request, flash, redirect, url_for, abort

app = Flask(__name__)
app.secret_key = "library-secret"  # needed for flash messages
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # pictures up to 5 MB

# ---- Database settings: change the password to yours ----
DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", "303120"),
    "database": "library",
}


# ---------- helpers ----------
def tidy(rows):
    """Make values easy to show: prices with 2 decimals, NULL as '-'."""
    clean = []
    for row in rows:
        new = {}
        for key, value in row.items():
            if isinstance(value, (bytes, bytearray)):
                value = value.decode()
            if value is None:
                value = "-"
            elif isinstance(value, (Decimal, float)):
                value = f"{value:.2f}"
            elif isinstance(value, date):
                value = value.isoformat()
            new[key] = value
        clean.append(new)
    return clean


def run(sql, params=(), prepared=False, write=False, raw=False):
    """Run one SQL statement.
    SELECT        -> list of dictionaries (values made pretty, or untouched with raw=True)
    write=True    -> INSERT / UPDATE / DELETE, returns the id of the new row
    prepared=True -> prepared statement with %s placeholders (see the search page)"""
    conn = mysql.connector.connect(**DB_CONFIG)
    if prepared:
        cur = conn.cursor(prepared=True)
        cur.execute(sql, params)
        names = cur.column_names
        rows = [dict(zip(names, r)) for r in cur.fetchall()]
    elif write:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()
        rows = cur.lastrowid
    else:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        rows = cur.fetchall()
    cur.close()
    conn.close()
    if write or raw:
        return rows
    return tidy(rows)


@app.errorhandler(mysql.connector.Error)
def database_problem(error):
    return render_template("error.html", message=str(error)), 500


# ---------- pictures (covers and photos) ----------
UPLOAD_DIR = os.path.join(app.root_path, "static", "uploads")
ALLOWED = ["png", "jpg", "jpeg", "gif", "webp"]


def image_path(kind, item_id):
    for ext in ALLOWED:
        name = f"{kind}_{item_id}.{ext}"
        if os.path.exists(os.path.join(UPLOAD_DIR, name)):
            return name
    return None


@app.context_processor
def helpers():
    def image_url(kind, item_id):
        name = image_path(kind, item_id)
        if not name:
            return None
        version = int(os.path.getmtime(os.path.join(UPLOAD_DIR, name)))
        return url_for("static", filename=f"uploads/{name}", v=version)
    return {"image_url": image_url}


def remove_image(kind, item_id):
    name = image_path(kind, item_id)
    if name:
        os.remove(os.path.join(UPLOAD_DIR, name))


def save_image(file, kind, item_id):
    """Save an uploaded picture as book_<id>.ext or author_<id>.ext."""
    if not file or not file.filename:
        return
    ext = file.filename.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED:
        flash("Picture skipped: use png, jpg, gif or webp.", "error")
        return
    remove_image(kind, item_id)
    file.save(os.path.join(UPLOAD_DIR, f"{kind}_{item_id}.{ext}"))


def read_price(text):
    try:
        price = Decimal(text)
    except InvalidOperation:
        return None
    return price if price >= 0 else None


def read_year(text):
    text = text.strip()
    if not text:
        return None, True
    if text.isdigit() and 1 <= int(text) <= 2100:
        return int(text), True
    return None, False


def section(label, note, sql):
    """One block of a page: a title, the result of a query, and the SQL itself."""
    return {"label": label, "note": note, "sql": sql.strip(), "rows": run(sql)}


# ---------- Dashboard ----------
@app.route("/")
def index():
    stats = run("""SELECT (SELECT COUNT(*) FROM book) AS books,
       (SELECT COUNT(*) FROM author) AS authors,
       (SELECT COUNT(*) FROM member) AS members,
       (SELECT COUNT(*) FROM loan WHERE return_date IS NULL) AS open_loans,
       (SELECT AVG(price) FROM book) AS average_price""", raw=True)[0]
    top = run("""SELECT b.title, COUNT(*) AS loans
FROM book b JOIN loan l ON l.book_id = b.book_id
GROUP BY b.book_id, b.title
ORDER BY loans DESC, b.title
LIMIT 3""")
    open_loans = run("""SELECT b.title AS book, m.name AS member, l.loan_date
FROM loan l
JOIN book b   ON l.book_id = b.book_id
JOIN member m ON l.member_id = m.member_id
WHERE l.return_date IS NULL
ORDER BY l.loan_date""")
    return render_template("index.html", stats=stats, top=top, open_loans=open_loans)


# =====================================================================
# Manage: books and authors (add, edit, remove, pictures)
# =====================================================================
@app.route("/books")
def books():
    rows = run("SELECT * FROM book_details ORDER BY book_id")
    return render_template("books.html", books=rows)


@app.route("/books/add", methods=["GET", "POST"])
def add_book():
    return book_form(None)


@app.route("/books/<int:book_id>/edit", methods=["GET", "POST"])
def edit_book(book_id):
    rows = run("SELECT * FROM book WHERE book_id = %s", (book_id,), raw=True)
    if not rows:
        abort(404)
    return book_form(rows[0])


def book_form(book):
    authors = run("SELECT author_id, name FROM author ORDER BY name", raw=True)
    publishers = run("SELECT publisher_id, name FROM publisher ORDER BY name", raw=True)
    categories = run("SELECT category_id, name FROM category ORDER BY name", raw=True)
    lists = dict(authors=authors, publishers=publishers, categories=categories)
    if not authors:
        flash("Add an author first, then you can add books.", "error")
        return redirect(url_for("add_author"))
    if request.method == "POST":
        title = request.form["title"].strip()
        price = read_price(request.form["price"])
        year, year_ok = read_year(request.form["publish_year"])
        author_id = request.form["author_id"]
        publisher_id = request.form["publisher_id"]
        category_id = request.form["category_id"]
        if not title or price is None or not year_ok:
            flash("Write a title, a price of 0 or more, and a valid year (or leave it empty).", "error")
            return render_template("book_form.html", book=book, **lists)
        values = (title, price, year, author_id, publisher_id, category_id)
        if book:
            run("""UPDATE book SET title = %s, price = %s, publish_year = %s,
                   author_id = %s, publisher_id = %s, category_id = %s
                   WHERE book_id = %s""", values + (book["book_id"],), write=True)
            book_id = book["book_id"]
            flash(f"Saved changes to {title}.", "ok")
        else:
            book_id = run("""INSERT INTO book (title, price, publish_year, author_id, publisher_id, category_id)
                             VALUES (%s, %s, %s, %s, %s, %s)""", values, write=True)
            flash(f"Added the book {title}.", "ok")
        save_image(request.files.get("cover"), "book", book_id)
        return redirect(url_for("books"))
    return render_template("book_form.html", book=book, **lists)


@app.route("/books/<int:book_id>/delete", methods=["POST"])
def delete_book(book_id):
    run("DELETE FROM book WHERE book_id = %s", (book_id,), write=True)  # loans and reviews go too
    remove_image("book", book_id)
    flash("Removed the book, with its loans and reviews.", "ok")
    return redirect(url_for("books"))


@app.route("/authors")
def authors():
    rows = run("""SELECT a.author_id, a.name, a.country, COUNT(b.book_id) AS books
FROM author a
LEFT JOIN book b ON b.author_id = a.author_id
GROUP BY a.author_id, a.name, a.country
ORDER BY a.author_id""")
    return render_template("authors.html", authors=rows)


@app.route("/authors/add", methods=["GET", "POST"])
def add_author():
    return author_form(None)


@app.route("/authors/<int:author_id>/edit", methods=["GET", "POST"])
def edit_author(author_id):
    rows = run("SELECT * FROM author WHERE author_id = %s", (author_id,), raw=True)
    if not rows:
        abort(404)
    return author_form(rows[0])


def author_form(author):
    if request.method == "POST":
        name = request.form["name"].strip()
        country = request.form["country"].strip() or None
        if not name:
            flash("Please write the author's name.", "error")
            return render_template("author_form.html", author=author)
        if author:
            run("UPDATE author SET name = %s, country = %s WHERE author_id = %s",
                (name, country, author["author_id"]), write=True)
            author_id = author["author_id"]
            flash(f"Saved changes to {name}.", "ok")
        else:
            author_id = run("INSERT INTO author (name, country) VALUES (%s, %s)",
                            (name, country), write=True)
            flash(f"Added author {name}.", "ok")
        save_image(request.files.get("photo"), "author", author_id)
        return redirect(url_for("authors"))
    return render_template("author_form.html", author=author)


@app.route("/authors/<int:author_id>/delete", methods=["POST"])
def delete_author(author_id):
    # the books of this author (and their loans and reviews) are deleted by ON DELETE CASCADE
    removed = run("SELECT book_id FROM book WHERE author_id = %s", (author_id,), raw=True)
    run("DELETE FROM author WHERE author_id = %s", (author_id,), write=True)
    for b in removed:
        remove_image("book", b["book_id"])
    remove_image("author", author_id)
    flash(f"Removed the author and {len(removed)} book(s).", "ok")
    return redirect(url_for("authors"))


# ---------- F2.1 Search books (WHERE) + bonus: prepared statement ----------
@app.route("/search")
def search():
    categories = run("SELECT category_id, name FROM category ORDER BY name")
    keyword = request.args.get("q", "").strip()
    low_text = request.args.get("min_price", "").strip()
    high_text = request.args.get("max_price", "").strip()
    category = request.args.get("category", "").strip()

    try:
        low = Decimal(low_text) if low_text else Decimal("0")
        high = Decimal(high_text) if high_text else Decimal("1000000")
    except InvalidOperation:
        flash("Prices must be numbers.", "error")
        low, high = Decimal("0"), Decimal("1000000")

    sql = """SELECT b.book_id, b.title, b.price, b.publish_year, c.name AS category
FROM book b
JOIN category c ON b.category_id = c.category_id
WHERE b.title LIKE %s AND b.price BETWEEN %s AND %s"""
    params = [f"%{keyword}%", low, high]
    if category.isdigit():
        sql += " AND b.category_id = %s"
        params.append(int(category))
    sql += "\nORDER BY b.price ASC"

    # the typed values travel as parameters, never inside the SQL text
    rows = run(sql, tuple(params), prepared=True)
    return render_template("search.html", rows=rows, categories=categories, sql=sql,
                           params=params, q=keyword, min_price=low_text,
                           max_price=high_text, category=category)


# ---------- F2.2 Catalogue (JOIN) ----------
@app.route("/catalogue")
def catalogue():
    sections = [section("All books", "Names instead of ids.", """
SELECT b.book_id, b.title, b.price, b.publish_year,
       a.name AS author, p.name AS publisher, c.name AS category
FROM book b
JOIN author a    ON b.author_id = a.author_id
JOIN publisher p ON b.publisher_id = p.publisher_id
JOIN category c  ON b.category_id = c.category_id
ORDER BY b.book_id""")]
    return render_template("sections.html", title="Catalogue", tag="Lab 4 · F2.2", sections=sections)


# ---------- F2.3 Reports (GROUP BY, HAVING) ----------
@app.route("/reports")
def reports():
    sections = [
        section("Books and average price of each category", "GROUP BY", """
SELECT c.name AS category, COUNT(b.book_id) AS books, AVG(b.price) AS average_price
FROM category c
LEFT JOIN book b ON b.category_id = c.category_id
GROUP BY c.category_id, c.name"""),
        section("Authors who wrote at least 2 books", "HAVING", """
SELECT a.author_id, a.name, COUNT(*) AS books
FROM author a
JOIN book b ON b.author_id = a.author_id
GROUP BY a.author_id, a.name
HAVING COUNT(*) >= 2"""),
        section("The whole library", "Aggregate functions without GROUP BY", """
SELECT COUNT(*) AS books, SUM(price) AS total_price,
       MIN(price) AS smallest_price, MAX(price) AS largest_price
FROM book"""),
    ]
    return render_template("sections.html", title="Reports", tag="Lab 4 · F2.3", sections=sections)


# ---------- F2.4 Loans (JOIN, LEFT JOIN) ----------
@app.route("/loans")
def loans():
    sections = [
        section("Loans not returned yet", "return_date IS NULL", """
SELECT l.loan_id, b.title AS book, m.name AS member, l.loan_date
FROM loan l
JOIN book b   ON l.book_id = b.book_id
JOIN member m ON l.member_id = m.member_id
WHERE l.return_date IS NULL
ORDER BY l.loan_date"""),
        section("Members who never borrowed a book", "LEFT JOIN + IS NULL", """
SELECT m.member_id, m.name, m.email
FROM member m
LEFT JOIN loan l ON l.member_id = m.member_id
WHERE l.loan_id IS NULL"""),
        section("Books that were never borrowed", "LEFT JOIN + IS NULL", """
SELECT b.book_id, b.title
FROM book b
LEFT JOIN loan l ON l.book_id = b.book_id
WHERE l.loan_id IS NULL"""),
    ]
    return render_template("sections.html", title="Loans", tag="Lab 4 · F2.4", sections=sections)


# ---------- F2.5 Most borrowed (GROUP BY, ORDER BY, LIMIT) ----------
@app.route("/borrowed")
def borrowed():
    sections = [
        section("The 3 books with the most loans", "GROUP BY, ORDER BY, LIMIT 3", """
SELECT b.book_id, b.title, COUNT(*) AS loans
FROM book b
JOIN loan l ON l.book_id = b.book_id
GROUP BY b.book_id, b.title
ORDER BY loans DESC, b.title
LIMIT 3"""),
        section("The member with the most loans", "LIMIT 1", """
SELECT m.member_id, m.name, COUNT(*) AS loans
FROM member m
JOIN loan l ON l.member_id = m.member_id
GROUP BY m.member_id, m.name
ORDER BY loans DESC
LIMIT 1"""),
    ]
    return render_template("sections.html", title="Most borrowed", tag="Lab 4 · F2.5", sections=sections)


# ---------- F2.6 Authors and books (LEFT JOIN, JOIN) ----------
@app.route("/authors-books")
def authors_books():
    sections = [
        section("Every author with the number of books", "LEFT JOIN keeps authors with 0 books", """
SELECT a.author_id, a.name, COUNT(b.book_id) AS books
FROM author a
LEFT JOIN book b ON b.author_id = a.author_id
GROUP BY a.author_id, a.name
ORDER BY a.author_id"""),
        section("Books whose author and publisher come from the same country", "JOIN with a country test", """
SELECT b.book_id, b.title, a.name AS author, p.name AS publisher, a.country
FROM book b
JOIN author a    ON b.author_id = a.author_id
JOIN publisher p ON b.publisher_id = p.publisher_id
WHERE a.country = p.country"""),
    ]
    return render_template("sections.html", title="Authors and books", tag="Lab 4 · F2.6", sections=sections)


# =====================================================================
# Lab 5 pages
# =====================================================================
def same_rows(a, b):
    return a == b


# ---------- F2.1 Above the average (scalar subquery, view book_details) ----------
@app.route("/above-average")
def above_average():
    sections = [section("Books above the average price", "Scalar subquery, view book_details", """
SELECT bd.title, bd.author, bd.price,
       (SELECT AVG(price) FROM book) AS library_average
FROM book_details bd
WHERE bd.price > (SELECT AVG(price) FROM book)
ORDER BY bd.price DESC""")]
    return render_template("sections.html", title="Above the average", tag="F2.1", sections=sections)


# ---------- F2.2 Never borrowed (NOT EXISTS) ----------
@app.route("/never-borrowed")
def never_borrowed():
    books = section("Books that were never borrowed", "NOT EXISTS", """
SELECT b.book_id, b.title
FROM book b
WHERE NOT EXISTS (SELECT * FROM loan l WHERE l.book_id = b.book_id)
ORDER BY b.book_id""")
    members = section("Members who never borrowed a book", "NOT EXISTS", """
SELECT m.member_id, m.name
FROM member m
WHERE NOT EXISTS (SELECT * FROM loan l WHERE l.member_id = m.member_id)
ORDER BY m.member_id""")

    # check against the LEFT JOIN queries of Lab 4
    old_books = run("""SELECT b.book_id, b.title FROM book b
LEFT JOIN loan l ON l.book_id = b.book_id
WHERE l.loan_id IS NULL ORDER BY b.book_id""")
    old_members = run("""SELECT m.member_id, m.name FROM member m
LEFT JOIN loan l ON l.member_id = m.member_id
WHERE l.loan_id IS NULL ORDER BY m.member_id""")
    books["note"] = "NOT EXISTS. Same rows as the LEFT JOIN of Lab 4: " + \
        ("yes" if same_rows(books["rows"], old_books) else "NO")
    members["note"] = "NOT EXISTS. Same rows as the LEFT JOIN of Lab 4: " + \
        ("yes" if same_rows(members["rows"], old_members) else "NO")
    return render_template("sections.html", title="Never borrowed", tag="F2.2",
                           sections=[books, members])


# ---------- F2.3 Best of the category (correlated subquery, view book_details) ----------
@app.route("/best-of-category")
def best_of_category():
    sections = [
        section("The most expensive book of each category", "Correlated subquery with MAX", """
SELECT bd.category, bd.title, bd.price
FROM book_details bd
WHERE bd.price = (SELECT MAX(x.price) FROM book x WHERE x.category_id = bd.category_id)
ORDER BY bd.category"""),
        section("Books above the average price of their own category", "Correlated subquery with AVG", """
SELECT bd.category, bd.title, bd.price
FROM book_details bd
WHERE bd.price > (SELECT AVG(x.price) FROM book x WHERE x.category_id = bd.category_id)
ORDER BY bd.category, bd.price DESC"""),
    ]
    return render_template("sections.html", title="Best of the category", tag="F2.3", sections=sections)


# ---------- F2.4 Active members (derived table, EXISTS) ----------
@app.route("/active-members")
def active_members():
    sections = [
        section("Average number of loans per member", "Derived table; members with 0 loans count too", """
SELECT AVG(t.loans) AS average_loans
FROM (SELECT m.member_id, COUNT(l.loan_id) AS loans
      FROM member m
      LEFT JOIN loan l ON l.member_id = m.member_id
      GROUP BY m.member_id) t"""),
        section("Members with more loans than this average", "HAVING with a subquery over a derived table", """
SELECT m.member_id, m.name, COUNT(*) AS loans
FROM member m
JOIN loan l ON l.member_id = m.member_id
GROUP BY m.member_id, m.name
HAVING COUNT(*) > (SELECT AVG(t.loans)
                   FROM (SELECT m2.member_id, COUNT(l2.loan_id) AS loans
                         FROM member m2
                         LEFT JOIN loan l2 ON l2.member_id = m2.member_id
                         GROUP BY m2.member_id) t)
ORDER BY loans DESC, m.name"""),
        section("Authors with at least one borrowed book", "EXISTS", """
SELECT a.author_id, a.name
FROM author a
WHERE EXISTS (SELECT *
              FROM book b
              JOIN loan l ON l.book_id = b.book_id
              WHERE b.author_id = a.author_id)
ORDER BY a.author_id"""),
    ]
    return render_template("sections.html", title="Active members", tag="F2.4", sections=sections)


# ---------- F2.5 Reviews (LEFT JOIN, CASE, COALESCE, HAVING) ----------
@app.route("/reviews")
def reviews():
    sections = [
        section("Every book with its reviews, average rating and label", "LEFT JOIN, COALESCE, CASE", """
SELECT b.book_id, b.title,
       COUNT(r.review_id) AS reviews,
       COALESCE(AVG(r.rating), 0) AS average_rating,
       CASE WHEN COUNT(r.review_id) = 0 THEN 'No review'
            WHEN AVG(r.rating) >= 4.5   THEN 'Excellent'
            WHEN AVG(r.rating) >= 3.5   THEN 'Good'
            ELSE 'Fair' END AS label
FROM book b
LEFT JOIN review r ON r.book_id = b.book_id
GROUP BY b.book_id, b.title
ORDER BY b.book_id"""),
        section("Books rated above the average of all ratings", "HAVING with a subquery", """
SELECT b.book_id, b.title, AVG(r.rating) AS average_rating
FROM book b
JOIN review r ON r.book_id = b.book_id
GROUP BY b.book_id, b.title
HAVING AVG(r.rating) > (SELECT AVG(rating) FROM review)
ORDER BY average_rating DESC, b.title"""),
    ]
    return render_template("sections.html", title="Reviews", tag="F2.5", sections=sections)


# ---------- F2.6 Countries and people (UNION, INTERSECT, EXCEPT) ----------
@app.route("/countries")
def countries():
    sections = [
        section("Countries of the authors and of the publishers", "UNION: each country once", """
SELECT country FROM author
UNION
SELECT country FROM publisher
ORDER BY country"""),
        section("Countries with both an author and a publisher", "INTERSECT (MySQL 8.0.31 or later)", """
SELECT country FROM author
INTERSECT
SELECT country FROM publisher
ORDER BY country"""),
        section("Countries with an author but no publisher", "EXCEPT (MySQL 8.0.31 or later)", """
SELECT country FROM author
EXCEPT
SELECT country FROM publisher
ORDER BY country"""),
        section("Authors and members in one list", "UNION with a type column", """
SELECT name, 'Author' AS type FROM author
UNION
SELECT name, 'Member' AS type FROM member
ORDER BY name"""),
    ]
    return render_template("sections.html", title="Countries and people", tag="F2.6", sections=sections)



if __name__ == "__main__":
    app.run(debug=True)
