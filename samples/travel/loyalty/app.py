from flask import Flask, request

app = Flask(__name__)


@app.route("/members", methods=["POST"])
def enrol():
    """Enrol a guest in the loyalty programme."""
    return create(request.json["guest_id"], request.json["email"])


@app.route("/members/<member_id>/balance")
def get_balance(member_id):
    """Current points balance of a member."""
    return {}


@app.route("/members/<member_id>/redemptions", methods=["POST"])
def redeem(member_id):
    """Redeem points for a voucher."""
    return spend(member_id, request.json["points"])


@app.route("/members/<member_id>/history")
def points_history(member_id):
    """Points earned and spent by a member."""
    return []


@app.route("/messages/email", methods=["POST"])
def email_member():
    """Send an email to a member."""
    return send(request.json["to"], request.json["subject"], request.json["body"])
