# HTI Scheduler 📚

**An intelligent full-stack scheduling system for Arabic university timetables**

A sophisticated MVP application that uploads Arabic Excel timetables, processes student course requests with preferences, and generates conflict-free schedule suggestions as visual 5×8 grids with Excel/CSV export capabilities.

## 🌟 Features

### 📊 Advanced Excel Parser
- **Multi-table support**: Processes all 8 timetable sections automatically
- **Smart span detection**: Identifies multi-slot courses (lectures spanning 2-5 time periods)
- **Arabic language support**: Handles RTL text and Arabic day names
- **Robust extraction**: 325% improvement in course detection (8→34 courses, 36→127 groups)

### 🎯 Intelligent Scheduling Engine
- **Conflict-free generation**: Advanced backtracking algorithm with constraint satisfaction
- **Credit optimization**: Respects student credit hour limits and preferences
- **Group preferences**: Allows students to specify preferred course groups
- **Multiple candidates**: Generates 50 ranked schedule alternatives

### 🎨 Modern Frontend
- **React + Vite**: Fast development and optimized builds
- **Tailwind CSS**: Modern, responsive Arabic RTL design
- **Interactive grid**: Visual 5×8 schedule display with Arabic day names
- **Real-time updates**: Live progress indicators and error handling

### 📤 Export Capabilities
- **Excel export**: XLSX files with proper merged cells for multi-span courses
- **CSV export**: Structured data for external processing
- **Visual formatting**: Maintains schedule layout and room information

## 🚀 Quick Start

### Backend Setup
```bash
# Clone and setup virtual environment
git clone <repository-url>
cd HTI-Scheduler
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Start the API server
uvicorn app.main:app --reload --port 8000
```

### Frontend Setup
```bash
# Setup frontend (in a new terminal)
cd frontend
npm install
npm run dev

# Access the application
# Open http://localhost:3000
```

## 📋 API Reference

### Core Endpoints
- **POST** `/api/upload` - Upload Excel timetable (multipart/form-data)
- **POST** `/api/generate` - Generate schedules from course selection
- **POST** `/api/schedule/export/xlsx` - Export schedule as Excel
- **POST** `/api/schedule/export/csv` - Export schedule as CSV

### Request/Response Examples
```json
// Upload Response
{
  "courses": [
    {
      "code": "EEC 101",
      "groups": {
        "01": [
          {
            "day": "sunday",
            "slot": 3,
            "span": 2,
            "room": "C405",
            "raw": "EEC 10103    C405"
          }
        ]
      }
    }
  ]
}

// Generate Request
{
  "request": {
    "desired_courses": ["EEC 101", "EEC 102"],
    "min_credits": 12,
    "max_credits": 18,
    "group_preferences": {
      "EEC 101": ["01", "02"]
    }
  },
  "course_groups": [...] // From upload response
}
```

## 🏗️ Architecture

```
HTI-Scheduler/
├── app/                    # FastAPI Backend
│   ├── models.py          # Pydantic data models
│   ├── parser.py          # Excel parsing logic
│   ├── scheduler.py       # Scheduling algorithms
│   ├── exporter.py        # Export functionality
│   ├── api.py            # API route handlers
│   └── main.py           # FastAPI application
├── frontend/              # React Frontend
│   ├── src/
│   │   ├── App.jsx       # Main application
│   │   └── styles.css    # Tailwind + RTL styles
│   └── package.json
├── tests/                 # Comprehensive test suite
│   ├── test_parser.py
│   ├── test_scheduler.py
│   └── test_exporter.py
└── extract_course_groups.py  # CLI parser tool
```

## 🧪 Testing

```bash
# Run all tests
pytest tests/ -v

# Run specific test categories
pytest tests/test_parser.py -v     # Parser tests
pytest tests/test_scheduler.py -v  # Scheduling tests
pytest tests/test_exporter.py -v   # Export tests
```

## 🔧 Development Tools

### CLI Parser
```bash
# Extract and analyze timetable data
python extract_course_groups.py --course "EEC 101" --group "01"

# Generate course index
python extract_course_groups.py  # Creates course_groups_index.json
```

### VS Code Tasks
- **Run API**: `Ctrl+Shift+P` → "Tasks: Run Task" → "Run API"
- Automatic reload on file changes
- Integrated debugging support

## 🌍 Localization

- **Arabic RTL support**: Complete right-to-left layout
- **Bilingual interface**: Arabic day names with English system interface
- **Unicode handling**: Proper Arabic text rendering and processing

## 📈 Performance Improvements

- **325% increase** in course extraction efficiency
- **Multi-span detection**: Now correctly identifies 2-5 slot courses
- **Optimized scheduling**: Generates 50 candidates in seconds
- **Memory efficient**: Handles large timetable files (400+ rows)

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- Built for Higher Technological Institute (HTI) scheduling needs
- Supports Arabic academic calendar and course structure
- Designed for electrical engineering department workflows

Tests: pytest -q
