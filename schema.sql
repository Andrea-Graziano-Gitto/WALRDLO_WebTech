PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    coins INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS levels (
    id INTEGER PRIMARY KEY,
    number INTEGER NOT NULL UNIQUE,
    name TEXT NOT NULL,
    size_label TEXT NOT NULL,
    crowd_label TEXT NOT NULL,
    reward_coins INTEGER NOT NULL,
    preview_image TEXT NOT NULL,
    scene_image TEXT NOT NULL,
    scene_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_level_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    level_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('locked', 'available', 'completed')),
    best_time_seconds INTEGER,
    best_time_centiseconds INTEGER,
    completed_at TEXT,
    UNIQUE (user_id, level_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (level_id) REFERENCES levels(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS daily_completions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    daily_date TEXT NOT NULL,
    seed TEXT NOT NULL,
    best_time_seconds INTEGER NOT NULL,
    best_time_centiseconds INTEGER,
    coins_awarded INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (user_id, daily_date),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
