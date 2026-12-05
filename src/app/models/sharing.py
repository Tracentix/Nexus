from datetime import datetime

from ..extensions import db

REPORT_REASONS = ["spam", "offensive", "unsafe", "other"]
REPORT_STATUSES = ["pending", "open", "resolved", "dismissed"]
MAX_REPORT_COMMENT = 500


class SavedRoutine(db.Model):
    __tablename__ = "saved_routines"
    __table_args__ = (db.UniqueConstraint("user_id", "routine_id"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"),
                        nullable=False, index=True)
    routine_id = db.Column(db.Integer,
                           db.ForeignKey("workout_routines.id"),
                           nullable=False, index=True)
    saved_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    routine = db.relationship("WorkoutRoutine")

    @classmethod
    def save_unique(cls, user_id, routine_id):
        row = cls.query.filter_by(user_id=user_id,
                                  routine_id=routine_id).first()
        if row is None:
            row = cls(user_id=user_id, routine_id=routine_id)
            db.session.add(row)
        return row


class RoutineReport(db.Model):
    __tablename__ = "routine_reports"
    __table_args__ = (db.Index("ix_routine_reports_status", "status"),)

    id = db.Column(db.Integer, primary_key=True)
    routine_id = db.Column(db.Integer,
                           db.ForeignKey("workout_routines.id"),
                           nullable=False, index=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey("users.id"),
                             nullable=False, index=True)
    reason = db.Column(db.String(80), nullable=False)
    comment = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="open")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    submitted_at = db.Column(db.DateTime, nullable=False,
                             default=datetime.utcnow)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    reviewed_by = db.Column(db.Integer, db.ForeignKey("users.id"),
                            nullable=True)

    routine = db.relationship("WorkoutRoutine")
    reporter = db.relationship("User", foreign_keys=[reporter_id])

    @property
    def is_open(self):
        return self.status in ("open", "pending")

    @classmethod
    def submit_report(cls, reporter_id, routine, reason, comment=None):
        if routine is None or not routine.is_publicly_visible():
            raise ValueError("Only publicly visible routines may be reported.")
        if routine.is_owned_by(reporter_id):
            raise ValueError("You cannot report your own routine.")
        if reason not in REPORT_REASONS:
            raise ValueError("Choose one of the listed report reasons.")
        existing = cls.query.filter(
            cls.reporter_id == reporter_id,
            cls.routine_id == routine.id,
            cls.status.in_(("pending", "open"))).first()
        if existing is not None:
            raise ValueError("A pending report already exists.")
        row = cls(routine_id=routine.id, reporter_id=reporter_id,
                  reason=reason, comment=(comment or "").strip() or None,
                  status="pending")
        db.session.add(row)
        return row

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
