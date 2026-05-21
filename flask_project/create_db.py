import sqlite3

# Connect (or create) the database
conn = sqlite3.connect('database.db')
cur = conn.cursor()

# Drop table if it exists to reset data
cur.execute("DROP TABLE IF EXISTS books")

# ✅ Create the books table with pdf_icon field
cur.execute('''
    CREATE TABLE books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        author TEXT NOT NULL,
        category TEXT NOT NULL,
        filename TEXT,
        pdf_icon TEXT
    )
''')

# Sample books (PDFs and icons must exist in static/books/ and static/icons/)
books = [
    ("Python Basics", "John Smith", "Programming", "python_basics.pdf", "pdf_red.jpg"),
    ("Myanmar Culture", "Daw Hnin", "History", "myanmar_culture.pdf", "pdf_green.jpg"),
    ("Networking Guide", "Jane Smith", "Networking", "networking_guide.pdf", "pdf_blue.jpg"),
    ("Web Development", "Ali Tan", "Web", "web_development.pdf", "pdf_orange.jpg"),
    ("Cybersecurity 101", "Sophia K.", "Security", "cybersecurity_101.pdf", "pdf_black.jpg"),
    ("HTML & CSS", "Linda G.", "Web", "html_css.pdf", "pdf_orange.jpg"),
    ("Data Science Intro", "Min Thu", "Data", "data_science.pdf", "pdf_blue.jpg"),
    ("AI for Beginners", "Dr. Han", "AI", "ai_intro.pdf", "pdf_gray.jpg"),
    ("Java Essentials", "Zaw Moe", "Programming", "java_essentials.pdf", "pdf_red.jpg"),
    ("Database Design", "Aye Aye", "Database", "db_design.pdf", "pdf_green.jpg")
]

# ✅ Insert sample books
cur.executemany("INSERT INTO books (title, author, category, filename, pdf_icon) VALUES (?, ?, ?, ?, ?)", books)

# Save and close
conn.commit()
conn.close()

print("✅ Database created with 10 books and icons!")