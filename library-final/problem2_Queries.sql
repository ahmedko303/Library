USE library;

-- F2.1 Above the average: books that cost more than the average price (scalar subquery, view book_details)
SELECT bd.title, bd.author, bd.price,
       (SELECT AVG(price) FROM book) AS library_average
FROM book_details bd
WHERE bd.price > (SELECT AVG(price) FROM book)
ORDER BY bd.price DESC;

-- F2.2 (a) Never borrowed: books with no loan (NOT EXISTS)
SELECT b.book_id, b.title
FROM book b
WHERE NOT EXISTS (SELECT * FROM loan l WHERE l.book_id = b.book_id)
ORDER BY b.book_id;

-- F2.2 (b) Never borrowed: members with no loan (NOT EXISTS)
SELECT m.member_id, m.name
FROM member m
WHERE NOT EXISTS (SELECT * FROM loan l WHERE l.member_id = m.member_id)
ORDER BY m.member_id;

-- F2.2 (check a) The same books with LEFT JOIN (Lab 4)
SELECT b.book_id, b.title
FROM book b
LEFT JOIN loan l ON l.book_id = b.book_id
WHERE l.loan_id IS NULL
ORDER BY b.book_id;

-- F2.2 (check b) The same members with LEFT JOIN (Lab 4)
SELECT m.member_id, m.name
FROM member m
LEFT JOIN loan l ON l.member_id = m.member_id
WHERE l.loan_id IS NULL
ORDER BY m.member_id;

-- F2.3 (a) Best of the category: the most expensive book of each category (correlated subquery, view book_details)
SELECT bd.category, bd.title, bd.price
FROM book_details bd
WHERE bd.price = (SELECT MAX(x.price) FROM book x WHERE x.category_id = bd.category_id)
ORDER BY bd.category;

-- F2.3 (b) Books that cost more than the average price of their own category (correlated subquery, view book_details)
SELECT bd.category, bd.title, bd.price
FROM book_details bd
WHERE bd.price > (SELECT AVG(x.price) FROM book x WHERE x.category_id = bd.category_id)
ORDER BY bd.category, bd.price DESC;

-- F2.4 (a) Average number of loans per member, members with 0 loans count too (derived table)
SELECT AVG(t.loans) AS average_loans
FROM (SELECT m.member_id, COUNT(l.loan_id) AS loans
      FROM member m
      LEFT JOIN loan l ON l.member_id = m.member_id
      GROUP BY m.member_id) t;

-- F2.4 (a) Members who have more loans than this average
SELECT m.member_id, m.name, COUNT(*) AS loans
FROM member m
JOIN loan l ON l.member_id = m.member_id
GROUP BY m.member_id, m.name
HAVING COUNT(*) > (SELECT AVG(t.loans)
                   FROM (SELECT m2.member_id, COUNT(l2.loan_id) AS loans
                         FROM member m2
                         LEFT JOIN loan l2 ON l2.member_id = m2.member_id
                         GROUP BY m2.member_id) t)
ORDER BY loans DESC, m.name;

-- F2.4 (b) Authors who have at least one book that was borrowed (EXISTS)
SELECT a.author_id, a.name
FROM author a
WHERE EXISTS (SELECT *
              FROM book b
              JOIN loan l ON l.book_id = b.book_id
              WHERE b.author_id = a.author_id)
ORDER BY a.author_id;

-- F2.5 (a) Every book with its number of reviews, average rating and label (LEFT JOIN, CASE, COALESCE)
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
ORDER BY b.book_id;

-- F2.5 (b) Books whose average rating is higher than the average of all the ratings (HAVING)
SELECT b.book_id, b.title, AVG(r.rating) AS average_rating
FROM book b
JOIN review r ON r.book_id = b.book_id
GROUP BY b.book_id, b.title
HAVING AVG(r.rating) > (SELECT AVG(rating) FROM review)
ORDER BY average_rating DESC, b.title;

-- F2.6 (a) Countries of the authors and of the publishers, each once (UNION)
SELECT country FROM author
UNION
SELECT country FROM publisher
ORDER BY country;

-- F2.6 (b) Countries that have both an author and a publisher (INTERSECT, MySQL 8.0.31 or later)
SELECT country FROM author
INTERSECT
SELECT country FROM publisher
ORDER BY country;

-- F2.6 (c) Countries that have an author but no publisher (EXCEPT, MySQL 8.0.31 or later)
SELECT country FROM author
EXCEPT
SELECT country FROM publisher
ORDER BY country;

-- F2.6 (d) Names of the authors and of the members, with the type, sorted by name (UNION)
SELECT name, 'Author' AS type FROM author
UNION
SELECT name, 'Member' AS type FROM member
ORDER BY name;
