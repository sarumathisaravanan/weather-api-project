// Optional: mongosh < mongo_setup.js
// The collection is created automatically on first insert.
use weather_db;
db.createCollection("api_logs");
db.api_logs.createIndex({ created_at: -1 });
