from datetime import datetime

from ..extensions import db

MODERATION_STATES = ["visible", "hidden", "restored"]
MAX_TITLE = 140
MAX_DESCRIPTION = 2000
MAX_ACTIVITY = 120
MAX_STEPS = 30


class WorkoutRoutine(db.Model):
    __tablename__ = "workout_routines"
    __table_args__ = (db.Index("ix_workout_routines_discovery",
                               "published", "moderation", "deleted_at"),)

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False,
                         index=True)
    title = db.Column(db.String(MAX_TITLE), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    published = db.Column(db.Boolean, nullable=False, default=False)
    moderation = db.Column(db.String(20), nullable=False, default="visible")
    deleted_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow,
                            onupdate=datetime.utcnow)

    owner = db.relationship("User")
    steps = db.relationship("RoutineStep", backref="routine",
                            order_by="RoutineStep.position",
                            cascade="all, delete-orphan")

    @classmethod
    def shared_query(cls):
        return cls.query.filter(cls.published.is_(True),
                                cls.moderation.in_(("visible", "restored")),
                                cls.deleted_at.is_(None))

    @property
    def is_hidden(self):
        return self.moderation == "hidden"

    @property
    def is_shared(self):
        return self.is_publicly_visible()

    def is_owned_by(self, user_id):
        return self.owner_id == user_id

    def is_publicly_visible(self):
        return (self.deleted_at is None and self.published is True and
                self.moderation in ("visible", "restored"))

    def set_steps(self, step_lines):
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

    @classmethod
    def validate_payload(cls, title, description, steps_data):
        errors = []
        normalized_title = (title or "").strip()
        if not normalized_title:
            errors.append("Give the routine a title.")
        elif len(normalized_title) > MAX_TITLE:
            errors.append("Title must be %d characters or fewer." % MAX_TITLE)
        if not (description or "").strip():
            errors.append("Enter a description.")
        elif len(description) > MAX_DESCRIPTION:
            errors.append("Description must be %d characters or fewer." %
                          MAX_DESCRIPTION)
        steps = list(steps_data or [])
        if not steps:
            errors.append("Add at least one step.")
        elif len(steps) > MAX_STEPS:
            errors.append("A routine can have at most %d steps." % MAX_STEPS)
        for position, step in enumerate(steps, start=1):
            activity = (step.get("activity", "") if isinstance(step, dict)
                        else getattr(step, "activity", ""))
            activity = (activity or "").strip()
            if not activity:
                errors.append("Step %d needs an activity." % position)
            elif len(activity) > MAX_ACTIVITY:
                errors.append("Step %d activity must be %d characters or "
                              "fewer." % (position, MAX_ACTIVITY))
        return errors

    def validate(self):
        errors = self.validate_payload(
            self.title, self.description,
            [{"activity": step.activity} for step in self.steps])
        return errors

    def publish(self):
        if self.deleted_at is not None or self.moderation == "hidden":
            raise ValueError("A deleted or hidden routine cannot be published.")
        self.published = True

    def unpublish(self):
        self.published = False

    def set_published(self, published):
        if published:
            self.publish()
        else:
            self.unpublish()

    def soft_delete(self):
        self.deleted_at = datetime.utcnow()
        self.unpublish()


class RoutineStep(db.Model):
    __tablename__ = "routine_steps"
    __table_args__ = (db.UniqueConstraint("routine_id", "position"),)

    id = db.Column(db.Integer, primary_key=True)
    routine_id = db.Column(db.Integer,
                           db.ForeignKey("workout_routines.id"), nullable=False)
    position = db.Column(db.Integer, nullable=False)
    activity = db.Column(db.String(MAX_ACTIVITY), nullable=False)
    instruction = db.Column(db.Text, nullable=True)
