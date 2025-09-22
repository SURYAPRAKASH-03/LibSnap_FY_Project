# users.py
from flask import request, render_template, Flask, redirect, url_for, session
import psycopg2 as postgres
from datetime import datetime
import os
import json
from google import generativeai as genai
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__, static_folder="assets", template_folder=".")
app.secret_key = os.getenv("FLASK_SECRET_KEY", 'a_default_secret_key_for_development')

def get_db_connection():
    try:
        return postgres.connect(
            database=os.getenv("DB_NAME", "libsnap"),
            user=os.getenv("DB_USER", "postgres"),
            password=os.getenv("DB_PASSWORD", "root"),
            port=os.getenv("DB_PORT", "5432"),
            host=os.getenv("DB_HOST", "localhost")
        )
    except postgres.OperationalError as e:
        print(f"CRITICAL: Database connection failed. Please check credentials in .env and ensure PostgreSQL is running. Details: {e}")
        raise

def get_database_schema():
    schema = {}
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        tables = ['new_users', 'scanned_records']
        for table in tables:
            cursor.execute(f"SELECT column_name, data_type FROM information_schema.columns WHERE table_name = '{table}';")
            schema[table] = {row[0]: row[1] for row in cursor.fetchall()}
    except Exception as e:
        print(f"Error fetching database schema: {e}")
        return {}
    finally:
        if 'conn' in locals() and conn:
            cursor.close(); conn.close()
    return schema

@app.before_request
def create_user_table():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("CREATE TABLE IF NOT EXISTS new_users (roll_number VARCHAR(30) PRIMARY KEY, email VARCHAR(100) UNIQUE, password VARCHAR(255))")
        conn.commit()
    except Exception as e:
        print(f"Error creating new_users table: {e}")
    finally:
        if 'conn' in locals() and conn:
            cursor.close(); conn.close()

@app.route("/")
def index():
    return redirect(url_for('login'))

@app.route("/signup", methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        roll_number, email, password = request.form.get('roll_number'), request.form.get('email'), request.form.get('password')
        if not all([roll_number, email, password]):
            return render_template('index.html', error="All fields are required.")
        hashed_password = generate_password_hash(password)
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("INSERT INTO new_users (roll_number, email, password) VALUES (%s, %s, %s)", (roll_number, email, hashed_password))
            conn.commit()
            return redirect(url_for('login'))
        except postgres.IntegrityError:
            return render_template('index.html', error=f"Roll Number or Email already exists.")
        except Exception as e:
            return render_template('index.html', error=f"An unexpected error occurred: {e}")
        finally:
            if 'conn' in locals() and conn:
                cursor.close(); conn.close()
    return render_template('index.html')

@app.route("/login", methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        roll_number, password = request.form.get('roll_number'), request.form.get('password')
        if not roll_number or not password:
            return render_template('login.html', error="Roll number and password are required.")
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT roll_number, email, password FROM new_users WHERE roll_number = %s", (roll_number,))
            user = cursor.fetchone()
        except Exception as e:
            return render_template('login.html', error=f"Database error during login: {e}")
        finally:
            if 'conn' in locals() and conn: cursor.close(); conn.close()
        if user and check_password_hash(user[2], password):
            session['roll_number'], session['email'] = user[0], user[1]
            return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', error="Invalid roll number or password.")
    return render_template('login.html')

@app.route("/dashboard")
def dashboard():
    if 'roll_number' not in session: return redirect(url_for('login'))
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        roll_number_session = session['roll_number']
        cursor.execute("SELECT id, title, authors, due_date FROM scanned_records WHERE roll_number = %s AND returned = FALSE ORDER BY due_date ASC", (roll_number_session,))
        borrowed_books = cursor.fetchall()
        cursor.execute("SELECT title, authors, returned_at FROM scanned_records WHERE roll_number = %s AND returned = TRUE ORDER BY returned_at DESC LIMIT 10", (roll_number_session,))
        return_history = cursor.fetchall()
    except Exception as e:
        print(f"Dashboard error: {e}"); borrowed_books, return_history = [], []
    finally:
        if 'conn' in locals() and conn: cursor.close(); conn.close()
    return render_template('dashboard.html', borrowed_books=borrowed_books, return_history=return_history, user_email=session.get('email', 'N/A'), now=datetime.now())

@app.route('/ask', methods=['POST'])
def ask_gemini():
    question = request.json.get('question')
    if not question: return {'error': 'No question provided'}, 400
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key: return {'answer': "Error: GEMINI_API_KEY is not configured on the server."}, 500

    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-2.5-flash')
        prompt = f"""
        You are a PostgreSQL expert. Given the database schema below, convert the user's question into a valid PostgreSQL query.
        You must only generate a single, read-only SELECT statement. Do not generate UPDATE, INSERT, or DELETE statements.
        Return ONLY the raw SQL query, without any markdown formatting like ```sql.

        Database Schema: {json.dumps(get_database_schema(), indent=2)}
        User Question: "{question}"
        """
        response = model.generate_content(prompt)
        sql_query = response.text.strip().replace('`', '')
        if not sql_query.upper().startswith('SELECT'):
            raise ValueError("Safety check failed: Generated query is not a SELECT statement.")
        
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(sql_query)
        results = cursor.fetchall()
        column_names = [desc[0] for desc in cursor.description]
        
        if not results:
            answer = "I found no results for that query."
        else:
            header = " | ".join(map(str, column_names))
            answer = f"Found {len(results)} results:\n{header}\n" + "-"*len(header) + "\n"
            for row in results:
                answer += " | ".join(map(str, row)) + "\n"
        return {'answer': answer}

    except Exception as e:
        print(f"Error in /ask endpoint: {e}")
        return {'answer': f"An error occurred: {e}"}, 500
    finally:
        if 'conn' in locals() and conn:
             if 'cursor' in locals() and cursor: cursor.close(); 
             conn.close()

"""
--- FUNCTION SUMMARY ---
get_db_connection(): Establishes and returns a connection to the PostgreSQL database using credentials from environment variables.
get_database_schema(): Fetches and returns the schema (table and column names) for specified tables, used to provide context to the AI model.
create_user_table(): A setup function that runs before the first request to ensure the 'new_users' table exists.
index(): The root route that redirects users to the login page.
signup(): Handles user registration. Renders the signup form and processes POST requests to create new user accounts.
login(): Handles user authentication. Renders the login form and processes POST requests to verify credentials and create a user session.
dashboard(): Displays the user's dashboard, showing currently borrowed books and recent return history. Requires a valid user session.
ask_gemini(): The API endpoint for the chatbot. It takes a natural language question, uses the Gemini AI to convert it to a SQL query, executes the query against the database, and returns the formatted result.
"""
