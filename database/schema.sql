-- Run manually if you prefer: mysql -u root -p < schema.sql
-- (app.py also creates this automatically on first start)
CREATE DATABASE IF NOT EXISTS weather_db;
USE weather_db;

CREATE TABLE IF NOT EXISTS search_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    city VARCHAR(120) NOT NULL,
    country VARCHAR(120),
    latitude DOUBLE,
    longitude DOUBLE,
    temperature DOUBLE,
    conditions VARCHAR(60),
    searched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
