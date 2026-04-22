CREATE TABLE IF NOT EXISTS durable_memories (
    memory_id CHAR(36) PRIMARY KEY,
    logical_hash CHAR(64) NOT NULL UNIQUE,

    assistant_id VARCHAR(64) NOT NULL,
    user_id VARCHAR(64) NOT NULL,
    owner VARCHAR(16) NOT NULL,
    source_turn_id VARCHAR(128) NOT NULL,

    type VARCHAR(64) NOT NULL,
    categorie VARCHAR(64) NOT NULL,
    valeur VARCHAR(255) NOT NULL,
    polarity VARCHAR(32) NOT NULL,
    conflict_subject VARCHAR(128) NOT NULL DEFAULT '',
    texte_source TEXT,

    importance DECIMAL(4,3) NOT NULL,
    niveau_relation INT NOT NULL CHECK (niveau_relation >= 0 AND niveau_relation <= 10),
    confidence_score DECIMAL(4,3) NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    superseded_by CHAR(36) NULL,

    created_at DATETIME NOT NULL,
    memory_version INT NOT NULL,

    CHECK (importance >= 0.000 AND importance <= 1.000),
    CHECK (confidence_score >= 0.000 AND confidence_score <= 1.000)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX idx_user ON durable_memories(user_id);
CREATE INDEX idx_conflict_lookup
ON durable_memories(assistant_id, user_id, owner, type, categorie, is_active);
CREATE INDEX idx_memory_retrieval
ON durable_memories(assistant_id, user_id, owner, type, categorie, is_active);
CREATE INDEX idx_memory_hash ON durable_memories(logical_hash);
CREATE INDEX idx_memory_conflict_subject
ON durable_memories(assistant_id, user_id, owner, type, categorie, conflict_subject, is_active);

