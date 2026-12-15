import pytest

from duplicate_detective.detector import Detector
from duplicate_detective.models import Endpoint
from duplicate_detective.text import intent, words


def test_words_handles_naming_styles():
    assert words("getCustomersById") == words("retrieve-customer-by-id") == ["get", "customer", "id"]


@pytest.mark.parametrize("method, path, inputs, expected", [
    ("GET", "/orders/{id}", ["id"], "read"),
    ("GET", "/customer-details", ["customerId"], "read"),
    ("GET", "/orders", ["customerId"], "list"),
    ("POST", "/customers/search", ["name"], "list"),
    ("POST", "/orders/{id}/cancel", ["id"], "remove"),
    ("PATCH", "/orders/{id}", ["id"], "update"),
    ("POST", "/orders", [], "create"),
])
def test_intent(method, path, inputs, expected):
    assert intent(Endpoint("r", method, path, inputs=inputs)) == expected


def order(repo, method="GET", path="/orders/{id}", handler="getOrder"):
    return Endpoint(repo, method, path, handler, "Get one order", ["id"], ["status", "total"])


def test_groups_the_same_endpoint_across_repositories():
    other = Endpoint("c", "POST", "/emails", "sendEmail", "Send an email", ["to", "subject"])
    groups = Detector([order("a"), other, order("b", path="/purchase/{id}", handler="fetchOrder")]).groups()
    assert [g["members"] for g in groups] == [[0, 2]]


def test_same_repository_is_never_compared():
    assert Detector([order("a"), order("a", path="/v2/orders/{id}")]).groups() == []


def test_reading_and_deleting_score_lower_than_reading_and_reading():
    detector = Detector([order("a"), order("b"), order("c", method="DELETE")])
    assert detector.compare(0, 2).score < detector.compare(0, 1).score


def test_empty_workspace():
    detector = Detector([])
    assert detector.groups() == [] and detector.search("anything") == []
