# Bookshelf Library: one website for Labs 3, 4 and 5

One Flask + MySQL website that holds every feature of the three labs, on the final seven-table
`library` database (author, publisher, category, book, member, loan, review).

## What is in this folder

| File | What it does |
|---|---|
| `problem2_DDL.sql` | Creates the `library` database: seven tables with primary keys, foreign keys, `ON DELETE CASCADE`, `CHECK`, `UNIQUE`, and the view `book_details` |
| `problem2_DML.sql` | Seed data: 5 authors, 3 publishers, 3 categories, 10 books, 5 members, 12 loans, 10 reviews |
| `problem2_Queries.sql` | The SQL of the Lab 5 pages (F2.1 to F2.6), each after a `-- F2.x` comment |
| `website/` | The Flask website |

## Before you start

INTERSECT and EXCEPT (Countries page) need **MySQL 8.0.31 or later**, and CHECK needs 8.0.16 or later.
```
mysql -u root -p -e "SELECT VERSION();"
```

## How to run it, step by step

1. **Install** Python 3 and MySQL Server, and make sure MySQL is running.
2. **Open a terminal in this folder.**
3. **Build the database and insert the seed data:**
   ```
   mysql -u root -p < problem2_DDL.sql
   mysql -u root -p < problem2_DML.sql
   mysql -u root -p < problem2_Queries.sql
   ```
   (The last line only prints the Lab 5 query results in the terminal.)
4. **Install the Python packages:**
   ```
   cd website
   pip install -r requirements.txt
   ```
5. **Tell the website your MySQL password.** Either write it in `DB_CONFIG` inside `website/app.py`,
   or set it in the terminal first:
   - Windows (cmd): `set DB_PASSWORD=your-password`
   - Windows (PowerShell): `$env:DB_PASSWORD="your-password"`
   - Mac / Linux: `export DB_PASSWORD=your-password`
6. **Start the website:** `python app.py`
7. **Open** http://127.0.0.1:5000 in your browser.

## Where every feature is

| Lab | Feature | Page (sidebar) |
|---|---|---|
| 3 | F2.1 Show books and authors | Books, Authors |
| 3 | F2.2 and F2.3 Add and edit a book or an author | "Add" and "Edit" buttons on Books and Authors |
| 3 | F2.4 and F2.5 Remove a book or an author (cascade) | "Remove" buttons on Books and Authors |
| 3 | Bonus: cover and photo upload | Book and author forms; pictures show in the tables |
| 4 | F2.1 Search books (LIKE, BETWEEN, category) with prepared statement (bonus) | Search books |
| 4 | F2.2 Catalogue (JOIN) | Catalogue |
| 4 | F2.3 Reports (GROUP BY, HAVING) | Reports |
| 4 | F2.4 Loans (JOIN, LEFT JOIN) | Loans |
| 4 | F2.5 Most borrowed (ORDER BY, LIMIT) | Most borrowed |
| 4 | F2.6 Authors and books (LEFT JOIN, JOIN) | Authors and books |
| 5 | F2.1 Above the average (scalar subquery, view) | Above the average |
| 5 | F2.2 Never borrowed (NOT EXISTS, checked against LEFT JOIN) | Never borrowed |
| 5 | F2.3 Best of the category (correlated subquery, view) | Best of the category |
| 5 | F2.4 Active members (derived table, EXISTS) | Active members |
| 5 | F2.5 Reviews (CASE, COALESCE, HAVING) | Reviews |
| 5 | F2.6 Countries and people (UNION, INTERSECT, EXCEPT) | Countries and people |
| 5 | Bonus: view `book_details` | Used by Books, Above the average, Best of the category |

The Dashboard shows the main numbers. Every report page has a "Show the SQL" box with the query it ran.

## Notes

- Removing an author also removes their books, and removing a book also removes its loans and reviews
  (`ON DELETE CASCADE`). The website asks for confirmation first.
- Pictures are saved in `website/static/uploads/` as `book_<id>` and `author_<id>`, so the tables keep
  exactly the schema of the labs. The folder already has pictures for the seed rows, so keep the seed
  data as it is.
- Running `problem2_DDL.sql` again resets the database. If you add your own test books or authors with
  pictures, delete those extra files from `website/static/uploads/` before submitting.
