from flask import Flask, jsonify, request, send_from_directory
import requests
import os

app = Flask(__name__, static_folder="static", template_folder="static")

API_BASE = "https://v3.football.api-sports.io"


def api_get(path, api_key):
    headers = {"x-apisports-key": api_key}
    res = requests.get(f"{API_BASE}{path}", headers=headers, timeout=10)
    res.raise_for_status()
    data = res.json()
    if data.get("errors") and data["errors"]:
        errs = data["errors"]
        msg = list(errs.values())[0] if isinstance(errs, dict) else str(errs)
        raise ValueError(f"API error: {msg}")
    return data


# ── Serve the frontend ──────────────────────────────────────────────────────
@app.route("/")
def index():
    return send_from_directory("static", "index.html")


# ── Fixtures for a date ─────────────────────────────────────────────────────
@app.route("/api/matches")
def matches():
    api_key = request.args.get("apiKey", "").strip()
    date = request.args.get("date", "").strip()
    if not api_key:
        return jsonify({"error": "Missing API key"}), 400
    if not date:
        return jsonify({"error": "Missing date"}), 400
    try:
        data = api_get(f"/fixtures?date={date}", api_key)
        fixtures = []
        for f in data.get("response", []):
            fixtures.append({
                "id":       f["fixture"]["id"],
                "time":     f["fixture"]["date"],
                "status":   f["fixture"]["status"]["short"],
                "league":   f["league"]["name"],
                "country":  f["league"]["country"],
                "season":   f["league"]["season"],
                "leagueId": f["league"]["id"],
                "home":     f["teams"]["home"]["name"],
                "away":     f["teams"]["away"]["name"],
                "homeId":   f["teams"]["home"]["id"],
                "awayId":   f["teams"]["away"]["id"],
            })
        return jsonify(fixtures)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ── Full analysis for one fixture ───────────────────────────────────────────
@app.route("/api/analyze/<int:fixture_id>")
def analyze(fixture_id):
    api_key = request.args.get("apiKey", "").strip()
    if not api_key:
        return jsonify({"error": "Missing API key"}), 400

    try:
        # 1. Fixture details
        fix_data = api_get(f"/fixtures?id={fixture_id}", api_key)
        if not fix_data["response"]:
            return jsonify({"error": "Fixture not found"}), 404
        fix = fix_data["response"][0]
        home_id   = fix["teams"]["home"]["id"]
        away_id   = fix["teams"]["away"]["id"]
        league_id = fix["league"]["id"]
        season    = fix["league"]["season"]

        # 2. Team season statistics
        home_stats = api_get(f"/teams/statistics?team={home_id}&league={league_id}&season={season}", api_key)
        away_stats = api_get(f"/teams/statistics?team={away_id}&league={league_id}&season={season}", api_key)

        # 3. Head-to-head (last 10)
        h2h = api_get(f"/fixtures/headtohead?h2h={home_id}-{away_id}&last=10", api_key)

        # 4. Injuries for this specific fixture
        home_inj = api_get(f"/injuries?fixture={fixture_id}", api_key)
        # Filter by team
        home_injuries = [p for p in home_inj.get("response", []) if p.get("team", {}).get("id") == home_id]
        away_injuries = [p for p in home_inj.get("response", []) if p.get("team", {}).get("id") == away_id]

        # 5. Recent form — last 5 fixtures per team
        home_recent = api_get(f"/fixtures?team={home_id}&last=5", api_key)
        away_recent = api_get(f"/fixtures?team={away_id}&last=5", api_key)

        # ── Extract helpers ──────────────────────────────────────────────────
        def safe_float(v, default=0.0):
            try:
                return float(v) if v is not None else default
            except (TypeError, ValueError):
                return default

        def extract_stats(stats_data):
            d = stats_data.get("response", {})
            goals_for     = safe_float(d.get("goals", {}).get("for", {}).get("average", {}).get("total"), 1.2)
            goals_against = safe_float(d.get("goals", {}).get("against", {}).get("average", {}).get("total"), 1.2)
            form_str      = d.get("form", "") or ""
            form_score    = sum(3 if c == "W" else 1 if c == "D" else 0 for c in form_str[-10:])
            fx            = d.get("fixtures", {})
            wins   = safe_float(fx.get("wins", {}).get("total", 0))
            draws  = safe_float(fx.get("draws", {}).get("total", 0))
            losses = safe_float(fx.get("loses", {}).get("total", 0))
            cs     = d.get("clean_sheet", {})
            clean_sheets = safe_float(cs.get("total", 0))
            return {
                "goalsFor":      goals_for,
                "goalsAgainst":  goals_against,
                "formStr":       form_str[-10:],
                "formScore":     form_score,
                "wins":  int(wins),
                "draws": int(draws),
                "losses":int(losses),
                "cleanSheets": int(clean_sheets),
            }

        def recent_form(fixtures_data, team_id):
            result = ""
            for f in fixtures_data.get("response", [])[:5]:
                hg = f["goals"]["home"] or 0
                ag = f["goals"]["away"] or 0
                is_home = f["teams"]["home"]["id"] == team_id
                my_g  = hg if is_home else ag
                opp_g = ag if is_home else hg
                result += "W" if my_g > opp_g else ("D" if my_g == opp_g else "L")
            return result

        home = extract_stats(home_stats)
        away = extract_stats(away_stats)
        home["recentForm"] = recent_form(home_recent, home_id)
        away["recentForm"] = recent_form(away_recent, away_id)

        # ── H2H ─────────────────────────────────────────────────────────────
        h2h_matches = h2h.get("response", [])[:10]
        h2h_home_wins = h2h_away_wins = h2h_draws = 0
        h2h_total_goals = 0
        h2h_list = []
        for m in h2h_matches:
            hg = m["goals"]["home"] or 0
            ag = m["goals"]["away"] or 0
            h2h_total_goals += hg + ag
            home_is_fixture_home = m["teams"]["home"]["id"] == home_id
            if hg > ag:
                if home_is_fixture_home: h2h_home_wins += 1
                else:                    h2h_away_wins += 1
            elif hg < ag:
                if home_is_fixture_home: h2h_away_wins += 1
                else:                    h2h_home_wins += 1
            else:
                h2h_draws += 1
            h2h_list.append({
                "date":  m["fixture"]["date"],
                "home":  m["teams"]["home"]["name"],
                "away":  m["teams"]["away"]["name"],
                "homeGoals": hg,
                "awayGoals": ag,
            })
        h2h_avg = h2h_total_goals / len(h2h_matches) if h2h_matches else 2.5

        # ── Injury summary ───────────────────────────────────────────────────
        def fmt_injuries(inj_list):
            out = []
            for p in inj_list:
                player = p.get("player", {})
                out.append({
                    "name":   player.get("name", "Unknown"),
                    "reason": player.get("reason") or player.get("type") or "Injured",
                })
            return out

        # ── Prediction engine ────────────────────────────────────────────────
        home_strength = (home["formScore"] * 0.4) + (home["goalsFor"] * 2.5) - (home["goalsAgainst"] * 1.5) \
                        - min(len(home_injuries) * 0.15, 1.5) + 1.5   # home advantage
        away_strength = (away["formScore"] * 0.4) + (away["goalsFor"] * 2.5) - (away["goalsAgainst"] * 1.5) \
                        - min(len(away_injuries) * 0.15, 1.5)

        strength_diff = home_strength - away_strength
        total_goals   = (home["goalsFor"] + away["goalsFor"] + h2h_avg) / 2

        def clamp(v, lo=30, hi=95):
            return int(min(hi, max(lo, round(v))))

        raw_scores = {
            "Straight Win":             clamp(55 + strength_diff * 4),
            "Team Goals Over 1.5":      clamp(60 + (home["goalsFor"] - 1.2) * 20),
            "Over 1.5":                 clamp(75 + (total_goals - 2) * 10),
            "Over 2.5":                 clamp(50 + (total_goals - 2.5) * 12),
            "BTS (Both Teams Score)":   clamp(55 + (home["goalsFor"] + away["goalsFor"] - 2.4) * 15),
            "Goal in First Half":       clamp(60 + (total_goals - 2) * 8),
            "Goal in Second Half":      clamp(70 + (total_goals - 2) * 6),
            "Win/Draw (1X)":            clamp(55 + strength_diff * 4 + 15),
            "Under 3.5":                clamp(80 - (total_goals - 2.5) * 10),
            "Home Team Wins a Half":    clamp(55 + strength_diff * 4 - 5),
        }

        predictions = sorted(
            [{"name": k, "score": v} for k, v in raw_scores.items()],
            key=lambda x: x["score"], reverse=True
        )

        return jsonify({
            "fixture": {
                "home": fix["teams"]["home"]["name"],
                "away": fix["teams"]["away"]["name"],
                "league": fix["league"]["name"],
                "country": fix["league"]["country"],
                "date": fix["fixture"]["date"],
            },
            "homeStats":   home,
            "awayStats":   away,
            "homeStrength": round(home_strength, 2),
            "awayStrength": round(away_strength, 2),
            "h2h": {
                "matches":   h2h_list,
                "homeWins":  h2h_home_wins,
                "awayWins":  h2h_away_wins,
                "draws":     h2h_draws,
                "avgGoals":  round(h2h_avg, 2),
            },
            "homeInjuries": fmt_injuries(home_injuries),
            "awayInjuries": fmt_injuries(away_injuries),
            "totalGoals":  round(total_goals, 2),
            "predictions": predictions,
            "top2": predictions[:2],
        })

    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print("\n  ⚽  ScoutIQ is running → http://localhost:5000\n")
    app.run(host="0.0.0.0", port=port)
