import fitz
import json


def extract_from_pdf(pdf_path):
    doc = fitz.open(pdf_path)
    text = ""
    for page in doc:
        page_text = page.get_text() or ""
        text += page_text + "\n"
    doc.close()

    text = text.split("QUARTER")
    text = text[1:]

    return text


def main():
    """Main entry point."""
    import sys
    pdf_directory = "./pdfs"

    print("Starting PDF quiz extraction...")
    with open("./results/Consensus 2022-23 HS T1 Pack 1.json", "w") as f:
        json.dump(extract_from_pdf(
            "./pdfs/Consensus 2022-23 HS T1 Pack 1.pdf"), f)
    print("Quiz extraction complete.")


if __name__ == "__main__":
    main()
