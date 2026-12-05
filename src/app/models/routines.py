from datetime import datetime

from ..extensions import db

MODERATION_STATES = ["visible", "hidden", "restored"]

MAX_TITLE = 140
MAX_DESCRIPTION = 2000
MAX_ACTIVITY = 120
MAX_STEPS = 30

class WorkoutRoutine(db.Model):
    __tablename__ = "workout_routines"
    __table_args__ = (
        db.Index("ix_workout_routines_discovery",
                 "published", "moderation", "deleted_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"),
                         nullable=False, index=True)
    title = db.Column(db.String(MAX_TITLE), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    # New routines are private until the owner publishes them (FR-16).
    published = db.Column(db.Boolean, nullable=False, default=False)
    moderation = db.Column(db.String(20), nullable=False, default="visible")
    # Soft delete keeps saves and reports pointing at a real row (FR-17).
    deleted_at = db.Column(db.DateTime, nullable=True)

    owner = db.relationship("User")
    steps = db.relationship("RoutineStep", backref="routine",
                            order_by="RoutineStep.position",
                            cascade="all, delete-orphan")

    @classmethod
    def shared_query(cls):
        # The only routines other members may see: published, not hidden
        # by an administrator and not deleted (FR-18, NFR-06).
        return cls.query.filter(cls.published.is_(True),
                                cls.moderation != "hidden",
                                cls.deleted_at.is_(None))

    @property
    def is_hidden(self):
        return self.moderation == "hidden"

    @property
    def is_shared(self):
        return (self.published and not self.is_hidden
                and self.deleted_at is None)

    def set_steps(self, step_lines):
        # Each line is "Activity" or "Activity - instruction"; order is kept.
        # Existing rows are reused by position so an edit never inserts a
        # second row with a (routine_id, position) pair that is still taken.
        old = list(self.steps)
        new = []
        for position, line in enumerate(step_lines, start=1):
            activity, _, instruction = line.partition(" - ")
            step = old[position - 1] if position <= len(old) else RoutineStep()
            step.position = position
            step.activity = activity.strip()
            step.instruction = instruction.strip() or None
            new.append(step)
        self.steps = new

    def validate(self):
        errors = []
        title = (self.title or "").strip()
        if not title:
            errors.append("Give the routine a title.")
        elif len(title) > MAX_TITLE:
            errors.append("Title must be %d characters or fewer." % MAX_TITLE)
        if len(self.description or "") > MAX_DESCRIPTION:
            errors.append("Description must be %d characters or fewer."
                          % MAX_DESCRIPTION)
        if not self.steps:
            errors.append("Add at least one step.")
        elif len(self.steps) > MAX_STEPS:
            errors.append("A routine can have at most %d steps." % MAX_STEPS)
        for step in self.steps:
            if not step.activity:
                errors.append("Step %d needs an activity." % step.position)
            elif len(step.activity) > MAX_ACTIVITY:
                errors.append("Step %d activity must be %d characters or "
                              "fewer." % (step.position, MAX_ACTIVITY))
        return errors

    def set_published(self, published):
        if published and self.is_hidden:
            raise ValueError("hidden by moderation")
        self.published = published

    def soft_delete(self):
        self.deleted_at = datetime.utcnow()

class RoutineStep(db.Model):
    __tablename__ = "routine_steps"
    __table_args__ = (
        db.UniqueConstraint("routine_id", "position"),
    )

    id = db.Column(db.Integer, primary_key=True)
    routine_id = db.Column(db.Integer, db.ForeignKey("workout_routines.id"),
                           nullable=False)
    position = db.Column(db.Integer, nullable=False)
    activity = db.Column(db.String(MAX_ACTIVITY), nullable=False)
    instruction = db.Column(db.Text, nullable=True)
