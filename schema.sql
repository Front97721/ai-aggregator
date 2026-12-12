-- 阿里云 RDS MySQL 8.0；字符集 utf8mb4；引擎 InnoDB。
-- 时间统一用 DATETIME(3)（毫秒精度），存储 UTC，展示时按用户时区转换。
-- 来源：技术规格说明书 5.1 核心表

CREATE TABLE IF NOT EXISTS users (
  id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  phone VARCHAR(20) UNIQUE,
  email VARCHAR(120) UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  status TINYINT NOT NULL DEFAULT 1,   -- 1正常 0禁用
  tier VARCHAR(16) NOT NULL DEFAULT 'free', -- free / pro
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  INDEX idx_users_phone (phone)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS user_quotas (
  id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  capability VARCHAR(40) NOT NULL,
  remaining INT NOT NULL DEFAULT 0,
  reset_at DATETIME(3),
  UNIQUE KEY uk_user_capability (user_id, capability),
  CONSTRAINT fk_quota_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS tasks (
  id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  capability VARCHAR(40) NOT NULL,     -- 对应 48 项能力标识
  model_id VARCHAR(64),                -- 用户指定模型；NULL 表示走默认路由
  provider_id VARCHAR(48),             -- 实际执行的供应商（运行时确定）
  status VARCHAR(16) NOT NULL,         -- queued/running/succeeded/failed/rejected
  input JSON NOT NULL,
  output JSON,
  error_code VARCHAR(48),
  quota_charged INT NOT NULL DEFAULT 0,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  finished_at DATETIME(3),
  KEY idx_tasks_user_created (user_id, created_at),
  KEY idx_tasks_status_created (status, created_at),
  KEY idx_tasks_model (model_id, created_at),
  CONSTRAINT fk_tasks_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS usage_logs (
  id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  task_id BIGINT,
  capability VARCHAR(40) NOT NULL,
  model_id VARCHAR(64),                -- 实际使用的模型
  provider_id VARCHAR(48),
  units INT NOT NULL,
  cost DECIMAL(12,4) NOT NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  KEY idx_usage_user_created (user_id, created_at),
  KEY idx_usage_model (model_id, created_at),
  CONSTRAINT fk_usage_user FOREIGN KEY (user_id) REFERENCES users(id),
  CONSTRAINT fk_usage_task FOREIGN KEY (task_id) REFERENCES tasks(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS user_model_prefs (
  id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  capability VARCHAR(40) NOT NULL,
  model_id VARCHAR(64) NOT NULL,
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  UNIQUE KEY uk_user_capability (user_id, capability),
  CONSTRAINT fk_prefs_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS document_chunks (
  id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  file_key VARCHAR(255) NOT NULL,
  chunk_index INT NOT NULL,
  content TEXT NOT NULL,
  embedding JSON,                      -- 浮点数组存 JSON；应用层检索用
  KEY idx_chunks_file (file_key, chunk_index),
  CONSTRAINT fk_chunks_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 开发便利：演示账号（密码明文 "123456" 的 bcrypt 哈希，仅 dev 使用，生产删除）
-- $2b$12$ 前缀为 bcrypt；如需更换用 passlib 重新生成
INSERT IGNORE INTO users (id, phone, email, password_hash, status, tier)
VALUES (1, '13800000000', 'demo@example.com',
        '$2b$12$k3C5mMIAN80MVXoQUxYEO./sD4i1eqbDlzuI7/zSe04imf.eKldBq', 1, 'free');

-- 演示账号初始配额
INSERT IGNORE INTO user_quotas (user_id, capability, remaining) VALUES
  (1, 'text.chat', 1000),
  (1, 'image.text2img', 100),
  (1, 'document.pdf_qa', 100),
  (1, 'audio.asr', 100),
  (1, 'document.ppt_gen', 50);
