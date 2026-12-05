from flask import (Blueprint, flash, redirect, render_template, request,
                   url_for)

from ..extensions import db
from ..models import (REPORT_REASONS, RoutineReport, RoutineStep,
                      SavedRoutine, WorkoutRoutine)
from .common import check_csrf, current_user, get_csrf_token, require_login

sharing_bp = Blueprint("sharing", __name__)

MAX_REPORT_COMMENT = 500


def _shared_routine(routine_id):
    return (WorkoutRoutine.shared_query()
            .filter_by(id=routine_id)
            .first_or_404())


def _shared_activities(user):
    rows = (db.session.query(RoutineStep.activity)
            .join(WorkoutRoutine,
                  RoutineStep.routine_id == WorkoutRoutine.id)
            .filter(WorkoutRoutine.published.is_(True),
                    WorkoutRoutine.moderation != "hidden",
                    WorkoutRoutine.deleted_at.is_(None),
                    WorkoutRoutine.owner_id != user.id)
            .distinct()
            .order_by(RoutineStep.activity)
            .all())
    return [row[0] for row in rows]


@sharing_bp.route("/discover")
@require_login
def browse():
    user = current_user()
    term = request.args.get("q", "").strip()
    activity = request.args.get("activity", "").strip()

    query = WorkoutRoutine.shared_query().filter(
        WorkoutRoutine.owner_id != user.id)
    if term:
        query = query.filter(
            WorkoutRoutine.title.ilike("%" + term + "%"))
    if activity:
        query = query.filter(
            WorkoutRoutine.steps.any(RoutineStep.activity == activity))
    routines = query.order_by(WorkoutRoutine.id.desc()).limit(100).all()

    saved_ids = {row.routine_id for row in
                 SavedRoutine.query.filter_by(user_id=user.id).all()}
    return render_template("sharing/browse.html", routines=routines,
                           activities=_shared_activities(user), term=term,
                           activity=activity, saved_ids=saved_ids,
                           csrf_token=get_csrf_token())


@sharing_bp.route("/discover/<int:routine_id>")
@require_login
def detail(routine_id):
    user = current_user()
    routine = _shared_routine(routine_id)
    saved = SavedRoutine.query.filter_by(user_id=user.id,
                                         routine_id=routine.id).first()
    return render_template("sharing/detail.html", routine=routine,
                           saved=saved, is_owner=routine.owner_id == user.id,
                           csrf_token=get_csrf_token())


@sharing_bp.route("/discover/<int:routine_id>/save", methods=["POST"])
@require_login
def save(routine_id):
    user = current_user()
    routine = _shared_routine(routine_id)
    check_csrf()
    existing = SavedRoutine.query.filter_by(user_id=user.id,
                                            routine_id=routine.id).first()
    if existing:
        flash("This routine is already in your saved list.", "error")
    else:
        db.session.add(SavedRoutine(user_id=user.id, routine_id=routine.id))
        db.session.commit()
        flash("Routine saved to your list.", "success")
    return redirect(url_for("sharing.detail", routine_id=routine.id))


@sharing_bp.route("/discover/<int:routine_id>/unsave", methods=["POST"])
@require_login
def unsave(routine_id):
    user = current_user()
    routine = _shared_routine(routine_id)
    check_csrf()
    existing = SavedRoutine.query.filter_by(user_id=user.id,
                                            routine_id=routine.id).first()
    if existing:
        db.session.delete(existing)
        db.session.commit()
        flash("Routine removed from your saved list.", "success")
    else:
        flash("This routine was not in your saved list.", "error")
    return redirect(url_for("sharing.detail", routine_id=routine.id))


@sharing_bp.route("/saved")
@require_login
def saved():
    user = current_user()
    rows = (SavedRoutine.query
            .filter_by(user_id=user.id)
            .order_by(SavedRoutine.saved_at.desc())
            .all())
    return render_template("sharing/saved.html", rows=rows,
                           csrf_token=get_csrf_token())


@sharing_bp.route("/saved/<int:saved_id>/remove", methods=["POST"])
@require_login
def remove_saved(saved_id):
    user = current_user()
    row = SavedRoutine.query.filter_by(id=saved_id, user_id=user.id).first()
    check_csrf()
    if row is not None:
        db.session.delete(row)
        db.session.commit()
        flash("Routine removed from your saved list.", "success")
    else:
        flash("That saved routine was not found.", "error")
    return redirect(url_for("sharing.saved"))


@sharing_bp.route("/discover/<int:routine_id>/report",
                  methods=["GET", "POST"])
@require_login
def report(routine_id):
    user = current_user()
    routine = _shared_routine(routine_id)
    comment = ""

    if request.method == "POST":
        check_csrf()
        reason = request.form.get("reason", "").strip()
        comment = request.form.get("comment", "").strip()
        errors = []
        if reason not in REPORT_REASONS:
            errors.append("Choose one of the listed reasons.")
        if len(comment) > MAX_REPORT_COMMENT:
            errors.append("Comment must be %d characters or fewer."
                          % MAX_REPORT_COMMENT)
        existing = (RoutineReport.query
                    .filter_by(routine_id=routine.id, reporter_id=user.id,
                               status="open")
                    .first())
        if existing is not None:
            flash("You have already reported this routine. It is waiting "
                  "for review.", "error")
            return redirect(url_for("sharing.detail",
                                    routine_id=routine.id))
        if errors:
            for error in errors:
                flash(error, "error")
        else:
            db.session.add(RoutineReport(routine_id=routine.id,
                                         reporter_id=user.id, reason=reason,
                                         comment=comment))
            db.session.commit()
            flash("Report sent. An administrator will review it.", "success")
            return redirect(url_for("sharing.detail",
                                    routine_id=routine.id))

    return render_template("sharing/report.html", routine=routine,
                           reasons=REPORT_REASONS, comment=comment,
                           csrf_token=get_csrf_token())
