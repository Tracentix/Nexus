from datetime import datetime

from ..extensions import db

REPORT_REASONS = ["spam", "offensive", "unsafe", "other"]
REPORT_STATUSES = ["open", "resolved", "dismissed"]

MAX_REPORT_COMMENT = 500


class SavedRoutine(db.Model):
    __tablename__ = "saved_routines"
    __table_args__ = (
        db.UniqueConstraint("user_id", "routine_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"),
                        nullable=False, index=True)
    routine_id = db.Column(db.Integer,
                           db.ForeignKey("workout_routines.id"),
                           nullable=False, index=True)
    saved_at = db.Column(db.DateTime, nullable=False,
                         default=datetime.utcnow)

    routine = db.relationship("WorkoutRoutine")


class RoutineReport(db.Model):
    __tablename__ = "routine_reports"
    __table_args__ = (
        db.Index("ix_routine_reports_status", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    routine_id = db.Column(db.Integer,
                           db.ForeignKey("workout_routines.id"),
                           nullable=False, index=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey("users.id"),
                            nullable=False, index=True)
    reason = db.Column(db.String(40), nullable=False)
    comment = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(20), nullable=False, default="open")
    created_at = db.Column(db.DateTime, nullable=False,
                           default=datetime.utcnow)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    reviewed_by = db.Column(db.Integer, db.ForeignKey("users.id"),
                            nullable=True)

    routine = db.relationship("WorkoutRoutine")
    reporter = db.relationship("User", foreign_keys=[reporter_id])

    @property
    def is_open(self):
        return self.status == "open"

    def close(self, status, reviewer_id):
        self.status = status
        self.reviewed_at = datetime.utcnow()
        self.reviewed_by = reviewer_id


class AdminAction(db.Model):
    __tablename__ = "admin_actions"

    id = db.Column(db.Integer, primary_key=True)
    admin_id = db.Column(db.Integer, db.ForeignKey("users.id"),
                         nullable=False, index=True)
    action = db.Column(db.String(60), nullable=False)
    target_type = db.Column(db.String(40), nullable=False)
    target_id = db.Column(db.Integer, nullable=True)
    detail = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False,
                           default=datetime.utcnow)

    admin = db.relationship("User")

    @classmethod
    def record(cls, admin, action, target_type, target_id=None, detail=None):
        entry = cls(admin_id=admin.id, action=action,
                    target_type=target_type, target_id=target_id,
                    detail=detail)
        db.session.add(entry)
        return entry
