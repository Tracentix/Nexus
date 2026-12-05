from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   url_for)

from ..extensions import db
from ..models import WorkoutRoutine
from .common import check_csrf, current_user, get_csrf_token, require_login

routines_bp = Blueprint("routines", __name__)

def _owned_routine(routine_id, user):
    # Deleted routines are gone for everyone; only the owner (or an
    # administrator) may open the owner pages of a live one (FR-17).
    routine = (WorkoutRoutine.query
               .filter_by(id=routine_id, deleted_at=None)
               .first_or_404())
    if routine.owner_id != user.id and not user.is_admin:
        abort(403)
    return routine

def _step_lines():
    raw = request.form.get("steps", "")
    return [line.strip() for line in raw.splitlines() if line.strip()]

def _routine_from_form(routine):
    routine.title = request.form.get("title", "").strip()
    routine.description = request.form.get("description", "").strip()
    routine.set_steps(_step_lines())
    return routine.validate()

def _steps_text(routine):
    return "\n".join(
        s.activity + (" - " + s.instruction if s.instruction else "")
        for s in routine.steps)

@routines_bp.route("/routines")
@require_login
def routines():
    user = current_user()
    mine = (WorkoutRoutine.query
            .filter_by(owner_id=user.id, deleted_at=None)
            .order_by(WorkoutRoutine.id.desc()).all())
    return render_template("routines/list.html", routines=mine,
                           csrf_token=get_csrf_token())

@routines_bp.route("/routines/new", methods=["GET", "POST"])
@require_login
def routine_new():
    user = current_user()
    routine = WorkoutRoutine(owner_id=user.id, published=False,
                             moderation="visible")
    steps_text = ""
    if request.method == "POST":
        check_csrf()
        errors = _routine_from_form(routine)
        steps_text = request.form.get("steps", "")
        if errors:
            for e in errors:
                flash(e, "error")
        else:
            db.session.add(routine)
            db.session.commit()
            flash("Routine created. It is private until you publish it.",
                  "success")
            return redirect(url_for("routines.routine_detail",
                                    routine_id=routine.id))
    return render_template("routines/form.html", routine=routine,
                           steps_text=steps_text, action="Create",
                           csrf_token=get_csrf_token())

@routines_bp.route("/routines/<int:routine_id>")
@require_login
def routine_detail(routine_id):
    routine = _owned_routine(routine_id, current_user())
    return render_template("routines/detail.html", routine=routine,
                           csrf_token=get_csrf_token())

@routines_bp.route("/routines/<int:routine_id>/edit", methods=["GET", "POST"])
@require_login
def routine_edit(routine_id):
    routine = _owned_routine(routine_id, current_user())
    steps_text = _steps_text(routine)
    if request.method == "POST":
        check_csrf()
        # Only title, description and steps come from the form; the owner
        # and publication settings are left as they were (FR-17).
        errors = _routine_from_form(routine)
        steps_text = request.form.get("steps", "")
        if errors:
            # Not committed: the request's session is discarded at teardown.
            for e in errors:
                flash(e, "error")
        else:
            db.session.commit()
            flash("Routine updated.", "success")
            return redirect(url_for("routines.routine_detail",
                                    routine_id=routine.id))
    return render_template("routines/form.html", routine=routine,
                           steps_text=steps_text, action="Save",
                           csrf_token=get_csrf_token())

@routines_bp.route("/routines/<int:routine_id>/delete",
                   methods=["GET", "POST"])
@require_login
def routine_delete(routine_id):
    routine = _owned_routine(routine_id, current_user())
    if request.method == "POST":
        check_csrf()
        routine.soft_delete()
        db.session.commit()
        flash("Routine deleted.", "success")
        return redirect(url_for("routines.routines"))
    return render_template("confirm_delete.html", what="routine",
                           detail=routine.title,
                           csrf_token=get_csrf_token())

@routines_bp.route("/routines/<int:routine_id>/visibility", methods=["POST"])
@require_login
def routine_visibility(routine_id):
    user = current_user()
    routine = _owned_routine(routine_id, user)
    if routine.owner_id != user.id:
        # Publishing is the author's choice; admins moderate instead (FR-24).
        abort(403)
    check_csrf()
    publish = request.form.get("published") == "1"
    try:
        routine.set_published(publish)
    except ValueError:
        flash("An administrator has hidden this routine, so it cannot be "
              "published until it is restored.", "error")
    else:
        db.session.commit()
        if publish:
            flash("Routine published. Other members can now find it.",
                  "success")
        else:
            flash("Routine unpublished. Only you can see it now.", "success")
    return redirect(url_for("routines.routine_detail", routine_id=routine.id))
