## LibSnap - The Smart Library Assistant

LibSnap is a complete self-service library kiosk system designed to solve the common problem of students forgetting to return books on time. It creates a digital record of borrowed books, provides a web dashboard for students to track their loans, and even includes an AI assistant to help query library data.

<img width="1920" height="1016" alt="image" src="https://github.com/user-attachments/assets/b1d81bf3-e366-44f9-9551-172646b3d404" />
<img width="1065" height="722" alt="image" src="https://github.com/user-attachments/assets/6c66cf22-f72b-4a0a-9fc1-1fefb8bc40eb" />
<img width="1919" height="674" alt="image" src="https://github.com/user-attachments/assets/c1a94f6c-a462-4d93-a159-3c82ec8c2242" />
<img width="1099" height="390" alt="image" src="https://github.com/user-attachments/assets/c6f4d2dc-d3c4-443b-bf38-7b848e072a00" />



## Core Features

<b>Dual-Mode Kiosk:</b> Easily switch between Borrow and Return modes.

<b> Multi-Format Scanning: </b>

Scan student ID and book ISBN barcodes using a webcam.

<b> Use the intelligent "Scan by Cover" feature </b> which uses a YOLOv11n model (which is trained on book covers for book cover detection) and Google's Gemini Vision API when barcodes are damaged.

<b> Student Web Portal: </b> A full-featured web dashboard where students can sign up, log in, and view their currently borrowed books and return history.

<b> Librarian AI Assistant: </b> An integrated chatbot that allows librarians to ask natural language questions about the library's data (e.g., "how many books are overdue?", "Books which are borrowed today?").

<b> Live Book Tracking: </b> The kiosk UI displays a real-time list of all books currently on loan.

## Prerequisites

Before you begin, ensure you have the following software installed on your system:

Python (3.8 or newer): The programming language used for the project.

Download Python

During installation on Windows, make sure to check the box that says "Add Python to PATH".

PostgreSQL (12 or newer): The database used to store all user and book loan data.

Download PostgreSQL

During installation, you will be asked to set a password for the default postgres user. Remember this password! The default is "root"


##  Quick Start: Setup and Run

Follow these steps to get the entire LibSnap system running on your local machine.

Step 1: Get the Code

git clone https://github.com/SURYAPRAKASH-03/LibSnap_FY_Project

Step 2: Set Up the Database

You only need to do this once.

Open your PostgreSQL administration tool (like psql or pgAdmin).

Create a new, empty database for the project. The application will create the necessary tables for you automatically.

``CREATE DATABASE libsnap;``

Step 3: Configure Your Environment

This is the most important step. You need to provide your secret keys and database credentials.

In the project's root directory, find the .env file. If it doesn't exist, create it.

Copy the following template into your .env file and fill in your own values.

## PostgreSQL Database
## Use the credentials you set up during PostgreSQL installation <br>
DB_NAME="libsnap" <br>
DB_USER="postgres" <br>
DB_PASSWORD="root" <br>
DB_HOST="localhost" <br>
DB_PORT="5432" <br>

## Get this from Google AI Studio: https://aistudio.google.com/ <br>
GEMINI_API_KEY="your_google_ai_gemini_api_key_here"  <br>

## Flask Web Server 
## A random, secret string for session security
FLASK_SECRET_KEY="a_very_strong_and_random_secret_key_123!@#" 

## GMail for Email Alerts (Optional)
### For sending due date reminders. Requires a GMail "App Password". <br>
### See: https://support.google.com/accounts/answer/185833 <br>
GMAIL_ID="your_email@gmail.com" <br>
GMAIL_PASS="your_16_digit_app_password" # <-- Use an App Password, NOT your regular password <br>

## RUN THE `main.py` FILE TO START THE WINDOW

After running the script, you should see:

A Tkinter window for the LibSnap Kiosk will appear on your screen.

Your terminal will show that the Flask web server is running in the background at http://127.0.0.1:5000.

👨‍💻 How to Use LibSnap
The Kiosk Interface

Select a Mode: Click "Borrow Mode" or "Return Mode" to begin.

Scan Barcodes: Click "Start Barcode Scan" and hold up a student ID, followed by a book's ISBN barcode.

Scan Book Covers: If a barcode is damaged, click "Scan Book Cover". First, scan the student ID, then hold the book's front cover up to the camera.

Student Dashboard: Click "Open Student Dashboard" to open the web portal in your browser.

AI Assistant: Click "Librarian Chatbot" to open a window where you can ask questions about the library data.

The Student Web Dashboard

First Time? Sign Up!

Use the "Open Student Dashboard" button or go to http://127.0.0.1:5000 in your browser.

Click the link to "Create an account" and register with your Roll Number, email, and a password.

Log In: Use your Roll Number and password to log in.

View Your Books: The dashboard shows your currently borrowed books, their due dates, and your recent return history.

🤔 Troubleshooting

Database Connection Error:

Ensure your PostgreSQL server is running.

Double-check that your DB_USER and DB_PASSWORD in the .env file are correct.

Camera Not Working:

Make sure no other application is using your webcam.

Ensure the application has permission to access the camera.

ModuleNotFoundError:

Your dependencies might be out of date. Simply run the run.bat or run.sh script again, as it will always reinstall the required packages.

YOLO Model Not Found:

Make sure you have a folder named models in your project directory and the best.pt file is inside it.

Gemini API Error / 429 Error:

Make sure your GEMINI_API_KEY in the .env file is correct and valid.

You might be exceeding the free tier's rate limit. Wait a minute and try again.
