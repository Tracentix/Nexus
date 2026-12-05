CREATE TABLE body_measurements (
	id INTEGER NOT NULL,
	user_id INTEGER NOT NULL,
	measured_on DATE NOT NULL,
	kind VARCHAR(40) NOT NULL,
	value NUMERIC(10, 2) NOT NULL,
	unit VARCHAR(20) NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE fitness_goals (
	id INTEGER NOT NULL,
	user_id INTEGER NOT NULL,
	goal_type VARCHAR(50) NOT NULL,
	description TEXT NOT NULL,
	target_value NUMERIC(10, 2),
	target_date DATE,
	status VARCHAR(20) NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE food_items (
	id INTEGER NOT NULL,
	name VARCHAR(160) NOT NULL,
	serving_unit VARCHAR(40) NOT NULL,
	calories_per_unit NUMERIC(10, 2) NOT NULL,
	is_active BOOLEAN NOT NULL,
	PRIMARY KEY (id)
);

CREATE INDEX ix_body_measurements_user_id ON body_measurements (user_id);

CREATE INDEX ix_fitness_goals_user_id ON fitness_goals (user_id);

CREATE INDEX ix_meal_entries_user_id ON meal_entries (user_id);

CREATE INDEX ix_workout_entries_user_id ON workout_entries (user_id);

CREATE INDEX ix_workout_routines_discovery ON workout_routines (published, moderation, deleted_at);

CREATE INDEX ix_workout_routines_owner_id ON workout_routines (owner_id);

CREATE TABLE meal_entries (
	id INTEGER NOT NULL,
	user_id INTEGER NOT NULL,
	food_id INTEGER NOT NULL,
	eaten_on DATE NOT NULL,
	meal_label VARCHAR(32) NOT NULL,
	quantity NUMERIC(10, 2) NOT NULL,
	calorie_snapshot NUMERIC(10, 2) NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id),
	FOREIGN KEY(food_id) REFERENCES food_items (id)
);

CREATE TABLE profiles (
	user_id INTEGER NOT NULL,
	display_name VARCHAR(100) NOT NULL,
	preferences TEXT,
	daily_calorie_target NUMERIC(8, 2),
	PRIMARY KEY (user_id),
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE reset_tokens (
	id INTEGER NOT NULL,
	user_id INTEGER NOT NULL,
	token_hash TEXT NOT NULL,
	expires_at DATETIME NOT NULL,
	used_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE routine_steps (
	id INTEGER NOT NULL,
	routine_id INTEGER NOT NULL,
	position INTEGER NOT NULL,
	activity VARCHAR(120) NOT NULL,
	instruction TEXT,
	PRIMARY KEY (id),
	UNIQUE (routine_id, position),
	FOREIGN KEY(routine_id) REFERENCES workout_routines (id)
);

CREATE TABLE users (
	id INTEGER NOT NULL,
	email VARCHAR(254) NOT NULL,
	password_hash TEXT NOT NULL,
	role VARCHAR(20) NOT NULL,
	status VARCHAR(20) NOT NULL,
	created_at DATETIME NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (email)
);

CREATE TABLE workout_entries (
	id INTEGER NOT NULL,
	user_id INTEGER NOT NULL,
	activity_type VARCHAR(80) NOT NULL,
	started_at DATETIME NOT NULL,
	duration_minutes INTEGER NOT NULL,
	estimated_kcal NUMERIC(8, 2),
	notes TEXT,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE workout_routines (
	id INTEGER NOT NULL,
	owner_id INTEGER NOT NULL,
	title VARCHAR(140) NOT NULL,
	description TEXT NOT NULL,
	published BOOLEAN NOT NULL,
	moderation VARCHAR(20) NOT NULL,
	deleted_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(owner_id) REFERENCES users (id)
);

CREATE TABLE saved_routines (
	id INTEGER NOT NULL,
	user_id INTEGER NOT NULL,
	routine_id INTEGER NOT NULL,
	saved_at DATETIME NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (user_id, routine_id),
	FOREIGN KEY(user_id) REFERENCES users (id),
	FOREIGN KEY(routine_id) REFERENCES workout_routines (id)
);

CREATE TABLE routine_reports (
	id INTEGER NOT NULL,
	routine_id INTEGER NOT NULL,
	reporter_id INTEGER NOT NULL,
	reason VARCHAR(40) NOT NULL,
	comment TEXT NOT NULL,
	status VARCHAR(20) NOT NULL,
	created_at DATETIME NOT NULL,
	reviewed_at DATETIME,
	reviewed_by INTEGER,
	PRIMARY KEY (id),
	FOREIGN KEY(routine_id) REFERENCES workout_routines (id),
	FOREIGN KEY(reporter_id) REFERENCES users (id),
	FOREIGN KEY(reviewed_by) REFERENCES users (id)
);

CREATE TABLE admin_actions (
	id INTEGER NOT NULL,
	admin_id INTEGER NOT NULL,
	action VARCHAR(60) NOT NULL,
	target_type VARCHAR(40) NOT NULL,
	target_id INTEGER,
	detail TEXT,
	created_at DATETIME NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(admin_id) REFERENCES users (id)
);

CREATE INDEX ix_saved_routines_user_id ON saved_routines (user_id);

CREATE INDEX ix_saved_routines_routine_id ON saved_routines (routine_id);

CREATE INDEX ix_routine_reports_status ON routine_reports (status);

CREATE INDEX ix_routine_reports_routine_id ON routine_reports (routine_id);

CREATE INDEX ix_routine_reports_reporter_id ON routine_reports (reporter_id);

CREATE INDEX ix_admin_actions_admin_id ON admin_actions (admin_id);
