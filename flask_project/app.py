from flask import Flask, render_template, request, redirect, url_for, session, flash
import psycopg2
import psycopg2.extras
import os
from werkzeug.utils import secure_filename
from functools import wraps
from PyPDF2 import PdfReader
import pandas as pd

# ------------------- APP CONFIG -------------------
app = Flask(__name__)
app.secret_key = 'your-secret-key'

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'books')
COVER_FOLDER = os.path.join(BASE_DIR, 'static', 'covers')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(COVER_FOLDER, exist_ok=True)

# ------------------- USER DATA -------------------
users = {
    "user": {"password": "123", "role": "user"},
    "admin": {"password": "456", "role": "admin"}
}

# ------------------- CONTEXT PROCESSOR -------------------
@app.context_processor
def inject_user():
    return dict(username=session.get("username"), role=session.get("role"))

# ------------------- LOGIN REQUIRED DECORATOR -------------------
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "username" not in session:
            flash("You must log in first.")
            return redirect(url_for("login", next=request.url))
        return f(*args, **kwargs)
    return decorated_function

# ------------------- DATABASE -------------------
def get_db_connection():
    conn = psycopg2.connect(
        host="localhost",
        database="librarydb",
        user="postgres",
        password="Mo@ha"
    )
    return conn

def get_books(category=None):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    if category:
        cur.execute("SELECT * FROM books WHERE category ILIKE %s", (f"%{category}%",))
    else:
        cur.execute("SELECT * FROM books ORDER BY id DESC")
    books = cur.fetchall()
    conn.close()
    return books

def book_key(book):
    return book.get('id') or book.get('filename') or (book.get('title'), book.get('author'))

def unique_books(books):
    seen = set()
    unique = []
    for book in books:
        key = book_key(book)
        if key in seen:
            continue
        seen.add(key)
        unique.append(book)
    return unique

def book_categories(book):
    raw_category = book.get('category') or 'General'
    separators = [',', '/', '|', ';']
    categories = [raw_category]
    for separator in separators:
        categories = [
            part.strip()
            for category in categories
            for part in category.split(separator)
            if part.strip()
        ]
    return categories or ['General']

def all_categories(books):
    return sorted({category for book in books for category in book_categories(book)})

def books_with_real_covers(books):
    missing_covers = {'', None, 'default_cover.png', 'download.jfif', 'book1.jpg', 'book2.jpg'}
    return [book for book in books if book.get('cover_image') not in missing_covers]

# ------------------- ROUTES -------------------

@app.route('/')
def home():
    books = unique_books(get_books())
    featured_books = books_with_real_covers(books)[:8] or books[:8]
    return render_template('index.html', featured_books=featured_books, username=session.get('username'))

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/availablebooks')
def availablebooks():
    search_query = request.args.get('search', '').lower()
    books = unique_books(get_books())
    if search_query:
        books = [
            b for b in books
            if search_query in (b.get('title') or '').lower()
            or search_query in (b.get('author') or '').lower()
            or search_query in (b.get('category') or '').lower()
        ]

    categories = all_categories(books)
    return render_template('availablebooks.html', books=books, categories=categories, selected_category="")

@app.route('/categories')
def categories():
    category = request.args.get('category', '').strip()
    all_books = unique_books(get_books())
    books = [
        book for book in all_books
        if not category or category.lower() in [cat.lower() for cat in book_categories(book)]
    ]
    categories = all_categories(all_books)
    return render_template('availablebooks.html', books=books, categories=categories, selected_category=category)

# ------------------- FREE E-BOOK LINKS -------------------
@app.route('/free-ebooks')
def free_ebooks():
    return render_template('free_ebooks.html')

@app.route('/free-ebooks/pdfdrive')
def free_ebooks_pdfdrive():
    return redirect("https://www.pdfdrive.com/")

@app.route('/free-ebooks/sindhculture')
def free_ebooks_sindhculture():
    return redirect("https://el.sindhculture.gov.pk/")

# ------------------- VIEW BOOK PDF -------------------
@app.route('/book/<int:book_id>')
def view_book(book_id):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SELECT * FROM books WHERE id = %s", (book_id,))
    book = cur.fetchone()
    conn.close()

    if not book:
        return "Book not found", 404

    if 'username' in session:
        return redirect(url_for('static', filename='books/' + book['filename']))
    else:
        flash("Please log in to access this book.")
        return redirect(url_for('login', next=request.url))

# ------------------- LOGIN / LOGOUT -------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password'].strip()
        if username in users and users[username]['password'] == password:
            session['username'] = username
            session['role'] = users[username]['role']
            next_page = request.args.get('next') or url_for('books_page')
            return redirect(next_page)
        else:
            error = "Invalid username or password"
    return render_template('login.html', error=error)




@app.route('/logout')
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for('login'))

# ------------------- ADMIN ROUTES -------------------
@app.route('/admin/add_book', methods=['GET', 'POST'])
@login_required
def add_book():
    if session.get('role') != 'admin':
        flash("Admins only!")
        return redirect(url_for('books_page'))

    if request.method == 'POST':
        file = request.files.get('pdf_file')
        filename = None
        title = None
        author = None

        if file and file.filename:
            filename = secure_filename(file.filename)
            pdf_path = os.path.join(UPLOAD_FOLDER, filename)
            file.save(pdf_path)
            try:
                reader = PdfReader(pdf_path)
                metadata = reader.metadata
                title = metadata.title if metadata.title else filename.rsplit('.', 1)[0]
                author = metadata.author if metadata.author else "Unknown Author"
            except:
                title = filename.rsplit('.', 1)[0]
                author = "Unknown Author"

        category = request.form.get('category') or "General"

        cover_file = request.files.get('cover_image')
        cover_filename = None
        if cover_file and cover_file.filename:
            cover_filename = secure_filename(cover_file.filename)
            cover_file.save(os.path.join(COVER_FOLDER, cover_filename))
        else:
            cover_filename = "download.jfif"

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO books (title, author, category, filename, cover_image) "
            "VALUES (%s, %s, %s, %s, %s)",
            (title, author, category, filename, cover_filename)
        )
        conn.commit()
        conn.close()

        flash('Book added successfully!', 'success')
        return redirect(url_for('books_page'))

    return render_template('add_book.html')

@app.route('/delete_book/<int:book_id>', methods=['POST'])
@login_required
def delete_book(book_id):
    if session.get('role') != 'admin':
        flash("Admins only!")
        return redirect(url_for('books_page'))

    conn = get_db_connection()
    cur = conn.cursor()
    # FIXED: Added space between DELETE and FROM
    cur.execute('DELETE FROM books WHERE id = %s', (book_id,))
    conn.commit()
    conn.close()

    flash('Book deleted successfully!', 'success')
    return redirect(url_for('books_page'))


# ------------------- SEARCH -------------------
@app.route('/search')
def search():
    query = request.args.get('q', '').strip()
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    sql = """
        SELECT * FROM books
        WHERE title ILIKE %s
        OR author ILIKE %s
        OR category ILIKE %s
    """
    pattern = f'%{query}%'
    cur.execute(sql, (pattern, pattern, pattern))
    results = cur.fetchall()
    conn.close()
    return render_template('search_results.html', books=results, query=query)

# ------------------- CAMPUS LIBRARY -------------------
@app.route('/campus-library-books')
def campus_library_books():
    file_path = os.path.join(BASE_DIR, 'static', 'files', 'books.xlsx')
    df = pd.read_excel(file_path)
    table_html = df.to_html(classes='table table-striped', index=False)
    return render_template('books_table.html', table_html=table_html)

# ------------------- BOOKS PAGE -------------------
@app.route('/books')
@login_required
def books_page():
    books = unique_books(get_books())
    categories = all_categories(books)
    books_by_category = {
        cat: [b for b in books if cat.lower() in [book_cat.lower() for book_cat in book_categories(b)]]
        for cat in categories
    }
    return render_template('books.html', books_by_category=books_by_category, categories=categories)

# ------------------- MAIN -------------------
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
