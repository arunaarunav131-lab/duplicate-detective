from flask import Blueprint, Flask, request

app = Flask(__name__)
support = Blueprint("support", __name__, url_prefix="/support")


@support.route("/clients/<int:client_id>")
def fetch_client(client_id):
    """Fetch a client's profile for the agent screen."""
    return {}


@support.route("/clients")
def find_clients():
    """Find clients by name, email or phone."""
    return search(request.args.get("name"), request.args.get("email"), request.args.get("phone"))


@support.route("/order-status/<int:order_id>")
def order_status(order_id):
    """Look up an order and its current status for a caller."""
    return {}


@support.route("/orders/<int:order_id>", methods=["DELETE"])
def cancel_customer_order(order_id):
    """Cancel an order on behalf of a customer."""
    return cancel(order_id, request.args.get("reason"))


@support.route("/tickets", methods=["POST"])
def open_ticket():
    """Open a support ticket."""
    return create(request.json["customer_id"], request.json["subject"], request.json["message"])


@support.route("/tickets/<int:ticket_id>")
def get_ticket(ticket_id):
    """Show a support ticket and its replies."""
    return {}


@support.route("/refunds", methods=["POST"])
def issue_refund():
    """Refund all or part of an order's payment."""
    return refund(request.json["order_id"], request.json["amount"], request.json["reason"])
