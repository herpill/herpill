"""HerPill web server. It stores nothing about the user: her data stays in her browser."""
import io
import subprocess
import time
from collections import defaultdict, deque

from flask import Flask, jsonify, render_template, request
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.exceptions import HTTPException

from . import ai, functions, matcher, ocr, signals
from .drugs import BY_ID, DRUGS
from .rules import check_combination, clean_ids

MAX_UPLOAD = 10 * 1024 * 1024
REQUESTS_PER_MINUTE = 30


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD
    app.json.ensure_ascii = False
    Image.MAX_IMAGE_PIXELS = 50_000_000
    visits: dict[str, deque] = defaultdict(deque)

    @app.before_request
    def limit_requests():
        """AI requests cost money, so one address gets a limited number per minute."""
        if not request.path.startswith("/functions/") or app.testing:
            return None
        recent = visits[request.remote_addr or "?"]
        now = time.monotonic()
        while recent and now - recent[0] > 60:     # forget everything older than a minute
            recent.popleft()
        if len(recent) >= REQUESTS_PER_MINUTE:
            return jsonify(error="Too many requests. Please try again in a minute."), 429
        recent.append(now)
        return None

    @app.after_request
    def protect(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if not request.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(Exception)
    def on_error(error):
        if isinstance(error, HTTPException):
            message = {413: "This photo is too large. The limit is 10 MB."}.get(error.code, error.description)
            return jsonify(error=message), error.code
        app.logger.exception("Unexpected error")
        return jsonify(error="Something went wrong. Please try again."), 500

    def body() -> dict:
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/drugs")
    def drugs():
        return jsonify(drugs=[d.to_dict() for d in DRUGS], checkinDays=signals.CHECKIN_DAYS,
                       noStudies=functions.NO_STUDIES, noEntry=functions.NO_ENTRY,
                       ai=ai.configured(), ocr=ocr.available())

    @app.post("/api/check")
    def check():
        return jsonify(check_combination(clean_ids(body().get("ids"))))

    @app.post("/api/match-name")
    def match_name():
        return jsonify(matcher.match_name(str(body().get("text", ""))[:80]))

    @app.post("/api/community")
    def community():
        return jsonify(signals.community(body().get("ids")))

    @app.post("/functions/v1/identify-medication")
    def identify():
        file = request.files.get("photo")
        if file is None:
            return jsonify(error="No photo was sent."), 400
        try:
            image = Image.open(io.BytesIO(file.read()))
            image.load()
            image = ImageOps.exif_transpose(image).convert("RGB")
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
            return jsonify(error="We could not open this file. Please use a JPG, PNG or WebP photo."), 400
        try:
            return jsonify(functions.identify_medication(image))
        except subprocess.TimeoutExpired:
            return jsonify(error="Reading the photo took too long. Try a closer photo of the name."), 504

    @app.post("/functions/v1/explain-card")
    def explain():
        drug = BY_ID.get(str(body().get("id")))
        if drug is None:
            return jsonify(error="This medication is not in our verified database yet."), 404
        return jsonify(functions.explain_card(drug))

    @app.post("/functions/v1/doctor-questions")
    def questions():
        return jsonify(functions.doctor_questions(clean_ids(body().get("ids"))))

    @app.post("/functions/v1/pattern-summary")
    def pattern():
        data = body()
        return jsonify(functions.pattern_summary(data.get("checkins"), data.get("meds")))

    return app
