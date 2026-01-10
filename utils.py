import os
from PyPDF2 import PdfReader

def load_documents(folder_path: str) -> list[str]:
    """
    Load all text and PDF files from the given folder.
    Returns a list of strings, one per document.
    """
    documents = []

    for filename in os.listdir(folder_path):
        filepath = os.path.join(folder_path, filename)

        if filename.lower().endswith(".txt"):
            with open(filepath, "r", encoding="utf-8") as f:
                text = f.read().strip()
                if text:
                    documents.append(text)

        elif filename.lower().endswith(".pdf"):
            try:
                reader = PdfReader(filepath)
                text = ""
                for page in reader.pages:
                    text += page.extract_text() + "\n"
                if text.strip():
                    documents.append(text.strip())
            except Exception as e:
                print(f"Failed to read PDF {filename}: {e}")

    return documents
