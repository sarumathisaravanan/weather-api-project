# Weather API Project
A responsive weather forecasting web application developed using Python and Flask. The application integrates the OpenWeatherMap REST API to retrieve and display real-time weather information based on the user's city search.

| Layer | Tech | Role |
|---|---|---|
| Frontend | HTML / CSS / JS | Search UI, current weather, 5-day forecast |
| Backend | Python + Flask | REST API, calls the Open-Meteo weather service |
| MySQL | `search_history` table | Stores each search (city, temperature, conditions) |
| MongoDB | `api_logs` collection | Stores the raw weather API response for each request |

Weather data comes from [Open-Meteo](https://open-meteo.com), which is free and needs **no API key**.

## Project structure

```
weather-api-project/
├── backend/
│   ├── app.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── script.js
└── database/
    ├── schema.sql
    └── mongo_setup.js
```

## Setup

1. Install Python 3.9+, MySQL and MongoDB, and make sure both databases are running.
2. Install dependencies:
   ```
   cd backend
   python -m venv venv
   venv\Scripts\activate        # Windows
   source venv/bin/activate     # macOS / Linux
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and set your MySQL password.
4. Start the server:
   ```
   python app.py
   ```
5. Open http://localhost:5000

The MySQL database and table are created automatically on first start.
If a database is offline, weather search still works; only that storage part is skipped.

## API endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/weather?city=Chennai` | Current weather and 5-day forecast |
| GET | `/api/history` | Last 10 searches (MySQL) |
| DELETE | `/api/history` | Clear search history (MySQL) |
| GET | `/api/logs` | Request log count and recent entries (MongoDB) |
| GET | `/api/health` | Status of API, MySQL and MongoDB |
