"""Flask API and the page that uses it."""
from functools import lru_cache
from pathlib import Path

from flask import Flask, abort, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from .detector import Detector
from .embedders import make_embedder
from .explain import explain
from .extractors import scan_workspace


def create_app(workspaces: dict[str, Path], embedder: str = "tfidf") -> Flask:
    """`workspaces` maps a display name to a folder of repositories. Clients can
    only pick from these names, so the API never opens a path it was sent."""
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024

    @lru_cache(maxsize=None)
    def detector(name: str) -> Detector:
        return Detector(scan_workspace(workspaces[name]), make_embedder(embedder))

    def chosen(source) -> Detector:
        name = source.get("workspace") or next(iter(workspaces))
        if not isinstance(name, str) or name not in workspaces:
            abort(404, "Unknown workspace")
        return detector(name)

    def body() -> dict:
        data = request.get_json()
        if not isinstance(data, dict):
            abort(400, "Expected a JSON object")
        return data

    @app.errorhandler(HTTPException)
    def as_json(error):
        return jsonify(error=error.description), error.code

    @app.get("/")
    def index():
        return render_template("index.html", workspaces=list(workspaces))

    @app.get("/api/report")
    def report():
        base = chosen(request.args)
        try:
            threshold = float(request.args.get("threshold", base.settings.threshold))
        except ValueError:
            abort(400, "threshold must be a number")
        if not 0.2 <= threshold <= 1:
            abort(400, "threshold must be between 0.2 and 1")
        return jsonify(build_report(base, threshold))

    @app.post("/api/search")
    def search():
        data = body()
        query = data.get("query")
        if not isinstance(query, str) or not query.strip():
            abort(400, "query is required")
        found = chosen(data)
        return jsonify(results=[{"score": round(score, 3), "endpoint": found.endpoints[i].to_dict()}
                                for i, score in found.search(query[:500])])

    @app.post("/api/explain")
    def explain_pair():
        data = body()
        found = chosen(data)
        a, b = data.get("a"), data.get("b")
        size = len(found.endpoints)
        if not all(type(i) is int and 0 <= i < size for i in (a, b)):
            abort(400, "a and b must be endpoint numbers from the report")
        return jsonify(explain(found.endpoints[a], found.endpoints[b], found.compare(a, b).signals))

    return app


def build_report(detector: Detector, threshold: float | None = None) -> dict:
    threshold = detector.settings.threshold if threshold is None else threshold
    return {
        "threshold": threshold,
        "embedder": detector.embedder.name,
        "repos": sorted({e.repo for e in detector.endpoints}),
        "endpoints": [e.to_dict() for e in detector.endpoints],
        "groups": [{
            "score": round(g["score"], 3),
            "members": g["members"],
            "pairs": [{"a": p.a, "b": p.b, "score": round(p.score, 3),
                       "signals": {k: v if isinstance(v, bool) else round(v, 3) for k, v in p.signals.items()}}
                      for p in g["pairs"]],
        } for g in detector.groups(threshold)],
    }

