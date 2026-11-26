from flask import Flask, render_template, request, jsonify
import requests
from datetime import datetime, timezone

app = Flask(__name__)
API_KEY = "a6caaca0ed50973eed960bb84b0480eb"
GEO = "https://api.openweathermap.org/geo/1.0/direct"
REV = "https://api.openweathermap.org/geo/1.0/reverse"
CURRENT = "https://api.openweathermap.org/data/2.5/weather"
FORECAST = "https://api.openweathermap.org/data/2.5/forecast"
AIR = "https://api.openweathermap.org/data/2.5/air_pollution"

def get(url, params):
    r=requests.get(url,params=params,timeout=12)
    try:d=r.json()
    except:d={}
    return r,d

def local_time(ts,off,fmt="%I:%M %p"):
    return datetime.fromtimestamp(ts+off,tz=timezone.utc).strftime(fmt).lstrip("0")

def wind_dir(deg):
    return ["N","NE","E","SE","S","SW","W","NW"][round(deg/45)%8]

def daily(items,off):
    groups={}
    for x in items:
        d=datetime.fromtimestamp(x["dt"]+off,tz=timezone.utc); groups.setdefault(d.strftime("%Y-%m-%d"),[]).append((d,x))
    out=[]
    for vals in list(groups.values())[:5]:
        rep=min(vals,key=lambda v:abs(v[0].hour-12))[1]
        temps=[v[1]["main"]["temp"] for v in vals]
        out.append({"date":vals[len(vals)//2][0].strftime("%a, %d %b"),"min":round(min(temps)),"max":round(max(temps)),"condition":rep["weather"][0]["description"].title(),"icon":rep["weather"][0]["icon"],"pop":max(round(v[1].get("pop",0)*100) for v in vals)})
    return out

def build(lat,lon,name=""):
    r,c=get(CURRENT,{"lat":lat,"lon":lon,"appid":API_KEY,"units":"metric","lang":"en"})
    if r.status_code!=200:return jsonify({"error":c.get("message","Current weather unavailable")}),r.status_code
    r,f=get(FORECAST,{"lat":lat,"lon":lon,"appid":API_KEY,"units":"metric","lang":"en"})
    if r.status_code!=200:return jsonify({"error":f.get("message","Forecast unavailable")}),r.status_code
    off=c.get("timezone",0); w=c.get("wind",{}); deg=w.get("deg",0); weather=c["weather"][0]
    aq=None
    r,a=get(AIR,{"lat":lat,"lon":lon,"appid":API_KEY})
    if r.status_code==200 and a.get("list"):
        z=a["list"][0]; comp=z.get("components",{}); aq={"aqi":z["main"]["aqi"],"pm25":round(comp.get("pm2_5",0),1),"pm10":round(comp.get("pm10",0),1),"no2":round(comp.get("no2",0),1),"o3":round(comp.get("o3",0),1),"label":{1:"Good",2:"Fair",3:"Moderate",4:"Poor",5:"Very Poor"}.get(z["main"]["aqi"],"Unknown")}
    return jsonify({"location":{"city":c.get("name",name),"country":c.get("sys",{}).get("country",""),"lat":lat,"lon":lon},"current":{"temp":round(c["main"]["temp"]),"feels":round(c["main"]["feels_like"]),"min":round(c["main"].get("temp_min",c["main"]["temp"])),"max":round(c["main"].get("temp_max",c["main"]["temp"])),"humidity":c["main"]["humidity"],"pressure":c["main"]["pressure"],"visibility":round(c.get("visibility",0)/1000,1),"clouds":c.get("clouds",{}).get("all",0),"wind":round(w.get("speed",0),1),"deg":deg,"dir":wind_dir(deg),"condition":weather["description"].title(),"icon":weather["icon"],"icon_url":f"https://openweathermap.org/img/wn/{weather['icon']}@4x.png","sunrise":local_time(c["sys"]["sunrise"],off),"sunset":local_time(c["sys"]["sunset"],off),"updated":local_time(c["dt"],off,"%d %b %Y, %I:%M %p")},"forecast":daily(f.get("list",[]),off),"air":aq})

@app.route("/")
def home():return render_template("index.html")

@app.route("/weather")
def weather():
    city=request.args.get("city","").strip()
    if not city:return jsonify({"error":"Please enter a city name."}),400
    if API_KEY=="YOUR_NEW_API_KEY":return jsonify({"error":"app.py me apni NEW OpenWeatherMap API key paste karein."}),500
    try:
        r,g=get(GEO,{"q":city,"limit":1,"appid":API_KEY})
        if r.status_code==401:return jsonify({"error":"API key invalid or not active yet."}),401
        if not g:return jsonify({"error":f"'{city}' city nahi mili."}),404
        return build(g[0]["lat"],g[0]["lon"],g[0].get("name",city))
    except requests.exceptions.Timeout:return jsonify({"error":"Weather service timeout."}),504
    except requests.exceptions.ConnectionError:return jsonify({"error":"Internet connection check karein."}),503
    except Exception as e:return jsonify({"error":"Weather data process nahi ho paya."}),500

@app.route("/weather-by-coordinates")
def weather_location():
    try:
        lat=float(request.args["lat"]);lon=float(request.args["lon"])
        r,g=get(REV,{"lat":lat,"lon":lon,"limit":1,"appid":API_KEY})
        return build(lat,lon,g[0].get("name","") if g else "Current location")
    except Exception:return jsonify({"error":"Current location weather unavailable."}),500

if __name__=="__main__":app.run(debug=True)
