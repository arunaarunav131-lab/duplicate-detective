from flask import Flask, request

app = Flask(__name__)


@app.post("/email")
def send_email():
    """Send an email using a template."""
    return send(request.json["to"], request.json["subject"], request.json["body"], request.json["template"])


@app.post("/sms")
def send_sms():
    """Send a text message."""
    return text(request.json["to"], request.json["body"])


@app.get("/templates/<template_id>")
def get_template(template_id):
    """Get one message template."""
    return {}
