-- =====================================================================
-- CAPACITY CONNECT - Organizational Learning Management & Competency Mapping
-- MySQL 8.0+ Relational Database Schema (13 Core Tables)
-- =====================================================================

CREATE DATABASE IF NOT EXISTS capacity_connect
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE capacity_connect;

-- 1. users
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('trainee', 'trainer', 'admin') NOT NULL DEFAULT 'trainee',
    employee_id VARCHAR(60) NOT NULL UNIQUE,
    department VARCHAR(100) NOT NULL,
    qualification VARCHAR(160) NOT NULL,
    avatar_path VARCHAR(255) NULL,
    approval_status ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    reset_token VARCHAR(120) NULL,
    reset_token_expires DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_users_role_status (role, approval_status),
    INDEX idx_users_department (department)
) ENGINE=InnoDB;

-- 2. trainees
CREATE TABLE IF NOT EXISTS trainees (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    skills TEXT NULL,
    experience TEXT NULL,
    existing_certifications TEXT NULL,
    bio TEXT NULL,
    learning_goals TEXT NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_trainees_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 3. trainers
CREATE TABLE IF NOT EXISTS trainers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    specialization VARCHAR(160) NOT NULL DEFAULT 'General Technology',
    skills TEXT NULL,
    years_experience INT NOT NULL DEFAULT 0,
    qualifications VARCHAR(255) NULL,
    certifications TEXT NULL,
    achievements TEXT NULL,
    bio TEXT NULL,
    rating_avg DECIMAL(3,2) NOT NULL DEFAULT 0.00,
    availability_status ENUM('available', 'busy') NOT NULL DEFAULT 'available',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_trainers_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_trainers_spec (specialization)
) ENGINE=InnoDB;

-- 4. courses
CREATE TABLE IF NOT EXISTS courses (
    id INT AUTO_INCREMENT PRIMARY KEY,
    trainer_id INT NOT NULL,
    title VARCHAR(180) NOT NULL,
    slug VARCHAR(200) NOT NULL UNIQUE,
    description TEXT NOT NULL,
    category VARCHAR(100) NOT NULL,
    level ENUM('Beginner', 'Intermediate', 'Advanced') NOT NULL DEFAULT 'Intermediate',
    duration_hours INT NOT NULL DEFAULT 10,
    skills_covered VARCHAR(255) NULL,
    schedule_info VARCHAR(200) NULL,
    thumbnail_color VARCHAR(60) NOT NULL DEFAULT 'indigo',
    approval_status ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
    is_published BOOLEAN NOT NULL DEFAULT TRUE,
    passing_score INT NOT NULL DEFAULT 60,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_courses_trainer FOREIGN KEY (trainer_id) REFERENCES trainers(id) ON DELETE CASCADE,
    INDEX idx_courses_category_status (category, approval_status)
) ENGINE=InnoDB;

-- 5. enrollments
CREATE TABLE IF NOT EXISTS enrollments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    trainee_id INT NOT NULL,
    course_id INT NOT NULL,
    status ENUM('requested', 'enrolled', 'completed', 'dropped') NOT NULL DEFAULT 'enrolled',
    progress_percent INT NOT NULL DEFAULT 0,
    completed_materials_json TEXT NULL,
    enrolled_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at DATETIME NULL,
    UNIQUE KEY uq_trainee_course (trainee_id, course_id),
    CONSTRAINT fk_enrollments_trainee FOREIGN KEY (trainee_id) REFERENCES trainees(id) ON DELETE CASCADE,
    CONSTRAINT fk_enrollments_course FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE,
    INDEX idx_enrollments_status (status)
) ENGINE=InnoDB;

-- 6. course_materials
CREATE TABLE IF NOT EXISTS course_materials (
    id INT AUTO_INCREMENT PRIMARY KEY,
    course_id INT NOT NULL,
    title VARCHAR(180) NOT NULL,
    description TEXT NULL,
    material_type ENUM('video', 'pdf', 'presentation', 'link') NOT NULL DEFAULT 'pdf',
    file_path VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255) NULL,
    file_size INT NOT NULL DEFAULT 0,
    duration_minutes INT NOT NULL DEFAULT 15,
    sort_order INT NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_materials_course FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE,
    INDEX idx_materials_course (course_id, sort_order)
) ENGINE=InnoDB;

-- 7. assessments
CREATE TABLE IF NOT EXISTS assessments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    course_id INT NOT NULL,
    trainer_id INT NOT NULL,
    title VARCHAR(180) NOT NULL,
    description TEXT NULL,
    total_marks INT NOT NULL DEFAULT 10,
    duration_minutes INT NOT NULL DEFAULT 15,
    passing_marks INT NOT NULL DEFAULT 6,
    deadline DATETIME NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_assessments_course FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE,
    CONSTRAINT fk_assessments_trainer FOREIGN KEY (trainer_id) REFERENCES trainers(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 8. questions
CREATE TABLE IF NOT EXISTS questions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    assessment_id INT NOT NULL,
    question_text TEXT NOT NULL,
    option_a VARCHAR(255) NOT NULL,
    option_b VARCHAR(255) NOT NULL,
    option_c VARCHAR(255) NOT NULL,
    option_d VARCHAR(255) NOT NULL,
    correct_option ENUM('A', 'B', 'C', 'D') NOT NULL,
    marks INT NOT NULL DEFAULT 1,
    explanation TEXT NULL,
    sort_order INT NOT NULL DEFAULT 0,
    CONSTRAINT fk_questions_assessment FOREIGN KEY (assessment_id) REFERENCES assessments(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 9. assessment_results
CREATE TABLE IF NOT EXISTS assessment_results (
    id INT AUTO_INCREMENT PRIMARY KEY,
    assessment_id INT NOT NULL,
    trainee_id INT NOT NULL,
    score DECIMAL(6,2) NOT NULL DEFAULT 0.00,
    total_marks INT NOT NULL DEFAULT 10,
    percentage DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    passed BOOLEAN NOT NULL DEFAULT FALSE,
    answers_json TEXT NULL,
    time_taken_seconds INT NOT NULL DEFAULT 0,
    submitted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_results_assessment FOREIGN KEY (assessment_id) REFERENCES assessments(id) ON DELETE CASCADE,
    CONSTRAINT fk_results_trainee FOREIGN KEY (trainee_id) REFERENCES trainees(id) ON DELETE CASCADE,
    INDEX idx_results_trainee (trainee_id, assessment_id)
) ENGINE=InnoDB;

-- 10. certificates
CREATE TABLE IF NOT EXISTS certificates (
    id INT AUTO_INCREMENT PRIMARY KEY,
    certificate_code VARCHAR(64) NOT NULL UNIQUE,
    trainee_id INT NOT NULL,
    course_id INT NOT NULL,
    assessment_result_id INT NULL,
    trainee_name_snapshot VARCHAR(120) NOT NULL,
    course_title_snapshot VARCHAR(180) NOT NULL,
    trainer_name_snapshot VARCHAR(120) NOT NULL,
    score_percentage DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    verification_hash VARCHAR(64) NOT NULL,
    issued_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_cert_trainee_course (trainee_id, course_id),
    CONSTRAINT fk_certs_trainee FOREIGN KEY (trainee_id) REFERENCES trainees(id) ON DELETE CASCADE,
    CONSTRAINT fk_certs_course FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE,
    CONSTRAINT fk_certs_result FOREIGN KEY (assessment_result_id) REFERENCES assessment_results(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- 11. feedback
CREATE TABLE IF NOT EXISTS feedback (
    id INT AUTO_INCREMENT PRIMARY KEY,
    course_id INT NOT NULL,
    trainer_id INT NOT NULL,
    trainee_id INT NOT NULL,
    rating INT NOT NULL,
    trainer_rating INT NOT NULL,
    comment TEXT NULL,
    suggestions TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_feedback_course FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE,
    CONSTRAINT fk_feedback_trainer FOREIGN KEY (trainer_id) REFERENCES trainers(id) ON DELETE CASCADE,
    CONSTRAINT fk_feedback_trainee FOREIGN KEY (trainee_id) REFERENCES trainees(id) ON DELETE CASCADE,
    CONSTRAINT chk_feedback_rating CHECK (rating BETWEEN 1 AND 5),
    CONSTRAINT chk_feedback_trainer_rating CHECK (trainer_rating BETWEEN 1 AND 5)
) ENGINE=InnoDB;

-- 12. announcements
CREATE TABLE IF NOT EXISTS announcements (
    id INT AUTO_INCREMENT PRIMARY KEY,
    created_by INT NOT NULL,
    title VARCHAR(180) NOT NULL,
    message TEXT NOT NULL,
    target_role ENUM('all', 'trainee', 'trainer') NOT NULL DEFAULT 'all',
    priority ENUM('normal', 'important', 'urgent') NOT NULL DEFAULT 'normal',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_announcements_user FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 13. notifications
CREATE TABLE IF NOT EXISTS notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(160) NOT NULL,
    message TEXT NOT NULL,
    notif_type VARCHAR(40) NOT NULL DEFAULT 'info',
    link_url VARCHAR(255) NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_notifications_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_notifications_user_read (user_id, is_read)
) ENGINE=InnoDB;
