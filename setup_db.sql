-- MySQL setup script for TCS Financial Forecasting Agent
-- Run this to create the database

CREATE DATABASE IF NOT EXISTS tcs_forecast CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE tcs_forecast;

-- The application will create the tables automatically via SQLAlchemy
-- But you can also create them manually if needed:

CREATE TABLE IF NOT EXISTS forecast_requests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    request_text TEXT NOT NULL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(50) DEFAULT 'processing',
    response_json JSON,
    error_message TEXT,
    processing_time_seconds INT,
    INDEX idx_timestamp (timestamp),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
