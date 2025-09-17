from __future__ import annotations

from pathlib import Path
from typing import Dict, List

from .models import CourseGroup, Session, Day

# We will reuse the already developed extractor logic by importing the script dynamically
# to avoid code duplication. If the script is not found, we raise a clear error.


def parse_excel(filepath: str) -> List[CourseGroup]:
    """
    Parse an Arabic timetable Excel grid into CourseGroup objects.

    This leverages the existing extract_course_groups.py to produce a nested dict:
      {course_code: {group_code: [ {day, slot, span, room, raw} ]}}

    Returns a flattened list of CourseGroup Pydantic models.
    """
    # Import the helper at runtime so the FastAPI app can package independently
    import importlib.util
    import sys

    extractor_path = Path(__file__).resolve().parent.parent / "extract_course_groups.py"
    if not extractor_path.exists():
        # Try relative to cwd as well
        extractor_path = Path.cwd() / "extract_course_groups.py"
    if not extractor_path.exists():
        raise FileNotFoundError("extract_course_groups.py was not found next to the app or in CWD")

    mod_name = "extract_course_groups"
    spec = importlib.util.spec_from_file_location(mod_name, str(extractor_path))
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot load extractor module")
    extractor = importlib.util.module_from_spec(spec)
    # Important: register in sys.modules so dataclasses and other lookups can resolve module name
    sys.modules[mod_name] = extractor
    spec.loader.exec_module(extractor)  # type: ignore

    # The extractor module has routines to parse sheets using pandas/openpyxl.
    # We'll call its helpers directly similar to CLI path but using the given file.

    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {filepath}")

    result: Dict[str, Dict[str, List[dict]]] = {}

    pandas_data = extractor.try_read_with_pandas(path)  # type: ignore
    if pandas_data:
        result = extractor.extract_with_pandas(pandas_data['sheets'])  # type: ignore

    if not result:
        try:
            result = extractor.extract_with_openpyxl(path)  # type: ignore
        except Exception:
            result = {}

    # Flatten into CourseGroup models
    cg_list: List[CourseGroup] = []
    for course_code, groups in result.items():
        for group_code, sessions in groups.items():
            sess_models: List[Session] = []
            for s in sessions:
                sess_models.append(Session(
                    day=Day(s['day']),
                    slot=int(s['slot']),
                    span=int(s.get('span', 1)),
                    room=s.get('room'),
                    raw=s.get('raw')
                ))
            cg_list.append(CourseGroup(course_code=course_code, group_code=str(group_code), sessions=sess_models))

    return cg_list
