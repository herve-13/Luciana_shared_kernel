CREATE TABLE IF NOT EXISTS gifts_catalog (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    tenant_id VARCHAR(64) NOT NULL DEFAULT 'herve',
    assistant_id VARCHAR(64) NOT NULL DEFAULT 'luciana',
    gift_code CHAR(3) NOT NULL,
    slug VARCHAR(120) NOT NULL,
    title VARCHAR(160) NOT NULL,
    description TEXT NULL,
    price_hearts INT NOT NULL,
    relation_gain_default INT NOT NULL DEFAULT 1,
    gift_image_file VARCHAR(255) NOT NULL,
    assistant_photo_file VARCHAR(255) NULL,
    assistant_video_file VARCHAR(255) NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    sort_order INT NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_gifts_catalog_scope_code (tenant_id, assistant_id, gift_code),
    UNIQUE KEY uq_gifts_catalog_scope_slug (tenant_id, assistant_id, slug),
    KEY idx_gifts_catalog_scope (tenant_id, assistant_id, sort_order, id)
);

CREATE TABLE IF NOT EXISTS gift_wallets (
    user_id VARCHAR(64) PRIMARY KEY,
    hearts_balance INT NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS gift_wallet_transactions (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id VARCHAR(64) NOT NULL,
    tenant_id VARCHAR(64) NOT NULL DEFAULT 'herve',
    tx_type VARCHAR(32) NOT NULL,
    amount_hearts INT NOT NULL,
    balance_before INT NOT NULL,
    balance_after INT NOT NULL,
    reference_type VARCHAR(32) NULL,
    reference_id BIGINT NULL,
    meta_json JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_gwt_user_created (user_id, created_at),
    INDEX idx_gwt_reference (reference_type, reference_id)
);

CREATE TABLE IF NOT EXISTS gift_heart_topups (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id VARCHAR(64) NOT NULL,
    tenant_id VARCHAR(64) NOT NULL DEFAULT 'herve',
    assistant_id VARCHAR(64) NOT NULL DEFAULT 'luciana',
    package_code VARCHAR(64) NOT NULL,
    hearts_credited INT NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'confirmed',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_ght_user_created (user_id, created_at)
);

CREATE TABLE IF NOT EXISTS gifts_heart_packages (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    tenant_id VARCHAR(64) NOT NULL DEFAULT 'herve',
    assistant_id VARCHAR(64) NOT NULL DEFAULT 'luciana',
    package_code VARCHAR(64) NOT NULL,
    label VARCHAR(120) NOT NULL,
    hearts_amount INT NOT NULL,
    relation_gain_bonus INT NOT NULL DEFAULT 0,
    price_amount DECIMAL(10,2) NOT NULL,
    currency VARCHAR(8) NOT NULL DEFAULT 'EUR',
    cover_photo_file VARCHAR(255) NULL,
    cover_video_file VARCHAR(255) NULL,
    package_gift_files_json JSON NULL,
    package_photo_files_json JSON NULL,
    package_video_files_json JSON NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    sort_order INT NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_heart_package_scope_code (tenant_id, assistant_id, package_code),
    KEY idx_gifts_heart_packages_scope (tenant_id, assistant_id, sort_order, id)
);

CREATE TABLE IF NOT EXISTS gift_purchases (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id VARCHAR(64) NOT NULL,
    tenant_id VARCHAR(64) NOT NULL DEFAULT 'herve',
    assistant_id VARCHAR(64) NOT NULL DEFAULT 'luciana',
    gift_id BIGINT NOT NULL,
    quantity INT NOT NULL DEFAULT 1,
    unit_price_hearts INT NOT NULL,
    total_price_hearts INT NOT NULL,
    relation_gain_applied INT NOT NULL DEFAULT 0,
    status VARCHAR(16) NOT NULL DEFAULT 'confirmed',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_gp_user_created (user_id, created_at),
    INDEX idx_gp_character_created (assistant_id, created_at)
);

CREATE TABLE IF NOT EXISTS gift_memory_events (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id VARCHAR(64) NOT NULL,
    tenant_id VARCHAR(64) NOT NULL DEFAULT 'herve',
    assistant_id VARCHAR(64) NOT NULL DEFAULT 'luciana',
    gift_purchase_id BIGINT NOT NULL,
    gift_id BIGINT NOT NULL,
    event_type VARCHAR(32) NOT NULL,
    content_text TEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_gme_user_created (user_id, created_at),
    INDEX idx_gme_character_created (assistant_id, created_at)
);

CREATE TABLE IF NOT EXISTS gift_user_consumed_package_media (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id VARCHAR(64) NOT NULL,
    tenant_id VARCHAR(64) NOT NULL DEFAULT 'herve',
    assistant_id VARCHAR(64) NOT NULL DEFAULT 'luciana',
    media_type VARCHAR(16) NOT NULL,
    media_ref VARCHAR(255) NOT NULL,
    first_package_id BIGINT NULL,
    first_tx_id BIGINT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_user_tenant_assistant_media_ref (user_id, tenant_id, assistant_id, media_type, media_ref),
    INDEX idx_gucpm_user_char_created (user_id, assistant_id, created_at)
);

CREATE TABLE IF NOT EXISTS media_purchases (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id VARCHAR(64) NOT NULL,
    tenant_id VARCHAR(64) NOT NULL DEFAULT 'herve',
    assistant_id VARCHAR(64) NOT NULL DEFAULT 'luciana',
    media_asset_id BIGINT NOT NULL,
    media_kind VARCHAR(16) NOT NULL,
    title VARCHAR(128) NULL,
    file_url VARCHAR(255) NOT NULL,
    hearts_cost INT NOT NULL DEFAULT 0,
    relation_gain_applied INT NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_media_purchase_scope (user_id, tenant_id, assistant_id, media_asset_id),
    KEY idx_media_purchase_user_char_time (user_id, assistant_id, created_at)
);


