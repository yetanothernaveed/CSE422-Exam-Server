-- Executed only when the exam database does not already exist.
-- __DB_NAME__ is replaced by createAndPopulate.py after validation.

CREATE DATABASE IF NOT EXISTS __DB_NAME__
    DEFAULT CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE __DB_NAME__;

-- Populated from the CSV roster given at server startup after this script runs.
CREATE TABLE students (
    id   VARCHAR(15) PRIMARY KEY,
    name TEXT NOT NULL
);

-- Per-PC attendance history used for restart/override approval on `jmx start`.
CREATE TABLE sessions (
    hostname   VARCHAR(255) NOT NULL,
    student_id VARCHAR(15)  NOT NULL,
    time       TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (hostname, student_id),
    FOREIGN KEY (student_id) REFERENCES students(id)
);

-- Submission audit trail. Deliberately has no score/verdict columns:
-- CSE422L submissions are stored but never graded.
CREATE TABLE submissions (
    id          BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    student_id  VARCHAR(15)  NOT NULL,
    pc_id       VARCHAR(255) NOT NULL,
    question_id VARCHAR(64)  NOT NULL,
    time        TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id),
    INDEX idx_submissions_student_question (student_id, question_id)
);

-- Which question set was assigned to each remote PC (keyed by its TCP IP).
CREATE TABLE host_sets (
    client_ip VARCHAR(45) PRIMARY KEY,
    hostname  VARCHAR(255) NOT NULL,
    set_name  VARCHAR(64)  NOT NULL,
    time      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
