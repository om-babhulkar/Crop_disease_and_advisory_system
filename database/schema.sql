-- MySQL 8 schema (optional: the app also creates these tables automatically via SQLAlchemy).
CREATE DATABASE IF NOT EXISTS plant_advisory CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE plant_advisory;

CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(50) NOT NULL UNIQUE,
  email VARCHAR(120) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  is_admin TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS farmer_profiles (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL UNIQUE,
  full_name VARCHAR(120) NOT NULL,
  state VARCHAR(60) NOT NULL DEFAULT 'Maharashtra',
  district VARCHAR(80), taluka VARCHAR(80), village VARCHAR(80), farm_location VARCHAR(255),
  preferred_language VARCHAR(20) NOT NULL DEFAULT 'English',
  updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS agricultural_information (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL UNIQUE,
  farm_size DOUBLE, farm_size_unit VARCHAR(10), soil_type VARCHAR(80), irrigation_method VARCHAR(80),
  water_availability VARCHAR(80), watering_frequency VARCHAR(120), fertilizers_used TEXT,
  pesticides_used TEXT, previous_crops TEXT, sowing_date DATE, growth_stage VARCHAR(80), recent_weather TEXT,
  updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS crop_types (
  id INT AUTO_INCREMENT PRIMARY KEY,
  `key` VARCHAR(30) NOT NULL UNIQUE, name VARCHAR(60) NOT NULL, description VARCHAR(255),
  image VARCHAR(120), active TINYINT(1) NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS disease_detections (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL, crop_id INT NOT NULL, image_path VARCHAR(255) NOT NULL,
  predicted_disease VARCHAR(160) NOT NULL, top_class VARCHAR(160), confidence DOUBLE NOT NULL,
  is_uncertain TINYINT(1) NOT NULL DEFAULT 0, model_name VARCHAR(160) NOT NULL, model_version VARCHAR(60),
  risk_level VARCHAR(10) NOT NULL, risk_reasons TEXT, probabilities_json TEXT,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_det_user (user_id), INDEX ix_det_crop (crop_id), INDEX ix_det_created (created_at),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (crop_id) REFERENCES crop_types(id)
);
CREATE TABLE IF NOT EXISTS advisory_reports (
  id INT AUTO_INCREMENT PRIMARY KEY,
  detection_id INT NOT NULL UNIQUE, content MEDIUMTEXT NOT NULL, llm_model VARCHAR(80) NOT NULL,
  sources_json TEXT, created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (detection_id) REFERENCES disease_detections(id) ON DELETE CASCADE
);
INSERT IGNORE INTO crop_types (`key`, name, description, image) VALUES
 ('cotton','Cotton','Detect leaf diseases in cotton and get an advisory.','cotton.svg'),
 ('soybean','Soybean','Detect leaf diseases in soybean and get an advisory.','soybean.svg');
