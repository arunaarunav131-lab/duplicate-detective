"""Turn endpoint names, paths and descriptions into comparable words."""
import re

from .models import Endpoint

STOPWORDS = set(
    "a an the of for to by in on with and or from this that is are it its as at be "
    "api rest service controller v1 v2 v3 given one single all every new existing".split()
)

# Deliberately small and generic: common API verbs and a few business words that
# teams use interchangeably. Domain synonyms are the job of the embedding model.
SYNONYMS = {
    "fetch": "get", "retrieve": "get", "find": "get", "load": "get", "read": "get",
    "lookup": "get", "return": "get", "show": "get", "view": "get",
    "add": "create", "register": "create", "make": "create", "place": "create", "insert": "create",
    "modify": "update", "edit": "update", "change": "update", "amend": "update",
    "remove": "delete", "erase": "delete",
    "client": "customer", "user": "customer",
    "item": "product", "purchase": "order",
    "mail": "email", "telephone": "phone", "mobile": "phone",
    "qty": "quantity", "amt": "amount", "identifier": "id",
}


def words(text: str) -> list[str]:
    """'getCustomerById' and 'get-customer-by-id' both give [get, customer, id]."""
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    text = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", text)
    result = []
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        word = _singular(word)
        word = SYNONYMS.get(word, word)
        if word not in STOPWORDS:
            result.append(word)
    return result


def _singular(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith(("sses", "shes", "ches", "xes")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def path_words(path: str) -> list[str]:
    """Words in the fixed parts of a path. Path variables are left out."""
    return words(re.sub(r"\{[^}]*\}", " ", path))


def profile(endpoint: Endpoint) -> str:
    """The text that gets embedded."""
    parts = [
        *words(endpoint.handler),
        *path_words(endpoint.path),
        *words(endpoint.summary),
        *words(" ".join(endpoint.inputs)),
        *words(" ".join(endpoint.outputs)),
    ]
    return " ".join(parts)


def intent(endpoint: Endpoint) -> str:
    """What kind of operation is this? The HTTP method alone is not enough:
    POST /customers/search reads data, and GET /customer?id=1 returns one record."""
    name = words(endpoint.handler) + path_words(endpoint.path)
    method = endpoint.method
    if method == "GET" or "search" in name:
        if "search" in name:
            return "list"
        if endpoint.path.rstrip("/").endswith("}"):
            return "read"
        # /customer-details?customerId=1 reads one customer, /orders?customerId=1 lists orders
        resource = words(endpoint.path.rstrip("/").split("/")[-1])
        by_own_id = any(words(i) == ["id"] or words(i) in [[r, "id"] for r in resource] for i in endpoint.inputs)
        return "read" if by_own_id and "{" not in endpoint.path else "list"
    if method == "DELETE" or "delete" in name or "cancel" in name:
        return "remove"
    if method in ("PUT", "PATCH") or "update" in name:
        return "update"
    return "create"
