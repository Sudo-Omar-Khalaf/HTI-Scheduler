#!/usr/bin/env python3
"""
Extract Course Groups and Sessions from the timetable Excel file.

Focus:
- Course code (e.g., "EEC 101")
- Group numbers (e.g., "07", "08")
- Days per course+group and interval index (1..8) per day
- Span (how many intervals the session occupies) using merged-cell width (when available)
- Room codes like C505, C504, etc.

Primary approach: pandas-based header detection (robust for this sheet)
Fallback: openpyxl with merged-cell span estimation
Also provides a CLI to query a course and optionally a group and render a 5x8 table.
"""
from __future__ import annotations

import re
import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Set

ARABIC_DAYS = {
    "السبت": "saturday",
    "الأحد": "sunday",
    "الاحد": "sunday",
    "الإثنين": "monday",
    "الاثنين": "monday",
    "الثلاثاء": "tuesday",
    "الأربعاء": "wednesday",
    "الاربعاء": "wednesday",
    "الخميس": "thursday",
    "الجمعة": "friday",
}

DAY_ORDER = [
    "saturday",
    "sunday",
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
]

# Regex helpers
COURSE_BASE_RE = re.compile(r"\b([A-Za-z]{2,6})\s*(\d{3})")  # letters + 3 digits (course number)
ROOM_RE = re.compile(r"\b[CA]\d{3}\b")  # C510, C405, A101 etc.


def normalize_course_code(letters: str, digits3: str) -> str:
    return f"{letters.upper()} {digits3}"


def parse_code_groups(text: str) -> Optional[Tuple[str, List[str]]]:
    """Extract (course_code, [groups]) from text.
    Handles formats like:
    - "EEC 10107,08" => ("EEC 101", ["07","08"])  (appended group + comma groups)
    - "EEC101 07, 08" => ("EEC 101", ["07","08"])  (space between letters and number)
    - "EEC 10103" => ("EEC 101", ["03"]) (single group)
    - "EEC 101" alone => returns ("EEC 101", [])
    """
    if not text:
        return None
    s = str(text)
    m = COURSE_BASE_RE.search(s)
    if not m:
        return None
    letters, digits3 = m.group(1), m.group(2)
    base_code = normalize_course_code(letters, digits3)

    remainder = s[m.end():]
    # Extract all two-digit tokens immediately following or anywhere in remainder
    groups = re.findall(r"\b(\d{2})\b", remainder)

    # Deduplicate while preserving order
    seen = set()
    uniq_groups: List[str] = []
    for g in groups:
        if g not in seen:
            seen.add(g)
            uniq_groups.append(g)

    return base_code, uniq_groups


def extract_rooms(text: str) -> List[str]:
    if not text:
        return []
    return ROOM_RE.findall(text)


def find_workbook() -> Path:
    candidates = []
    for pat in ('*.xlsx', '*.xlsm'):
        candidates.extend(Path('.').glob(pat))
    # Prefer Arabic-named files
    candidates = sorted(candidates, key=lambda p: (0 if any('\u0600' <= ch <= '\u06FF' for ch in p.name) else 1, p.name))
    if not candidates:
        # Try legacy .xls (pandas can often read)
        candidates = list(Path('.').glob('*.xls'))
    if not candidates:
        raise FileNotFoundError("No Excel files found in current directory")
    return candidates[0]


# ---------- pandas-based extractor ----------

def try_read_with_pandas(path: Path) -> Optional[Dict[str, Any]]:
    try:
        import pandas as pd
    except Exception:
        return None
    try:
        xl = pd.ExcelFile(path)
        sheets = {}
        for s in xl.sheet_names:
            try:
                df = pd.read_excel(path, sheet_name=s, header=None, dtype=str)
            except Exception:
                df = pd.read_excel(path, sheet_name=s, header=None)
                df = df.astype(str)
            sheets[s] = df
        return {"sheets": sheets}
    except Exception:
        return None


def detect_headers_pandas(df) -> Tuple[Optional[int], Optional[int], List[int]]:
    import pandas as pd
    grid = df.fillna('')
    n_rows, n_cols = grid.shape
    # Header row where many entries among '1'..'8' appear
    header_row = None
    slot_cols: List[int] = []
    labels = {str(i) for i in range(1, 9)}
    for r in range(min(n_rows, 40)):
        cols_by_label: Dict[str, int] = {}
        for c in range(n_cols):
            s = str(grid.iat[r, c]).strip()
            if s in labels and s not in cols_by_label:
                cols_by_label[s] = c
        if len(cols_by_label) >= 6:
            header_row = r
            slot_cols = [cols_by_label.get(str(i)) for i in range(1, 9)]
            # Fill missing sequentially
            for i in range(1, 8):
                if slot_cols[i] is None and slot_cols[i - 1] is not None:
                    slot_cols[i] = slot_cols[i - 1] + 1
            break
    if header_row is None:
        return None, None, []

    # Day column: column where Arabic day names appear in rows below
    day_col = None
    for c in range(min(n_cols, 6)):
        count = 0
        for r in range(header_row + 1, min(n_rows, header_row + 100)):
            s = str(grid.iat[r, c]).strip()
            if s in ARABIC_DAYS:
                count += 1
        if count >= 3:
            day_col = c
            break

    return header_row, day_col, slot_cols


def extract_with_pandas_and_openpyxl_spans(sheets: Dict[str, Any], excel_path: Path) -> Dict[str, Dict[str, Any]]:
    """Extract using pandas for content detection and openpyxl for accurate span detection"""
    result: Dict[str, Dict[str, Any]] = {}
    import pandas as pd
    
    # Load with openpyxl to get merged cell information
    try:
        from openpyxl import load_workbook
        wb = load_workbook(excel_path, data_only=True)
        ws = wb[wb.sheetnames[0]]
        
        # Create a mapping of (row, col) -> span for merged cells
        span_map: Dict[Tuple[int, int], int] = {}
        merged_ranges = list(ws.merged_cells.ranges)
        print(f"Found {len(merged_ranges)} merged cell ranges")
        
        for rng in merged_ranges:
            span = rng.max_col - rng.min_col + 1
            # Map every cell in the merged range to the span length
            for row in range(rng.min_row, rng.max_row + 1):
                for col in range(rng.min_col, rng.max_col + 1):
                    span_map[(row, col)] = span
        
        print(f"Created span map with {len(span_map)} entries")
        
    except ImportError:
        # Fallback if openpyxl not available
        span_map = {}
        print("openpyxl not available, using fallback")

    for name, df in sheets.items():
        grid = df.fillna('').astype(str)
        hr, dc, slot_cols = detect_headers_pandas(grid)
        if hr is None or dc is None or not any(slot_cols):
            continue
            
        # Collect ALL day rows throughout the entire sheet
        days: List[Tuple[int, str, str]] = []
        seen = set()
        for r in range(hr + 1, grid.shape[0]):  # Scan entire sheet (0-indexed)
            raw = grid.iat[r, dc].strip()
            if raw in ARABIC_DAYS:
                norm = ARABIC_DAYS[raw]
                days.append((r, raw, norm))
        if not days:
            continue

        # Build day blocks
        blocks: List[Tuple[int, int, str]] = []
        for i, (r, raw, norm) in enumerate(days):
            start = r
            end = days[i + 1][0] - 1 if i + 1 < len(days) else min(grid.shape[0] - 1, r + 20)
            blocks.append((start, end, norm))

        # Extract per day/slot: scan the block for each slot column
        processed_cells: Set[Tuple[int, int]] = set()
        
        for (row_start, row_end, norm_day) in blocks:
            for slot_idx, c in enumerate(slot_cols, start=1):
                if c is None:
                    continue
                for r in range(row_start, row_end + 1):
                    # Skip if this cell was already processed as part of a span
                    if (r, c) in processed_cells:
                        continue
                        
                    val = grid.iat[r, c].strip()
                    if not val:
                        continue
                    
                    # Primary: Use openpyxl merged cells for accurate span detection
                    excel_row = r + 1  # pandas is 0-indexed, Excel is 1-indexed
                    excel_col = c + 1  # pandas is 0-indexed, Excel is 1-indexed
                    span = span_map.get((excel_row, excel_col), 1)
                    
                    # Secondary: If no merged cell found, check if this cell is part of an adjacent merged cell
                    if span == 1:
                        # Check if any of the adjacent cells (within the same row) are merged
                        # and include this cell in their range
                        for check_col in range(max(1, excel_col - 4), min(excel_col + 5, len(slot_cols) + 2)):
                            potential_span = span_map.get((excel_row, check_col), 1)
                            if potential_span > 1:
                                # Check if our current cell falls within this merged range
                                if check_col <= excel_col < check_col + potential_span:
                                    # Our cell is part of this merged range, but we need to adjust
                                    # the span to start from our position
                                    span = potential_span - (excel_col - check_col)
                                    break
                    
                    # Tertiary: If still no span found, use consecutive course code detection
                    if span == 1:
                        val_parsed = parse_code_groups(val)
                        if val_parsed:
                            current_code, _ = val_parsed
                            # Check consecutive columns for identical course codes
                            for next_slot_idx in range(slot_idx + 1, len(slot_cols) + 1):
                                next_c = slot_cols[next_slot_idx - 1] if next_slot_idx <= len(slot_cols) else None
                                if next_c is None:
                                    break
                                
                                try:
                                    next_val = grid.iat[r, next_c].strip()
                                    if next_val:
                                        next_parsed = parse_code_groups(next_val)
                                        if next_parsed:
                                            next_code, _ = next_parsed
                                            if next_code == current_code:
                                                span += 1
                                            else:
                                                break
                                        else:
                                            break
                                    else:
                                        # Empty slot - check if course continues after it
                                        break
                                except (IndexError, KeyError):
                                    break
                    
                    # Mark all cells in this span as processed
                    for span_offset in range(span):
                        span_col_idx = slot_idx + span_offset - 1
                        if span_col_idx < len(slot_cols):
                            span_c = slot_cols[span_col_idx]
                            if span_c is not None:
                                processed_cells.add((r, span_c))
                    
                    # Split by newline to separate multiple entries
                    parts = re.split(r"\r?\n", val)
                    pieces = [p.strip() for p in parts if p and p.strip()]
                    if not pieces:
                        pieces = [val]
                    for piece in pieces:
                        parsed = parse_code_groups(piece)
                        if not parsed:
                            continue
                        code, groups = parsed
                        rooms = extract_rooms(piece)
                        room = rooms[0] if rooms else None
                        if not groups:
                            groups = ["?"]
                        for g in groups:
                            result.setdefault(code, {})
                            arr = result[code].setdefault(g, [])
                            arr.append({
                                "day": norm_day,
                                "slot": slot_idx,
                                "span": span,
                                "room": room,
                                "raw": piece,
                            })
    return result


def extract_with_pandas(sheets: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    result: Dict[str, Dict[str, Any]] = {}
    import pandas as pd

    for name, df in sheets.items():
        grid = df.fillna('').astype(str)
        hr, dc, slot_cols = detect_headers_pandas(grid)
        if hr is None or dc is None or not any(slot_cols):
            continue
        # Collect ALL day rows throughout the entire sheet
        days: List[Tuple[int, str, str]] = []
        seen = set()
        for r in range(hr + 1, grid.shape[0]):  # Scan entire sheet (0-indexed)
            raw = grid.iat[r, dc].strip()
            if raw in ARABIC_DAYS:
                norm = ARABIC_DAYS[raw]
                days.append((r, raw, norm))
                # No limit - process all day labels found
        if not days:
            continue

        # Build day blocks
        blocks: List[Tuple[int, int, str]] = []
        for i, (r, raw, norm) in enumerate(days):
            start = r
            end = days[i + 1][0] - 1 if i + 1 < len(days) else min(grid.shape[0] - 1, r + 20)
            blocks.append((start, end, norm))

        # Extract per day/slot: scan the block for each slot column
        # Use a set to track processed cells to avoid duplicates when spans > 1
        processed_cells: Set[Tuple[int, int]] = set()
        
        for (row_start, row_end, norm_day) in blocks:
            for slot_idx, c in enumerate(slot_cols, start=1):
                if c is None:
                    continue
                for r in range(row_start, row_end + 1):
                    # Skip if this cell was already processed as part of a span
                    if (r, c) in processed_cells:
                        continue
                        
                    val = grid.iat[r, c].strip()
                    if not val:
                        continue
                    
                    # Calculate span by checking for consecutive identical course codes
                    # Based on analysis, multi-span courses appear as identical course codes in consecutive columns
                    val_parsed = parse_code_groups(val)
                    span = 1
                    
                    if val_parsed:
                        current_code, _ = val_parsed
                        # Check consecutive columns for identical course codes
                        for next_slot_idx in range(slot_idx + 1, len(slot_cols) + 1):
                            next_c = slot_cols[next_slot_idx - 1] if next_slot_idx <= len(slot_cols) else None
                            if next_c is None:
                                break
                            try:
                                next_val = grid.iat[r, next_c].strip()
                                if next_val:
                                    next_parsed = parse_code_groups(next_val)
                                    if next_parsed:
                                        next_code, _ = next_parsed
                                        # If the course code matches, extend the span
                                        if next_code == current_code:
                                            span += 1
                                            processed_cells.add((r, next_c))
                                        else:
                                            # Different course code, span ends
                                            break
                                    else:
                                        # Next slot has content but no course code, span ends
                                        break
                                else:
                                    # Empty slot - check if followed by same course code
                                    # Look ahead one more slot to see if course continues
                                    if next_slot_idx < len(slot_cols):
                                        look_ahead_c = slot_cols[next_slot_idx] if next_slot_idx < len(slot_cols) else None
                                        if look_ahead_c is not None:
                                            try:
                                                look_ahead_val = grid.iat[r, look_ahead_c].strip()
                                                if look_ahead_val:
                                                    look_ahead_parsed = parse_code_groups(look_ahead_val)
                                                    if look_ahead_parsed:
                                                        look_ahead_code, _ = look_ahead_parsed
                                                        if look_ahead_code == current_code:
                                                            # Same course continues after empty slot, include both
                                                            span += 2
                                                            processed_cells.add((r, next_c))
                                                            processed_cells.add((r, look_ahead_c))
                                                            # Continue checking from the position after look_ahead
                                                            continue
                                            except (IndexError, KeyError):
                                                pass
                                    # No matching course found ahead, span ends
                                    break
                            except (IndexError, KeyError):
                                break
                    
                    # Mark the starting cell as processed
                    processed_cells.add((r, c))
                    
                    # Split by newline to separate multiple entries
                    parts = re.split(r"\r?\n", val)
                    pieces = [p.strip() for p in parts if p and p.strip()]
                    if not pieces:
                        pieces = [val]
                    for piece in pieces:
                        parsed = parse_code_groups(piece)
                        if not parsed:
                            continue
                        code, groups = parsed
                        rooms = extract_rooms(piece)
                        room = rooms[0] if rooms else None
                        if not groups:
                            groups = ["?"]
                        for g in groups:
                            result.setdefault(code, {})
                            arr = result[code].setdefault(g, [])
                            arr.append({
                                "day": norm_day,
                                "slot": slot_idx,
                                "span": span,
                                "room": room,
                                "raw": piece,
                            })
    return result


# ---------- openpyxl fallback extractor (with merged spans) ----------


def load_sheet_openpyxl(path: Path):
    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True)
    ws = wb[wb.sheetnames[0]]
    return wb, ws


def detect_grid_openpyxl(ws) -> Tuple[int, List[int]]:
    maxr, maxc = ws.max_row, ws.max_column
    header_row = None
    slot_cols: List[int] = []
    labels = {str(i) for i in range(1, 9)}
    for r in range(1, min(maxr, 40) + 1):
        cols_by_label: Dict[str, int] = {}
        for c in range(1, maxc + 1):
            v = ws.cell(row=r, column=c).value
            if v is None:
                continue
            s = str(v).strip()
            if s in labels and s not in cols_by_label:
                cols_by_label[s] = c
        if len(cols_by_label) >= 6:
            header_row = r
            slot_cols = [cols_by_label.get(str(i)) for i in range(1, 9)]
            for i in range(1, 8):
                if slot_cols[i] is None and slot_cols[i - 1] is not None:
                    slot_cols[i] = slot_cols[i - 1] + 1
            break
    if header_row is None:
        raise RuntimeError("Could not detect slot header row with labels 1..8")
    return header_row, slot_cols


def detect_day_rows_openpyxl(ws, header_row: int) -> List[Tuple[int, str]]:
    maxr = ws.max_row
    days: List[Tuple[int, str]] = []
    for r in range(header_row + 1, maxr + 1):  # Scan entire sheet
        label = None
        for c in range(1, 7):
            v = ws.cell(row=r, column=c).value
            if v is None:
                continue
            s = str(v).strip()
            if s in ARABIC_DAYS:
                label = s
                break
        if label:
            days.append((r, label))
            # No limit - process all day labels found
    return days


def merged_range_for(ws, row: int, col: int):
    for rng in ws.merged_cells.ranges:
        if rng.min_row <= row <= rng.max_row and rng.min_col <= col <= rng.max_col:
            return rng
    return None


def iter_block_entries(ws, row_start: int, row_end: int, col: int):
    seen: Set[Tuple[int, int]] = set()
    for r in range(row_start, row_end + 1):
        rng = merged_range_for(ws, r, col)
        if rng:
            ar, ac = rng.min_row, rng.min_col
            if ac != col or not (row_start <= ar <= row_end):
                continue
            if (ar, ac) in seen:
                continue
            seen.add((ar, ac))
            text = ws.cell(row=ar, column=ac).value
            if text is None or str(text).strip() == "":
                continue
            yield ar, ac, str(text), (rng.max_col - rng.min_col + 1)
        else:
            v = ws.cell(row=r, column=col).value
            if v is None or str(v).strip() == "":
                continue
            if (r, col) in seen:
                continue
            seen.add((r, col))
            yield r, col, str(v), 1


def extract_with_openpyxl(path: Path) -> Dict[str, Dict[str, Any]]:
    wb, ws = load_sheet_openpyxl(path)
    header_row, slot_cols = detect_grid_openpyxl(ws)
    day_rows = detect_day_rows_openpyxl(ws, header_row)

    # Build day blocks
    blocks: List[Tuple[int, int, str]] = []
    for i, (r, label) in enumerate(day_rows):
        start = r
        end = day_rows[i + 1][0] - 1 if i + 1 < len(day_rows) else min(ws.max_row, r + 20)
        blocks.append((start, end, label))

    result: Dict[str, Dict[str, Any]] = {}
    for (row_start, row_end, raw_day) in blocks:
        day_norm = ARABIC_DAYS.get(raw_day, raw_day)
        for slot_idx, col in enumerate(slot_cols, start=1):
            if col is None:
                continue
            for ar, ac, text, span in iter_block_entries(ws, row_start, row_end, col):
                pieces = [p.strip() for p in re.split(r"\r?\n", text) if p and p.strip()]
                if not pieces:
                    pieces = [text]
                for piece in pieces:
                    parsed = parse_code_groups(piece)
                    if not parsed:
                        continue
                    code, groups = parsed
                    rooms = extract_rooms(piece)
                    room = rooms[0] if rooms else None
                    if not groups:
                        groups = ["?"]
                    for g in groups:
                        result.setdefault(code, {})
                        arr = result[code].setdefault(g, [])
                        arr.append({
                            "day": day_norm,
                            "slot": slot_idx,
                            "span": span,
                            "room": room,
                            "raw": piece,
                        })
    return result


# ---------- utilities ----------

@dataclass
class SessionSlot:
    day: str
    slot: int
    span: int
    room: Optional[str] = None
    raw: Optional[str] = None


def to_json_file(data: Dict[str, Any], path: Path) -> None:
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def print_summary(result: Dict[str, Dict[str, Any]], focus_codes: Optional[List[str]] = None):
    codes = sorted(result.keys())
    for code in codes:
        if focus_codes and code not in focus_codes:
            continue
        print(f"\n=== {code} ===")
        groups = result[code]
        for g in sorted(groups.keys()):
            print(f"  Group {g}:")
            for s in sorted(groups[g], key=lambda x: (x['day'], x['slot'])):
                room_txt = f" room={s['room']}" if s.get('room') else ""
                print(f"    - {s['day']:<9} slot {s['slot']} span {s.get('span',1)}{room_txt} | raw: {s['raw']}")


def render_table(result: Dict[str, Dict[str, Any]], course_code: str, group: Optional[str] = None, days_to_use: Optional[List[str]] = None) -> None:
    # Determine days order
    if days_to_use is None:
        # Collect any days present for the course
        days_present: Set[str] = set()
        for g, sessions in result.get(course_code, {}).items():
            if group and g != group:
                continue
            for s in sessions:
                days_present.add(s['day'])
        ordered = [d for d in DAY_ORDER if d in days_present]
        days = ordered[:5] if ordered else DAY_ORDER[:5]
    else:
        days = days_to_use

    # Initialize 5x8 grid
    grid = {day: ["" for _ in range(8)] for day in days}
    counts = {day: 0 for day in days}

    for g, sessions in result.get(course_code, {}).items():
        if group and g != group:
            continue
        for s in sessions:
            day = s['day']
            if day not in grid:
                continue
            slot = int(s['slot'])
            span = int(s.get('span', 1))
            label = f"{course_code} G{g}"
            if s.get('room'):
                label += f" ({s['room']})"
            # Place label at the starting slot, mark continuations with '…'
            if 1 <= slot <= 8:
                grid[day][slot - 1] = label
                counts[day] += 1
                for k in range(1, span):
                    idx = slot - 1 + k
                    if 0 <= idx < 8:
                        grid[day][idx] = "…"

    # Print table
    header = [" "] + [str(i) for i in range(1, 9)]
    print(" | ".join(h.center(14) for h in header))
    print("-" * (len(header) * 17))
    for day in days:
        row = [day.capitalize().ljust(14)] + [cell[:14].ljust(14) for cell in grid[day]]
        print(" | ".join(row))
    print("\nIntervals per day:")
    for day in days:
        print(f"- {day.capitalize()}: {counts[day]}")


# ---------- main ----------

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Extract course groups and render 5x8 table for a course/group.")
    parser.add_argument("--course", "-c", help="Course code like 'EEC 101' or 'EEC101'")
    parser.add_argument("--group", "-g", help="Two-digit group code like '07'", default=None)
    args = parser.parse_args()

    try:
        path = find_workbook()
    except FileNotFoundError as e:
        print(str(e))
        return

    # Try hybrid pandas+openpyxl approach first for accurate span detection
    pandas_data = try_read_with_pandas(path)
    result: Dict[str, Dict[str, Any]] = {}
    if pandas_data:
        try:
            result = extract_with_pandas_and_openpyxl_spans(pandas_data['sheets'], path)
        except Exception as e:
            print(f"Hybrid approach failed: {e}, falling back to pandas only")
            result = extract_with_pandas(pandas_data['sheets'])

    # If empty, try openpyxl fallback (to capture merged spans)
    if not result:
        try:
            result = extract_with_openpyxl(path)
        except Exception as e:
            print(f"openpyxl fallback failed: {e}")

    # Save JSON index always
    json_path = Path('course_groups_index.json')
    to_json_file(result, json_path)
    print(f"Saved: {json_path}")

    if not args.course:
        # Print short summary if no specific query
        print_summary(result)
        return

    # Normalize course input to base form (e.g., EEC101 => EEC 101)
    m = re.match(r"^([A-Za-z]{2,6})\s*(\d{3})$", args.course)
    if not m:
        print("Invalid --course format. Use like 'EEC101' or 'EEC 101'.")
        return
    course_code = normalize_course_code(m.group(1), m.group(2))

    if course_code not in result:
        print(f"Course not found: {course_code}")
        return

    if args.group and args.group not in result[course_code]:
        print(f"Group '{args.group}' not found for {course_code}. Available: {sorted(result[course_code].keys())}")
        return

    # Render 5x8 table for this course (and optional group)
    render_table(result, course_code, group=args.group)


if __name__ == '__main__':
    main()
