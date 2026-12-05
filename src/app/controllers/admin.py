from decimal import Decimal, InvalidOperation

from flask import (Blueprint, abort, flash, redirect, render_template,
                   request, url_for)

from ..extensions import db
from ..models import (AdminAction, FoodItem, RoutineReport, User,
                      WorkoutRoutine)
from .common import check_csrf, current_user, get_csrf_token, require_admin

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

MAX_FOOD_NAME = 160
MAX_SERVING_UNIT = 40
MAX_CALORIES = Decimal("100000")


def _food_form_values(item=None):
    if request.method == "POST":
        return (request.form.get("name", "").strip(),
                request.form.get("serving_unit", "").strip(),
                request.form.get("calories_per_unit", "").strip())
    if item is None:
        return "", "", ""
    return item.name, item.serving_unit, str(item.calories_per_unit)


def _validate_food(name, unit, calories_raw):
    errors = []
    if not name:
        errors.append("Enter the food name.")
    elif len(name) > MAX_FOOD_NAME:
        errors.append("Food name must be %d characters or fewer."
                      % MAX_FOOD_NAME)
    if not unit:
        errors.append("Enter a serving unit.")
    elif len(unit) > MAX_SERVING_UNIT:
        errors.append("Serving unit must be %d characters or fewer."
                      % MAX_SERVING_UNIT)
    calories = None
    try:
        calories = Decimal(calories_raw)
    except InvalidOperation:
        errors.append("Calories per unit must be a number.")
    else:
        if calories <= 0:
            errors.append("Calories per unit must be greater than zero.")
        elif calories > MAX_CALORIES:
            errors.append("Calories per unit must be %s or less."
                          % int(MAX_CALORIES))
    return errors, calories


def _other_active_admins(user_id):
    return (User.query
            .filter(User.role == "admin", User.status == "active",
                    User.id != user_id)
            .count())


@admin_bp.route("/")
@require_admin
def home():
    stats = {
        "members": User.query.filter_by(role="member").count(),
        "disabled": User.query.filter_by(status="disabled").count(),
        "foods": FoodItem.query.filter_by(is_active=True).count(),
        "open_reports": RoutineReport.query.filter_by(status="open").count(),
        "hidden_routines": WorkoutRoutine.query.filter_by(
            moderation="hidden", deleted_at=None).count(),
    }
    actions = (AdminAction.query
               .order_by(AdminAction.created_at.desc())
               .limit(8).all())
    return render_template("admin/home.html", stats=stats, actions=actions,
                           csrf_token=get_csrf_token())


@admin_bp.route("/catalogue")
@require_admin
def catalogue():
    term = request.args.get("q", "").strip()
    query = FoodItem.query
    if term:
        query = query.filter(FoodItem.name.ilike("%" + term + "%"))
    items = query.order_by(FoodItem.name).all()
    return render_template("admin/catalogue.html", items=items, term=term,
                           csrf_token=get_csrf_token())


@admin_bp.route("/catalogue/new", methods=["GET", "POST"])
@require_admin
def food_new():
    name, unit, calories_raw = _food_form_values()
    if request.method == "POST":
        check_csrf()
        errors, calories = _validate_food(name, unit, calories_raw)
        if errors:
            for error in errors:
                flash(error, "error")
        else:
            db.session.add(FoodItem(name=name, serving_unit=unit,
                                    calories_per_unit=calories,
                                    is_active=True))
            db.session.commit()
            flash("Food entry added to the catalogue.", "success")
            return redirect(url_for("admin.catalogue"))
    return render_template("admin/food_form.html", item=None, name=name,
                           unit=unit, calories_raw=calories_raw,
                           action="Add", csrf_token=get_csrf_token())


@admin_bp.route("/catalogue/<int:item_id>/edit", methods=["GET", "POST"])
@require_admin
def food_edit(item_id):
    item = FoodItem.query.get_or_404(item_id)
    name, unit, calories_raw = _food_form_values(item)
    if request.method == "POST":
        check_csrf()
        errors, calories = _validate_food(name, unit, calories_raw)
        if errors:
            for error in errors:
                flash(error, "error")
        else:
            item.name = name
            item.serving_unit = unit
            item.calories_per_unit = calories
            db.session.commit()
            flash("Food entry updated.", "success")
            return redirect(url_for("admin.catalogue"))
    return render_template("admin/food_form.html", item=item, name=name,
                           unit=unit, calories_raw=calories_raw,
                           action="Save", csrf_token=get_csrf_token())


@admin_bp.route("/catalogue/<int:item_id>/toggle", methods=["POST"])
@require_admin
def food_toggle(item_id):
    admin = current_user()
    item = FoodItem.query.get_or_404(item_id)
    check_csrf()
    item.is_active = not item.is_active
    AdminAction.record(admin, "food_activated" if item.is_active
                       else "food_deactivated", "food", item.id, item.name)
    db.session.commit()
    if item.is_active:
        flash("Food entry activated. It appears in meal searches again.",
              "success")
    else:
        flash("Food entry deactivated. Existing meal records are unchanged.",
              "success")
    return redirect(url_for("admin.catalogue"))


@admin_bp.route("/users")
@require_admin
def users():
    term = request.args.get("q", "").strip()
    query = User.query
    if term:
        query = query.filter(User.email.ilike("%" + term + "%"))
    accounts = query.order_by(User.id).all()
    return render_template("admin/users.html", accounts=accounts, term=term,
                           csrf_token=get_csrf_token())


@admin_bp.route("/users/<int:user_id>/status", methods=["POST"])
@require_admin
def user_status(user_id):
    admin = current_user()
    target = User.query.get_or_404(user_id)
    check_csrf()
    action = request.form.get("action", "")
    if target.id == admin.id:
        flash("You cannot change the status of your own account.", "error")
        return redirect(url_for("admin.users"))
    if action not in ("disable", "enable"):
        abort(400, "Unknown account action.")
    if action == "disable":
        if target.is_admin and _other_active_admins(target.id) == 0:
            flash("Keep at least one active administrator account.", "error")
            return redirect(url_for("admin.users"))
        target.status = "disabled"
        AdminAction.record(admin, "account_disabled", "user", target.id,
                           target.email)
        flash("Account disabled. The member can no longer sign in.", "success")
    else:
        target.status = "active"
        AdminAction.record(admin, "account_enabled", "user", target.id,
                           target.email)
        flash("Account enabled. The member can sign in again.", "success")
    db.session.commit()
    return redirect(url_for("admin.users"))


@admin_bp.route("/reports")
@require_admin
def reports():
    status = request.args.get("status", "open").strip()
    if status not in ("open", "resolved", "dismissed", "all"):
        status = "open"
    query = RoutineReport.query
    if status != "all":
        query = query.filter_by(status=status)
    rows = query.order_by(RoutineReport.created_at.desc()).all()
    return render_template("admin/reports.html", rows=rows, status=status,
                           csrf_token=get_csrf_token())


@admin_bp.route("/reports/<int:report_id>/hide", methods=["POST"])
@require_admin
def report_hide(report_id):
    admin = current_user()
    row = RoutineReport.query.get_or_404(report_id)
    check_csrf()
    routine = row.routine
    routine.moderation = "hidden"
    open_reports = RoutineReport.query.filter_by(routine_id=routine.id,
                                                 status="open").all()
    for item in open_reports:
        item.close("resolved", admin.id)
    AdminAction.record(admin, "routine_hidden", "routine", routine.id,
                       routine.title)
    db.session.commit()
    flash("Routine hidden from shared discovery and its reports resolved.",
          "success")
    return redirect(url_for("admin.reports"))


@admin_bp.route("/reports/<int:report_id>/dismiss", methods=["POST"])
@require_admin
def report_dismiss(report_id):
    admin = current_user()
    row = RoutineReport.query.get_or_404(report_id)
    check_csrf()
    row.close("dismissed", admin.id)
    AdminAction.record(admin, "report_dismissed", "report", row.id,
                       row.routine.title)
    db.session.commit()
    flash("Report dismissed. The routine stays visible.", "success")
    return redirect(url_for("admin.reports"))


@admin_bp.route("/routines/<int:routine_id>/restore", methods=["POST"])
@require_admin
def routine_restore(routine_id):
    admin = current_user()
    routine = (WorkoutRoutine.query
               .filter_by(id=routine_id, deleted_at=None)
               .first_or_404())
    check_csrf()
    if routine.moderation != "hidden":
        flash("This routine is not hidden.", "error")
        return redirect(url_for("admin.reports",
                                status="resolved"))
    routine.moderation = "restored"
    AdminAction.record(admin, "routine_restored", "routine", routine.id,
                       routine.title)
    db.session.commit()
    flash("Routine restored. It is shared again if the owner kept it "
          "published.", "success")
    return redirect(url_for("admin.reports", status="resolved"))
