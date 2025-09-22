# isbn_book_info.py
import requests

def get_book_info(isbn_number):
    try:
        google_url = f"https://www.googleapis.com/books/v1/volumes?q=isbn:{isbn_number}"
        google_response = requests.get(google_url, timeout=10)
        google_response.raise_for_status()
        google_data = google_response.json()

        if "items" in google_data and google_data["items"]:
            google_book = google_data["items"][0]["volumeInfo"]
            return {
                'title': google_book.get("title", "N/A"),
                'authors': google_book.get("authors", ["N/A"]),
                'pageCount': google_book.get("pageCount", 0),
                'categories': google_book.get("categories", ["N/A"]),
            }
    except requests.exceptions.RequestException as e:
        print(f"Google Books API request failed: {e}")

    try:
        openlibrary_url = f"https://openlibrary.org/api/books?bibkeys=ISBN:{isbn_number}&format=json&jscmd=data"
        openlibrary_response = requests.get(openlibrary_url, timeout=10)
        openlibrary_response.raise_for_status()
        openlibrary_data = openlibrary_response.json()
        
        key = f"ISBN:{isbn_number}"
        if key in openlibrary_data:
            book = openlibrary_data[key]
            return {
                'title': book.get("title", "N/A"),
                'authors': [author['name'] for author in book.get('authors', [])],
                'pageCount': book.get("number_of_pages", 0),
                'categories': [subject['name'] for subject in book.get('subjects', [])],
            }
    except requests.exceptions.RequestException as e:
        print(f"Open Library API request failed: {e}")

    return {"error": "Book not found in any available source"}

"""
--- FUNCTION SUMMARY ---
get_book_info(isbn_number): Fetches book metadata (title, author, etc.) for a given ISBN number. It first queries the Google Books API. If that fails or returns no results, it falls back to the Open Library API. It returns a dictionary of book information or an error dictionary if the book is not found.
"""