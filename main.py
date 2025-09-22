# main.py
import cv2
import pyttsx3
import threading
import tkinter as tk
from tkinter import ttk, scrolledtext
from datetime import datetime
from pyzbar.pyzbar import decode
import requests
import json
import os
import PIL.Image
from ultralytics import YOLO
from google import generativeai as genai
import webbrowser

from users import app as flask_app, get_db_connection
from isbn_book_info import get_book_info

current_mode = None

def create_table():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS scanned_records (
                id serial PRIMARY KEY, roll_number VARCHAR(30) NOT NULL, isbn_number VARCHAR(100),
                title VARCHAR(100), authors VARCHAR(300), pageCount INTEGER, categories VARCHAR(200),
                scanned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                due_date TIMESTAMP DEFAULT (CURRENT_TIMESTAMP + INTERVAL '15 days'),
                returned BOOLEAN DEFAULT FALSE, returned_at TIMESTAMP
            );
        ''')
        conn.commit()
    except Exception as e:
        print(f"Error creating table: {e}")
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def process_borrowing(roll_no, isbn):
    engine = pyttsx3.init()
    books_data = get_book_info(isbn)
    if 'error' in books_data:
        engine.say(f"Book information not found for ISBN {isbn}.")
        engine.runAndWait()
        return False
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO scanned_records (roll_number, isbn_number, title, authors, pageCount, categories) VALUES (%s, %s, %s, %s, %s, %s)",
            (roll_no, isbn, books_data.get('title', 'N/A'), ', '.join(books_data.get('authors', ['N/A'])), books_data.get('pageCount'), ', '.join(books_data.get('categories', ['N/A'])))
        )
        conn.commit()
        engine.say("Book borrowed successfully.")
        engine.runAndWait()
        return True
    except Exception as e:
        print(f"Database error during borrow: {e}")
        engine.say("Database error during borrow.")
        engine.runAndWait()
        return False
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def process_return(roll_no, isbn):
    engine = pyttsx3.init()
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE scanned_records SET returned = TRUE, returned_at = CURRENT_TIMESTAMP WHERE roll_number = %s AND isbn_number = %s AND returned = FALSE RETURNING id",
            (roll_no, isbn)
        )
        if cursor.fetchone():
            conn.commit()
            engine.say("Book returned successfully.")
            engine.runAndWait()
            return True
        else:
            engine.say("Return failed. This book is not on loan to you.")
            engine.runAndWait()
            return False
    except Exception as e:
        print(f"Database error during return: {e}")
        engine.say("Database error during return.")
        engine.runAndWait()
        return False
    finally:
        if 'conn' in locals() and conn:
            conn.close()

class ChatbotWindow(tk.Toplevel):
    FLASK_API_URL = "http://localhost:5000/ask"

    def __init__(self, parent):
        super().__init__(parent)
        self.title("LibSnap - Librarian AI Assistant")
        self.geometry("700x500")

        main_frame = tk.Frame(self, padx=10, pady=10)
        main_frame.pack(fill=tk.BOTH, expand=True)

        self.chat_history = scrolledtext.ScrolledText(main_frame, wrap=tk.WORD, state='disabled', font=("Arial", 11))
        self.chat_history.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        input_frame = tk.Frame(main_frame)
        input_frame.pack(fill=tk.X)

        self.question_entry = tk.Entry(input_frame, font=("Arial", 12))
        self.question_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5)
        self.question_entry.bind("<Return>", self.send_question_event)

        self.ask_button = tk.Button(input_frame, text="Ask Gemini", command=self.send_question_thread, font=("Arial", 10, "bold"))
        self.ask_button.pack(side=tk.RIGHT, padx=(10, 0))

        self.add_message("AI Assistant: Hello! How can I help you query the library data today?\n", "ai")

    def add_message(self, message, sender="user"):
        self.chat_history.config(state='normal')
        tag = "user_tag" if sender == "user" else "ai_tag"
        justify = tk.RIGHT if sender == "user" else tk.LEFT
        self.chat_history.tag_configure("user_tag", foreground="blue", justify=justify, font=("Arial", 11, "bold"))
        self.chat_history.tag_configure("ai_tag", foreground="darkgreen", justify=justify)
        self.chat_history.insert(tk.END, message + "\n\n", tag)
        self.chat_history.config(state='disabled')
        self.chat_history.see(tk.END)

    def send_question_thread(self):
        threading.Thread(target=self.send_question, daemon=True).start()

    def send_question_event(self, event):
        self.send_question_thread()

    def send_question(self):
        question = self.question_entry.get().strip()
        if not question:
            return

        self.add_message(f"You: {question}", "user")
        self.question_entry.delete(0, tk.END)
        self.ask_button.config(state='disabled', text="Thinking...")

        try:
            response = requests.post(self.FLASK_API_URL, json={'question': question}, timeout=30)
            response.raise_for_status()
            data = response.json()
            answer = data.get('answer', 'Sorry, I could not process that.')
            self.add_message(f"AI Assistant: {answer}", "ai")
        except requests.exceptions.RequestException as e:
            error_message = f"Network Error: Could not connect to the server.\nDetails: {e}"
            self.add_message(f"AI Assistant: {error_message}", "ai")
        except json.JSONDecodeError:
            error_message = "Error: Received an invalid response from the server."
            self.add_message(f"AI Assistant: {error_message}", "ai")
        finally:
            self.ask_button.config(state='normal', text="Ask Gemini")

class KioskApp:
    def __init__(self, root):
        self.root = root
        self.chatbot_window = None
        root.title("LibSnap - Self-Service Kiosk")
        root.geometry("1200x800") # Increased height slightly for the new button row
        root.configure(bg="#f0f0f0")
        root.protocol("WM_DELETE_WINDOW", self.stop_application)

        top_frame = tk.Frame(root, pady=10, bg="#f0f0f0")
        top_frame.pack(fill="x")
        mode_frame = tk.Frame(root, pady=10, bg="#f0f0f0")
        mode_frame.pack(fill="x")
        action_frame = tk.Frame(root, pady=10, bg="#f0f0f0")
        action_frame.pack(fill="x")
        list_frame = tk.Frame(root, pady=10, bg="#f0f0f0")
        list_frame.pack(fill="both", expand=True, padx=20)

        tk.Label(top_frame, text="LibSnap Kiosk", font=("Arial", 28, "bold"), bg="#f0f0f0").pack()
        self.status_label = tk.Label(top_frame, text="STATUS: Please select a mode to begin.", font=("Arial", 14), bg="#f0f0f0")
        self.status_label.pack(pady=10)

        btn_style = {"font": ("Arial", 14, "bold"), "pady": 15, "width": 20}
        tk.Button(mode_frame, text="Borrow Mode", command=lambda: self.set_mode('borrow'), bg="#28a745", fg="white", **btn_style).pack(side="left", padx=10, expand=True)
        tk.Button(mode_frame, text="Return Mode", command=lambda: self.set_mode('return'), bg="#007bff", fg="white", **btn_style).pack(side="left", padx=10, expand=True)

        action_btn_style = {"font": ("Arial", 12), "pady": 10, "width": 20}
        tk.Button(action_frame, text="Start Barcode Scan", command=self.start_scan_thread, bg="#6c757d", fg="white", **action_btn_style).pack(side="left", padx=10, expand=True)
        tk.Button(action_frame, text="Scan Book Cover", command=self.start_cover_scan_thread, bg="#17a2b8", fg="white", **action_btn_style).pack(side="left", padx=10, expand=True)
        tk.Button(action_frame, text="Librarian Chatbot", command=self.open_chatbot, bg="#ffc107", fg="black", **action_btn_style).pack(side="left", padx=10, expand=True)
        
        # --- NEW DASHBOARD BUTTON AND STOP BUTTON ---
        tk.Button(action_frame, text="Open Student Dashboard", command=self.open_dashboard, bg="#9c27b0", fg="white", **action_btn_style).pack(side="left", padx=10, expand=True)
        tk.Button(action_frame, text="Stop Application", command=self.stop_application, bg="#dc3545", fg="white", **action_btn_style).pack(side="left", padx=10, expand=True)
        
        tk.Label(list_frame, text="Live View: All Currently Borrowed Books", font=("Arial", 16, "bold"), bg="#f0f0f0").pack(pady=10)
        self.tree = ttk.Treeview(list_frame, columns=("Title", "Author", "Due Date"), show='headings', height=15)
        self.tree.heading("Title", text="Title"); self.tree.heading("Author", text="Author"); self.tree.heading("Due Date", text="Due Date")
        self.tree.column("Title", width=400); self.tree.column("Author", width=300); self.tree.column("Due Date", width=150)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.tree.yview); self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True); scrollbar.pack(side="right", fill="y")
        self.refresh_borrowed_list()
    
    # --- NEW FUNCTION TO OPEN THE DASHBOARD ---
    def open_dashboard(self):
        """Opens the web dashboard in the user's default browser."""
        url = "http://127.0.0.1:5000"
        self.status_label.config(text=f"STATUS: Opening dashboard at {url}...", fg="purple")
        webbrowser.open_new_tab(url)

    def set_mode(self, mode):
        global current_mode; current_mode = mode
        self.status_label.config(text=f"MODE: {mode.upper()}. Click 'Start Scanning' or 'Scan Book Cover'.", fg="darkgreen")

    def start_scan_thread(self):
        threading.Thread(target=self.scan_qr_codes, daemon=True).start()

    def start_cover_scan_thread(self):
        threading.Thread(target=self.scan_book_cover, daemon=True).start()

    def refresh_borrowed_list(self):
        for item in self.tree.get_children(): self.tree.delete(item)
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT title, authors, due_date FROM scanned_records WHERE returned = FALSE ORDER BY due_date ASC")
            for book in cursor.fetchall():
                due_date_str = book[2].strftime('%Y-%m-%d') if book[2] else 'N/A'
                self.tree.insert("", tk.END, values=(book[0], book[1], due_date_str))
        except Exception as e:
            print(f"Error refreshing list: {e}")
        finally:
            if 'conn' in locals() and conn: conn.close()

    def scan_qr_codes(self):
        if not current_mode:
            self.status_label.config(text="ERROR: Please select a mode first.", fg="red"); return
        engine = pyttsx3.init()
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            self.status_label.config(text="ERROR: Cannot open camera.", fg="red"); return

        roll_no, isbn_number = None, None
        self.status_label.config(text=f"STATUS: In {current_mode.upper()} mode. Scan ID card.", fg="blue")
        while True:
            ret, frame = cap.read()
            if not ret: break
            for barcode in decode(frame):
                barcode_data = barcode.data.decode('utf-8')
                if roll_no is None:
                    roll_no = barcode_data
                    engine.say(f'ID {roll_no} scanned.'); engine.runAndWait()
                    self.status_label.config(text="STATUS: ID Scanned. Now scan book.")
                elif isbn_number is None:
                    isbn_number = barcode_data
                    engine.say('ISBN scanned.'); engine.runAndWait()
                    process_func = process_borrowing if current_mode == 'borrow' else process_return
                    success = process_func(roll_no, isbn_number)
                    if success:
                        self.root.after(0, self.refresh_borrowed_list)
                    roll_no, isbn_number = None, None
                    self.status_label.config(text=f"STATUS: Ready for next scan in {current_mode.upper()} mode.")
            cv2.imshow("Scanner [Press 'q' to close]", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'): break
        cap.release(); cv2.destroyAllWindows()
        self.status_label.config(text="STATUS: Scanner stopped.", fg="black")

    def scan_book_cover(self):
        if not current_mode:
            self.status_label.config(text="ERROR: Please select a mode first.", fg="red"); return
        
        self.status_label.config(text="STATUS: Loading vision model...", fg="blue")
        try:
            model = YOLO("./models/best.pt")
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key: raise ValueError("GEMINI_API_KEY not set in .env file")
            genai.configure(api_key=api_key)
            vision_model = genai.GenerativeModel('gemini-pro-vision')
        except Exception as e:
            self.status_label.config(text=f"ERROR: Could not load model. {e}", fg="red"); return

        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            self.status_label.config(text="ERROR: Cannot open camera.", fg="red"); return

        roll_no = None
        engine = pyttsx3.init()
        self.status_label.config(text=f"STATUS: {current_mode.upper()} Mode. Scan ID card.", fg="blue")

        while True:
            success, img = cap.read()
            if not success: break
            
            cv2.imshow("Scanner [Press 'q' to close]", img)

            if roll_no is None:
                for barcode in decode(img):
                    roll_no = barcode.data.decode('utf-8')
                    engine.say(f'ID {roll_no} scanned.'); engine.runAndWait()
                    self.status_label.config(text="STATUS: ID Scanned. Now show book cover.")
                if cv2.waitKey(1) & 0xFF == ord('q'): break
                continue

            results = model(img)
            book_detected_in_frame = False
            for r in results:
                for box in r.boxes:
                    if box.conf[0].item() >= 0.78:
                        book_detected_in_frame = True
                        x1, y1, x2, y2 = map(int, box.xyxy[0])
                        cv2.rectangle(img, (x1, y1), (x2, y2), (255, 0, 255), 3)
                        cv2.imshow("Scanner [Press 'q' to close]", img)
                        break
                if book_detected_in_frame: break

            if book_detected_in_frame:
                self.status_label.config(text="STATUS: Book detected! Analyzing cover...")
                cv2.waitKey(500)
                
                try:
                    pil_image = PIL.Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
                    prompt = """Analyze the book cover. Return JSON with 'title' and 'author'. Example: {"title": "The Hobbit", "author": "J.R.R. Tolkien"}. If unsure, return {"title": "N/A", "author": "N/A"}. Return ONLY the JSON object."""
                    response = vision_model.generate_content([prompt, pil_image])
                    
                    cleaned_response = response.text.strip().replace("```json", "").replace("```", "")
                    book_data = json.loads(cleaned_response)
                    title, author = book_data.get('title', 'N/A'), book_data.get('author', 'N/A')

                    if title != 'N/A' and current_mode == 'borrow':
                        conn = get_db_connection()
                        cursor = conn.cursor()
                        cursor.execute("INSERT INTO scanned_records (roll_number, isbn_number, title, authors) VALUES (%s, %s, %s, %s)", (roll_no, 'COVER_SCAN', title, author))
                        conn.commit(); conn.close()
                        engine.say(f"Book, {title}, borrowed successfully."); self.root.after(0, self.refresh_borrowed_list)
                    else:
                        engine.say("Could not identify book from cover or invalid mode.")
                    engine.runAndWait()
                    break
                except Exception as e:
                    self.status_label.config(text=f"ERROR: AI analysis failed: {e}", fg="red")
                    engine.say("An error occurred during book analysis."); engine.runAndWait()
                    break

            if cv2.waitKey(1) & 0xFF == ord('q'): break
        
        cap.release(); cv2.destroyAllWindows()
        self.status_label.config(text="STATUS: Cover scanner stopped.", fg="black")


    def open_chatbot(self):
        if self.chatbot_window is None or not self.chatbot_window.winfo_exists():
            self.chatbot_window = ChatbotWindow(self.root)
        self.chatbot_window.lift()

    def stop_application(self):
        if self.root:
            self.root.quit()
            self.root.destroy()

def run_flask():
    flask_app.run(debug=False, use_reloader=False)

if __name__ == "__main__":
    create_table()
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()
    root = tk.Tk()
    app = KioskApp(root)
    root.mainloop()

"""
--- FUNCTION SUMMARY ---
(Summary remains the same, with the addition of the new open_dashboard function)
KioskApp.open_dashboard(): Opens the web dashboard login page in the user's default web browser.
...
"""