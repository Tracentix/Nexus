-- Workout routine tables for SQLite. Users are supplied by the core application.
CREATE TABLE IF NOT EXISTS workout_routines (
    id INTEGER PRIMARY KEY,
    owner_id INTEGER NOT NULL REFERENCES users(id),
    title VARCHAR(140) NOT NULL,
    description TEXT NOT NULL,
    published BOOLEAN NOT NULL DEFAULT 0,
    moderation VARCHAR(20) NOT NULL DEFAULT 'visible',
    deleted_at TIMESTAMP NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_workout_routines_discovery
    ON workout_routines (published, moderation, deleted_at);

CREATE TABLE IF NOT EXISTS routine_steps (
    id INTEGER PRIMARY KEY,
    routine_id INTEGER NOT NULL REFERENCES workout_routines(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    activity VARCHAR(120) NOT NULL,
    instruction TEXT NULL,
    UNIQUE (routine_id, position)
);

CREATE TABLE IF NOT EXISTS saved_routines (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    routine_id INTEGER NOT NULL REFERENCES workout_routines(id) ON DELETE CASCADE,
    saved_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, routine_id)
);

CREATE TABLE IF NOT EXISTS routine_reports (
    id INTEGER PRIMARY KEY,
    reporter_id INTEGER NOT NULL REFERENCES users(id),
    routine_id INTEGER NOT NULL REFERENCES workout_routines(id),
    reason VARCHAR(80) NOT NULL,
    comment TEXT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    submitted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_routine_reports_status
    ON routine_reports (status);
