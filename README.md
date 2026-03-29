# ⚽ ScoutIQ — Football Match Analyzer

A local Flask app that fetches REAL data from API-Football and
gives you smart predictions for any match.

---

## 📦 Setup (one time)

**1. Make sure Python is installed**
```
python --version
```

**2. Install dependencies**
```
pip install flask requests
```

**3. Get your free API key**
- Go to: https://dashboard.api-football.com/register
- Sign up (free tier = 100 requests/day)
- Copy your API key from the dashboard

---

## 🚀 Run the app

```
python app.py
```

Then open your browser and go to:
**http://localhost:5000**

---

## 🎯 How to use

1. Paste your API key into the key field (it saves automatically)
2. Pick the date of the matches you want to analyze
3. Click **Fetch Matches**
4. Click any match card to run the full analysis

---

## 📊 What data it fetches per match

| Data | Source |
|------|--------|
| Season stats (goals for/against, W/D/L) | `/teams/statistics` |
| Last 10 form (W/D/L badges) | included in statistics |
| Last 5 recent fixtures | `/fixtures?team=X&last=5` |
| Head-to-head (last 10 games) | `/fixtures/headtohead` |
| Injuries & suspensions | `/injuries?fixture=X` |

---

## 🔮 Prediction markets

1. Straight Win
2. Team Goals Over 1.5
3. Over 1.5
4. Over 2.5
5. BTS (Both Teams Score)
6. Goal in First Half
7. Goal in Second Half
8. Win/Draw (1X)
9. Under 3.5
10. Home Team Wins a Half

---

## ⚠️ Free API limits

- Free plan: **100 requests/day**
- Each match analysis uses ~7 requests
- That's about **14 full analyses per day** on the free plan
- Upgrade at api-sports.io for more
