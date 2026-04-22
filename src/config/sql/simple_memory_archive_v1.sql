CREATE TABLE IF NOT EXISTS simple_memory_archive (
  memory_id VARCHAR(36) NOT NULL,
  assistant_id VARCHAR(64) NOT NULL,
  user_id VARCHAR(64) NOT NULL,
  text TEXT NOT NULL,
  text_hash VARCHAR(64) NOT NULL,
  bucket VARCHAR(16) NOT NULL,
  subject VARCHAR(16) NOT NULL,
  canonical TINYINT(1) NOT NULL DEFAULT 0,
  source VARCHAR(16) NOT NULL,
  status VARCHAR(16) NOT NULL,
  support_count INT NOT NULL DEFAULT 1,
  contradiction_note TEXT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (memory_id),
  UNIQUE KEY uq_simple_memory_fact (assistant_id, user_id, bucket, subject, text_hash),
  KEY idx_simple_memory_lookup (assistant_id, user_id, bucket, subject, status, canonical),
  KEY idx_simple_memory_source (assistant_id, user_id, source, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

