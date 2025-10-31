import os
import re
import fitz
import json
from pathlib import Path


def normalize_text(text):
    text = text.replace("\u2019", "'")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r"\s*(\d+\.\s+)", r"\n\1", text)
    text = re.sub(r"\sA:\s*", "\nA: ", text)
    header_patterns = [
        r"\b(FIRST|SECOND|THIRD|FOURTH)\s+QUARTER\b",
        r"\bSPLITS?:\s*[^\n]*",
        r"\b\d+\s*[- ]?PART\s+BLITZ\b",
        r"\bSET\s+OF\s+\d+(?::\s*[^\n]*)?",
        r"\bSTREAKS?\b",
        r"\bJACKPOT\b",
        r"\bJAILBREAK\b",
        r"\bDOUBLE\s+JUMPS?\b",
        r"\bDEEP\s+DIVE\b",
    ]
    header_re = '|'.join(f'(?:{p})' for p in header_patterns)
    text = re.sub(rf"\s*({header_re})\s*", r"\n\1\n",
                  text, flags=re.IGNORECASE)
    text = re.sub(r"\n{2,}", "\n", text)
    return text.strip()


def find_headers(text):
    headers = []
    patterns = [
        r'\b(FIRST|SECOND|THIRD|FOURTH)\s+QUARTER\b',
        r'\bSPLITS?:\s*[^\n]*',
        r'\b\d+\s*[- ]?PART\s+BLITZ\b',
        r'\bSET\s+OF\s+\d+(?::\s*[^\n]*)?',
        r'\bSTREAKS?\b',
        r'\bJACKPOT\b',
        r'\bJAILBREAK\b',
        r'\bDOUBLE\s+JUMP\b',
        r'\bDEEP\s+DIVE\b',
    ]
    hdr_re = re.compile('|'.join(f'(?:{p})' for p in patterns), re.IGNORECASE)
    for m in hdr_re.finditer(text):
        raw = m.group(0)
        title = clean_text(raw)
        if re.search(r'\bSET\s+OF\s+\d+', raw, re.IGNORECASE):
            line_end = text.find('\n', m.end())
            if line_end != -1:
                parts = []
                cursor = line_end
                skipped_blanks = 0
                for _ in range(5):
                    next_start = cursor + 1
                    if next_start >= len(text):
                        break
                    next_end = text.find('\n', next_start)
                    if next_end == -1:
                        next_end = len(text)
                    nxt = (text[next_start:next_end] or '').strip()
                    if not nxt:
                        if skipped_blanks < 1:
                            skipped_blanks += 1
                            cursor = next_end
                            continue
                        else:
                            break
                    if re.match(r'^\d+\.', nxt):
                        break
                    if nxt.startswith('A:'):
                        break
                    if hdr_re.match(nxt):
                        break
                    if parts:
                        prev = parts[-1]
                        if prev.endswith('-'):
                            parts[-1] = prev[:-1] + nxt
                        else:
                            parts.append(nxt)
                    else:
                        if raw.endswith('-'):
                            parts.append(nxt)
                        else:
                            parts.append(nxt)
                    cursor = next_end
                if parts:
                    if raw.endswith('-'):
                        title = clean_text(
                            raw[:-1] + parts[0] + (' ' + ' '.join(parts[1:]) if len(parts) > 1 else ''))
                    else:
                        title = clean_text(raw + ' ' + ' '.join(parts))
        headers.append((m.start(), title))
    headers.sort(key=lambda x: x[0])
    return headers


def classify_set(title: str):
    if not title:
        return "general"
    if re.search(r"\b\d+\s*[- ]?PART\s+BLITZ\b", title, re.IGNORECASE):
        return "blitz"
    if re.search(r"\b(FIRST|SECOND|THIRD|FOURTH)\s+QUARTER\b", title, re.IGNORECASE):
        return "quarter"
    if re.search(r"\bSET\s+OF\s+\d+\b", title, re.IGNORECASE):
        return "set_of"
    if re.search(r"\bSTREAKS?\b", title, re.IGNORECASE):
        return "streaks"
    if re.search(r"\bSPLITS?\b", title, re.IGNORECASE):
        return "splits"
    if re.search(r"\bJACKPOT\b", title, re.IGNORECASE):
        return "jackpot"
    if re.search(r"\bJAILBREAK\b", title, re.IGNORECASE):
        return "jailbreak"
    if re.search(r"\bDOUBLE\s+JUMP\b", title, re.IGNORECASE):
        return "double_jump"
    if re.search(r"\bDEEP\s+DIVE\b", title, re.IGNORECASE):
        return "deep_dive"
    return "general"


def extract_formatted_text_from_pdf(pdf_path, debug=False):
    doc = fitz.open(pdf_path)
    formatted_text = []
    bold_count = 0

    for page_num, page in enumerate(doc):
        blocks = page.get_text("dict")["blocks"]

        for block in blocks:
            if "lines" not in block:
                continue

            for line in block["lines"]:
                for span in line["spans"]:
                    text = span["text"]
                    font = span["font"]
                    flags = span["flags"]

                    is_bold = "Bold" in font or (flags & 2**4)
                    is_italic = "Italic" in font or (flags & 2**1)
                    is_underline = flags & 2**0

                    if is_bold:
                        bold_count += 1
                        if debug and bold_count <= 10:
                            print(
                                f"  Found bold on page {page_num + 1}: '{text}' (font: {font})")

                    formatted_text.append({
                        "text": text,
                        "bold": is_bold,
                        "italic": is_italic,
                        "underline": is_underline,
                        "font": font,
                        "page": page_num,
                        "bbox": span["bbox"]
                    })

    if debug:
        print(f"\nTotal bold spans found: {bold_count}")
        if bold_count == 0:
            print("\nSample formatting from first page:")
            page = doc[0]
            blocks = page.get_text("dict")["blocks"]
            count = 0
            for block in blocks:
                if "lines" not in block or count >= 10:
                    continue
                for line in block["lines"]:
                    for span in line["spans"]:
                        if count >= 10:
                            break
                        text = span["text"].strip()
                        if text:
                            font = span["font"]
                            flags = span["flags"]
                            is_bold = "Bold" in font or (flags & 2**4)
                            is_underline = flags & 2**0
                            print(
                                f"  '{text[:40]}' | font: {font} | bold: {is_bold} | underline: {is_underline}")
                            count += 1

    doc.close()
    return formatted_text


def find_required_terms(answer_text: str, formatted_text):
    required = []
    bold_spans = []

    for span in formatted_text:
        if span["bold"]:
            span_text = span["text"].strip()
            if span_text:
                bold_spans.append({
                    "text": span_text,
                    "page": span["page"],
                    "bbox": span["bbox"]
                })

    if not answer_text:
        return required

    answer_normalized = re.sub(r'\s+', ' ', answer_text.lower().strip())

    i = 0
    while i < len(bold_spans):
        span = bold_spans[i]
        span_text = span["text"]
        span_normalized = span_text.lower().strip()

        if not span_normalized:
            i += 1
            continue

        phrase = span_text
        j = i + 1
        while j < len(bold_spans):
            next_span = bold_spans[j]
            if (next_span["page"] == span["page"] and
                    abs(next_span["bbox"][0] - bold_spans[j-1]["bbox"][2]) < 10):
                phrase += " " + next_span["text"]
                j += 1
            else:
                break

        phrase_normalized = re.sub(r'\s+', ' ', phrase.lower().strip())

        if phrase_normalized in answer_normalized:
            if phrase not in required:
                required.append(phrase)
            i = j
        else:
            i += 1

    return required


def parse_answer_modifiers(ans: str, formatted_text):
    if not ans:
        return ans, [], [], [], [], []

    accepts = []
    rejects = []
    prompts = []
    pronunciations = []
    required = find_required_terms(ans, formatted_text)

    accept_pattern = r'\(accept:?\s*([^)]+)\)'
    reject_pattern = r'\(reject:?\s*([^)]+)\)'
    prompt_pattern = r'\(prompt(?:\s+on)?:?\s*([^)]+)\)'
    pronunciation_pattern = r'\[([^\]]+)\]'

    for match in re.finditer(accept_pattern, ans, re.IGNORECASE):
        content = match.group(1).strip()
        items = [item.strip() for item in content.split(',')]
        accepts.extend(items)

    for match in re.finditer(reject_pattern, ans, re.IGNORECASE):
        content = match.group(1).strip()
        items = [item.strip() for item in content.split(',')]
        rejects.extend(items)

    for match in re.finditer(prompt_pattern, ans, re.IGNORECASE):
        content = match.group(1).strip()
        items = [item.strip() for item in content.split(',')]
        prompts.extend(items)

    for match in re.finditer(pronunciation_pattern, ans):
        content = match.group(1).strip()
        pronunciations.append(content)

    cleaned = re.sub(accept_pattern, '', ans, flags=re.IGNORECASE)
    cleaned = re.sub(reject_pattern, '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(prompt_pattern, '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(pronunciation_pattern, '', cleaned)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()

    return cleaned, accepts, rejects, prompts, pronunciations, required


def clean_answer(ans: str):
    if not ans:
        return ans
    
    split_title_pattern = r'\n\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s*$'
    ans = re.sub(split_title_pattern, '', ans).strip()
    
    ans = re.sub(r"\s+", " ", ans)
    ans = re.sub(r"[_\-\u2014—]{3,}\s*$", "", ans).strip()

    header_patterns = [
        r"\b(FIRST|SECOND|THIRD|FOURTH)\s+QUARTER\b",
        r"\bSPLITS?:\s*[^\n]*",
        r"\b\d+\s*[- ]?PART\s+BLITZ\b",
        r"\bSET\s+OF\s+\d+(?::\s*[^\n]*)?",
        r"\bSTREAKS?\b",
        r"\bJACKPOT\b",
        r"\bJAILBREAK\b",
        r"\bDOUBLE\s+JUMPS?\b",
        r"\bDEEP\s+DIVE\b",
    ]
    for pattern in header_patterns:
        ans = re.sub(pattern + r".*$", "", ans, flags=re.IGNORECASE).strip()

    return ans


def clean_text(s: str):
    if s is None:
        return ""
    # If the question line is split by newlines, remove spaces in parsed words
    if len(s.split("\n")) > 4 and not "Part 1:" in s:
        s = " ".join([x.replace(" ", "") for x in s.split("\n")])
    # Replace multiple whitespace characters (spaces, tabs, newlines) with single spaces
    return re.sub(r"\s+", " ", s).strip()


def clean_inline_text(s: str) -> str:
    if not s:
        return s
    s = re.sub(r"([A-Za-z0-9])\s+([,.;:!?])", r"\1\2", s)
    s = re.sub(r"([A-Za-z])\s+(['’]s\b)", r"\1\2", s)
    return s


def split_jackpot_parts(question_text: str):
    part_pattern = r'Part\s+(\d+):\s*'
    parts = re.split(part_pattern, question_text, flags=re.IGNORECASE)

    if len(parts) <= 1:
        return [question_text]

    result = []
    for i in range(1, len(parts), 2):
        if i + 1 < len(parts):
            part_num = parts[i]
            part_text = parts[i + 1].strip()
            result.append(part_text)

    return result if result else [question_text]


def parse_questions(text, formatted_text):
    questions = []
    headers = find_headers(text)
    header_patterns = [
        r'\b(FIRST|SECOND|THIRD|FOURTH)\s+QUARTER\b',
        r'\bSPLITS?:\s*[^\n]*',
        r'\b\d+\s*[- ]?PART\s+BLITZ\b',
        r'\bSET\s+OF\s+\d+(?::\s*[^\n]*)?',
        r'\bSTREAKS?\b',
        r'\bJACKPOT\b',
        r'\bJAILBREAK\b',
        r'\bDOUBLE\s+JUMPS?\b',
        r'\bDEEP\s+DIVE\b',
    ]
    header_re = '|'.join(f'(?:{p})' for p in header_patterns)
    pattern = re.compile(
        rf'(?:^|\n)(\d+)\.\s+(.*?)(?=\n\d+\.|\n(?:{header_re})|\Z)', re.DOTALL | re.IGNORECASE)
    for m in pattern.finditer(text):
        num = m.group(1)
        block = m.group(0) or ""
        q_body = m.group(2) or ""

        qtext = clean_text(re.split(r'\nA:\s*', q_body, maxsplit=1)[0])

        qtext = clean_inline_text(qtext)
        raw_answers = re.findall(
            r'\nA:\s*(.*?)(?=\nA:|\n[A-Z][^\n]*\.(?:\n|$)|\Z)', block, flags=re.DOTALL)
        title = None
        kind = "general"
        if headers:
            idx = 0
            lo, hi = 0, len(headers) - 1
            pos = m.start()
            while lo <= hi:
                mid = (lo + hi) // 2
                if headers[mid][0] <= pos:
                    idx = mid
                    lo = mid + 1
                else:
                    hi = mid - 1
            if headers[idx][0] <= pos:
                base_header = headers[idx][1]
                title = base_header
                kind = classify_set(title)
        title = clean_text(title or "")
        group_id = idx if (headers and headers[idx][0] <= (m.start())) else -1

        verbatim = block.strip()

        answers = []
        all_accepts = []
        all_rejects = []
        all_prompts = []
        all_pronunciations = []

        if raw_answers:
            if kind == "streaks":
                for seg in raw_answers:
                    merged = ' '.join(part.strip()
                                      for part in seg.split('\n'))
                    merged = clean_text(merged)
                    merged = clean_inline_text(merged)
                    parts = [p.strip() for p in merged.split(',')]
                    for p in parts:
                        item = clean_answer(clean_inline_text(p))
                        if item and re.search(r'[A-Za-z0-9]', item) and item != ',':
                            cleaned, accepts, rejects, prompts, pronunciations, required = parse_answer_modifiers(
                                item, formatted_text)
                            if cleaned:
                                answers.append(
                                    {"text": cleaned, "require": required})
                                all_accepts.extend(
                                    [{"text": a, "require": find_required_terms(a, formatted_text)} for a in accepts])
                                all_rejects.extend(
                                    [{"text": r, "require": find_required_terms(r, formatted_text)} for r in rejects])
                                all_prompts.extend([{"text": pr, "require": find_required_terms(
                                    pr, formatted_text)} for pr in prompts])
                                all_pronunciations.extend(pronunciations)
            else:
                for seg in raw_answers:
                    item = clean_answer(clean_inline_text(clean_text(seg)))
                    if item:
                        cleaned, accepts, rejects, prompts, pronunciations, required = parse_answer_modifiers(
                            item, formatted_text)
                        if cleaned:
                            answers.append(
                                {"text": cleaned, "require": required})
                            all_accepts.extend(
                                [{"text": a, "require": find_required_terms(a, formatted_text)} for a in accepts])
                            all_rejects.extend(
                                [{"text": r, "require": find_required_terms(r, formatted_text)} for r in rejects])
                            all_prompts.extend([{"text": pr, "require": find_required_terms(
                                pr, formatted_text)} for pr in prompts])
                            all_pronunciations.extend(pronunciations)

        if kind == "jackpot":
            question_parts = split_jackpot_parts(qtext)
            question_data = {
                "number": num,
                "questions": question_parts,
                "answers": answers,
                "verbatim": verbatim,
                "set": title or "",
                "set_kind": kind,
                "group_id": group_id,
                "pos": m.start()
            }
        else:
            question_data = {
                "number": num,
                "question": qtext,
                "answers": answers,
                "verbatim": verbatim,
                "set": title or "",
                "set_kind": kind,
                "group_id": group_id,
                "pos": m.start()
            }

        if all_accepts:
            question_data["accepts"] = all_accepts
        if all_rejects:
            question_data["rejects"] = all_rejects
        if all_prompts:
            question_data["prompts"] = all_prompts
        if all_pronunciations:
            question_data["pronunciations"] = all_pronunciations

        questions.append(question_data)
    return questions


def extract_from_pdf(pdf_path, debug=False):
    try:
        formatted_text = extract_formatted_text_from_pdf(pdf_path, debug=debug)

        doc = fitz.open(pdf_path)
        text = ""
        for page in doc:
            page_text = page.get_text() or ""
            text += page_text + "\n"
        doc.close()

        text = normalize_text(text)
        questions = parse_questions(text, formatted_text)

        grouped = {}
        for q in questions:
            key = (q.get("group_id"), q.get("set")
                   or "", q.get("set_kind") or "general")
            if key not in grouped:
                grouped[key] = {
                    "title": key[1],
                    "type": key[2],
                    "questions": [],
                    "first_pos": q.get("pos", 0)
                }
            else:
                if q.get("pos", 0) < grouped[key].get("first_pos", 0):
                    grouped[key]["first_pos"] = q.get("pos", 0)
            question_obj = {
                "number": q["number"],
                "verbatim": q.get("verbatim", "")
            }
            if "answers" in q:
                question_obj["answers"] = q.get("answers", [])
            if "questions" in q:
                question_obj["questions"] = q["questions"]
            elif "question" in q:
                question_obj["question"] = q.get("question", "")
            if "accepts" in q:
                question_obj["accepts"] = q["accepts"]
            if "rejects" in q:
                question_obj["rejects"] = q["rejects"]
            if "prompts" in q:
                question_obj["prompts"] = q["prompts"]
            if "pronunciations" in q:
                question_obj["pronunciations"] = q["pronunciations"]
            grouped[key]["questions"].append(question_obj)

        ordered_groups = sorted(
            grouped.items(), key=lambda kv: kv[1].get("first_pos", 0))

        sets = []
        for _, group in sorted(grouped.items(), key=lambda kv: kv[1].get("first_pos", 0)):
            if group.get("type") == "streaks":
                qs = group.get("questions", [])
                n = len(qs)
                if n > 0:
                    mid = (n + 1) // 2
                    g1 = {
                        "title": "streak",
                        "type": "streak",
                        "questions": qs[:mid],
                        "first_pos": group.get("first_pos", 0)
                    }
                    g1["length"] = len(g1["questions"])
                    sets.append(g1)
                    if mid < n:
                        g2 = {
                            "title": "streak",
                            "type": "streak",
                            "questions": qs[mid:],
                            "first_pos": group.get("first_pos", 0) + 0.01
                        }
                        g2["length"] = len(g2["questions"])
                        sets.append(g2)
                else:
                    empty = {
                        "title": "streak",
                        "type": "streak",
                        "questions": [],
                        "first_pos": group.get("first_pos", 0),
                        "length": 0
                    }
                    sets.append(empty)
            elif group.get("type") == "splits":
                qs = group.get("questions", [])
                n = len(qs)
                if n > 0:
                    mid = n // 2

                    main_title = group.get("title", "")
                    part1_title = ""
                    part2_title = ""
                    part2_description = ""

                    if ":" in main_title and "&" in main_title:
                        parts = main_title.split(":", 1)[1].strip()
                        if "&" in parts:
                            split_parts = parts.split("&")
                            part1_title = split_parts[0].strip()
                            part2_title = split_parts[1].strip()

                    if mid > 0 and qs[mid - 1].get("verbatim"):
                        last_q_verbatim = qs[mid - 1]["verbatim"]
                        lines = last_q_verbatim.split("\n")
                        found_answer = False
                        for i, line in enumerate(lines):
                            line_stripped = line.strip()
                            if line_stripped.startswith("A:"):
                                found_answer = True
                                continue
                            if found_answer and line_stripped and not re.match(r'^\d+\.', line_stripped):
                                if re.match(r'^[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*$', line_stripped):
                                    if not part2_title:
                                        part2_title = line_stripped
                                    elif not part2_description:
                                        part2_description = line_stripped
                                elif not part2_description and part2_title:
                                    part2_description = line_stripped

                    part1 = {
                        "title": part1_title or main_title,
                        "type": "splits",
                        "questions": qs[:mid],
                        "first_pos": group.get("first_pos", 0),
                        "length": mid
                    }
                    part2 = {
                        "title": part2_title or main_title,
                        "type": "splits",
                        "questions": qs[mid:],
                        "first_pos": group.get("first_pos", 0),
                        "length": n - mid
                    }
                    if part2_description:
                        part2["description"] = part2_description

                    split_set = {
                        "title": main_title,
                        "type": "splits",
                        "questions": [part1, part2],
                        "first_pos": group.get("first_pos", 0),
                        "length": 2
                    }
                    sets.append(split_set)
            elif group.get("type") == "deep_dive":
                qs = group.get("questions", [])
                if len(qs) > 0:
                    first_q = qs[0]
                    remaining_qs = qs[1:]

                    description = ""
                    if first_q.get("verbatim"):
                        lines = first_q["verbatim"].split("\n")
                        for i, line in enumerate(lines):
                            line_stripped = line.strip()
                            if line_stripped and not line_stripped.startswith("A:") and not re.match(r'^\d+\.', line_stripped):
                                if i > 0 and lines[i-1].strip().startswith("A:"):
                                    description = line_stripped
                                    break

                    intro_set = {
                        "title": "Introduction",
                        "type": "deep_dive",
                        "questions": [first_q],
                        "first_pos": group.get("first_pos", 0),
                        "length": 1
                    }

                    followup_set = {
                        "title": description or "Follow-up Questions",
                        "type": "deep_dive",
                        "questions": remaining_qs,
                        "first_pos": group.get("first_pos", 0),
                        "length": len(remaining_qs)
                    }

                    deep_dive_set = {
                        "title": group.get("title", ""),
                        "type": "deep_dive",
                        "questions": [intro_set, followup_set],
                        "first_pos": group.get("first_pos", 0),
                        "length": 2
                    }
                    if description:
                        deep_dive_set["description"] = description

                    sets.append(deep_dive_set)
            elif group.get("type") == "double_jump":
                qs = group.get("questions", [])
                if len(qs) >= 2:
                    mid = len(qs) // 2

                    jump1 = {
                        "title": group.get("title", ""),
                        "type": "double_jump",
                        "questions": qs[:mid],
                        "first_pos": group.get("first_pos", 0),
                        "length": mid
                    }
                    jump2 = {
                        "title": group.get("title", ""),
                        "type": "double_jump",
                        "questions": qs[mid:],
                        "first_pos": group.get("first_pos", 0),
                        "length": len(qs) - mid
                    }

                    double_jump_set = {
                        "title": group.get("title", ""),
                        "type": "double_jump",
                        "questions": [jump1, jump2],
                        "first_pos": group.get("first_pos", 0),
                        "length": 2
                    }
                    sets.append(double_jump_set)
            else:
                group["length"] = len(group["questions"])
                sets.append(group)

        return {
            "filename": Path(pdf_path).name,
            "raw_text": text,
            "total_questions": questions[-1]["number"],
            "sets": sets
        }
    except Exception as e:
        print(f"Error extracting from {pdf_path}: {e}")
        return {
            "filename": Path(pdf_path).name,
            "error": str(e),
            "sets": []
        }


def process_pdf_directory(directory_path, debug=False):
    pdf_dir = Path(directory_path)

    if not pdf_dir.exists():
        print(f"Directory {directory_path} does not exist")
        return

    pdf_files = [f for f in pdf_dir.iterdir() if f.suffix.lower() == '.pdf']

    if not pdf_files:
        print(f"No PDF files found in {directory_path}")
        return

    print(f"Found {len(pdf_files)} PDF files")

    for pdf_file in pdf_files:
        print(f"Processing {pdf_file.name}...")
        if debug:
            print(f"\n=== Checking formatting in {pdf_file.name} ===")
        result = extract_from_pdf(pdf_file, debug=debug)

        json_path = Path(str(pdf_file).replace(
            "pdfs/", "results/")).with_suffix('.json')
        json_path.parent.mkdir(parents=True, exist_ok=True)
        with open(json_path, 'w') as f:
            json.dump(result, f, indent=2)

        print(f"Saved to {json_path}")
        print(
            f"  - Extracted {result.get('total_questions', 0)} questions")


def main():
    """Main entry point."""
    import sys
    pdf_directory = "./pdfs"
    debug = "--debug" in sys.argv

    print("Starting PDF quiz extraction...")
    if debug:
        print("Debug mode enabled\n")

    process_pdf_directory(pdf_directory, debug=debug)
    print("Quiz extraction complete.")


if __name__ == "__main__":
    main()
