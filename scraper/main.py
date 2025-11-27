import os
import re
import sys
import pdfplumber
import json
from pathlib import Path
import logging
import json

logging.getLogger("pdfminer").setLevel(logging.ERROR)

DIR_PDFS = "./pdfs"
DIR_RESULTS = "./results"

PATTERN_QUESTION = r'^(\d+)\.\s+(.*)'
PATTERN_ANSWER = r'^A:(\s+).*'
PATTERN_X_PART = r'^(\d+)-Part (Blitz|Jailbreak)'
PATTERN_SET_OF = r'^Set of (\d+)'
PATTERN_SPLITS = r'^Splits:.*'
PATTERN_OTHER_SECTION = r'^(Double Jump)|(Jackpot)|(Streak)|(Jailbreak)'
PATTERN_IGNORE = r'^([A-Z\s]*(QUARTER|HALF|END OF GAME)[A-Z\s]*)|(PACK[\s\d]*)$'


def find_pdfs(dir_path):
    pdf_dir = Path(dir_path)
    if not pdf_dir.exists():
        raise FileNotFoundError("Directory {dir_path} does not exist.")

    pdf_files = [f for f in pdf_dir.iterdir() if f.suffix == '.pdf']
    if not pdf_files:
        raise FileNotFoundError(f"No PDF files found in {dir_path}")

    return pdf_files

def find_underlined_words(pdf):
    underlined_words = []
    last_underlined_word = ""

    for page in pdf.pages[1:]:
        for line in page.lines:
            for char in page.chars:
                is_y_matched = abs(char["y0"] - line["y0"]) <= 10
                is_x1_matched = line["x0"] - 0.5 <= char["x0"]
                is_x2_matched = char["x1"] <= line["x1"] + 2
                
                if is_y_matched and is_x1_matched and is_x2_matched:
                    last_underlined_word += char["text"]
            
            underlined_words.append(last_underlined_word)
            last_underlined_word = ""        
        
    if underlined_words[0] == "":
        underlined_words.pop(0)
        
    return underlined_words
    

def parse_pdf_to_text(pdf):
    text_lines = []
    for page in pdf.pages[1:]:
        text_lines += page.extract_text().split("\n")
    
    sections = []
    current_section = {}
    current_question = ""
    current_answer = ""
    ignore_next_line = False
     
    for line in text_lines:
        if re.match(PATTERN_QUESTION, line):
            if current_answer:
                current_section["questions"].append({
                    "question": current_question,
                    "answer": current_answer
                })
        
            question_match = re.match(PATTERN_QUESTION, line)
            
            question_num = question_match.group(1)
            current_question = question_match.group(2)
            current_answer = ""

        elif re.match(PATTERN_ANSWER, line):
            current_answer = re.match(PATTERN_ANSWER, line).group(0)

        elif (
            re.match(PATTERN_SET_OF, line) or re.match(PATTERN_X_PART, line) 
            or re.match(PATTERN_SPLITS, line) or re.match(PATTERN_OTHER_SECTION, line)
        ):
            if current_section:
                if current_answer:
                    current_section["questions"].append({
                        "question": current_question,
                        "answer": current_answer
                    })
                sections.append(current_section)
                current_question = ""
                current_answer = ""

            current_section = {
                "title": line,
                "questions": []
            }

        elif not re.match(PATTERN_IGNORE, line):
            if current_answer:
                current_answer += " " + line
            elif current_question:
                current_question += " " + line

    sections.append(current_section)
    print(json.dumps(sections, indent=2))


def write_output(output):
    json_path = Path(str(pdf_file).replace("pdfs/", "results/")).with_suffix('.json')
    with open(json_path, 'w') as f:
        json.dump(result, f, indent=2)

    print(f"Saved to {json_path}.")
    total_questions = sum(len(section["questions"]) for section in result["sections"])
    print(f"  - Extracted {total_questions} questions in {len(result['sections'])} sections.")


def main():
    try:
        pdf_files = find_pdfs(DIR_PDFS)
        print(f"Found {len(pdf_files)} PDF file(s).")

        for pdf_number, pdf_file in enumerate(pdf_files):
            with pdfplumber.open(pdf_file) as pdf:
                print(f"Parsing PDF #{pdf_number + 1}...")

                text_lines = parse_pdf_to_text(pdf)
                underlined_words = find_underlined_words(pdf)
        
        print("Finished parsing all PDF files!")
            

    except Exception as e:
        print("An error occured: ", e)

main()