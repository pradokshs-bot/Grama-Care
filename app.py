
from flask import Flask, render_template, request, jsonify
from urllib.request import Request, urlopen
from urllib.parse import urlencode
import json

app = Flask(__name__)


def fetch_json(url, params=None):
    if params:
        url += "?" + urlencode(params)

    req = Request(
        url,
        headers={"User-Agent": "GramaCareStudentProject/1.0"}
    )

    with urlopen(req, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/hospitals")
def hospitals():
    return render_template("hospitals.html")


@app.route("/api/hospitals")
def search_hospitals():
    place = request.args.get("place", "").strip()

    if not place:
        return jsonify({"error": "Enter a village, town or PIN code."}), 400

    try:
        locations = fetch_json(
            "https://nominatim.openstreetmap.org/search",
            {
                "q": place + ", India",
                "format": "jsonv2",
                "limit": 1,
                "countrycodes": "in"
            }
        )

        if not locations:
            return jsonify({
                "error": "Location not found. Try a village name or PIN code with its district."
            }), 404

        lat = float(locations[0]["lat"])
        lon = float(locations[0]["lon"])

        query = f"""
        [out:json][timeout:25];
        (
          node["amenity"~"^(hospital|clinic|doctors)$"](around:10000,{lat},{lon});
          way["amenity"~"^(hospital|clinic|doctors)$"](around:10000,{lat},{lon});
          relation["amenity"~"^(hospital|clinic|doctors)$"](around:10000,{lat},{lon});
          node["healthcare"~"^(hospital|clinic|centre|doctor)$"](around:10000,{lat},{lon});
          way["healthcare"~"^(hospital|clinic|centre|doctor)$"](around:10000,{lat},{lon});
        );
        out center tags;
        """

        results = fetch_json(
            "https://overpass-api.de/api/interpreter",
            {"data": query}
        )

        facilities = []

        for item in results.get("elements", []):
            tags = item.get("tags", {})
            name = tags.get("name") or tags.get("name:en")

            if not name:
                continue

            item_lat = item.get("lat", item.get("center", {}).get("lat"))
            item_lon = item.get("lon", item.get("center", {}).get("lon"))

            facilities.append({
                "name": name,
                "type": tags.get("amenity", tags.get("healthcare", "healthcare")),
                "address": ", ".join(
                    filter(None, [
                        tags.get("addr:street"),
                        tags.get("addr:city") or tags.get("addr:suburb")
                    ])
                ) or "Address not listed",
                "lat": item_lat,
                "lon": item_lon,
                "map_url": (
                    f"https://www.openstreetmap.org/?mlat={item_lat}&mlon={item_lon}"
                    if item_lat is not None and item_lon is not None
                    else ""
                )
            })

        return jsonify({
            "location": locations[0]["display_name"],
            "hospitals": facilities
        })

    except Exception:
        app.logger.exception("Hospital search failed")
        return jsonify({
            "error": "Hospital search is temporarily unavailable. Please try again."
        }), 503


if __name__ == "__main__":
    app.run(debug=True)
