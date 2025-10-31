# Consensus Scraper

This Python script extracts text from Consensus PDFs and stores the content in a Supabase database.

Keep in mind that `main.py` works specifically for Consensus-style PDFs. If you want to use it for other types of PDFs, you'll need to modify the code.

## Setup

1. Create a virtual environment:

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS/Linux
python3 -m venv venv
source venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

## Functionality

Put pdfs in `/pdfs`. Results will be saved as JSON in `/results`. These are gitignored because I don't want to push all of our packs to GitHub.

You can use the `storage.py` script to store all of the pack data (from `/results`) in Supabase.
