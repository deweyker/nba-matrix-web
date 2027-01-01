"""Forme NBA. Les dates sportives suivent New York, les horodatages sont UTC."""
import json, io, time, re
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
import pandas as pd

UTC = timezone.utc
now = datetime.now(UTC)
east = ZoneInfo("America/New_York")
today = now.astimezone(east).date()
year = today.year + int(today.month >= 10)
cdn = "https://cdn.nba.com/static/json/"
base = "https://basketball-data.billmill.org/nba/stats/"
fields = ["pts","reb","ast","fg3m","stl","blk"]
east_codes = "ATL BOS BKN CHA CHI CLE DET IND MIA MIL NYK ORL PHI TOR WAS".split()
history = Path("history")

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def get(url):
    for attempt in range(3):
        try:
            req = Request(url, headers={"User-Agent":"Mozilla/5.0","Referer":"https://www.nba.com/","Accept":"*/*"})
            with urlopen(req, timeout=18) as response:
                return response.read()
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2**attempt)

def dataset(name):
    return pd.read_parquet(io.BytesIO(get(f"{base}{name}/season={year}/data.parquet")))

def ident(v):
    x = str(v).removesuffix(".0")
    need(x.isdigit() and int(x)>0, "Identifiant invalide")
    return x

def count(v):
    n = int(v)
    need(n == float(v) and n >= 0, "Statistique invalide")
    return n

def line(player, team, minutes, values):
    need(0 < minutes <= 110 and len(values)==6, "Minutes ou catégories invalides")
    v = list(map(count, values))
    need(3*v[3]<=v[0], "Points incohérents")
    k = sum(v[i]>=10 for i in [0,1,2,4,5])
    return dict(player_id=ident(player), team_id=ident(team), min=round(minutes,5),
                **dict(zip(fields,v)), dd2=int(k>=2), td3=int(k>=3))

def check_game(g):
    rows = g["rows"]
    need(len({p["player_id"] for p in rows})==len(rows), "Joueur en double")
    ids = [g["home_team_id"],g["away_team_id"]]
    need(len(set(ids))==2 and set(ids)=={p["team_id"] for p in rows}, "Équipes")
    need(len(g["scores"])==2 and g["scores"][0]!=g["scores"][1], "Score final")
    totals=[]
    for tid, score in zip(ids,g["scores"]):
        side = [p for p in rows if p["team_id"]==tid]
        need(len(side)>=5 and sum(p["pts"] for p in side)==score, "Somme des points")
        total=sum(p["min"] for p in side)
        need(abs(total-(240+25*max(0,round((total-240)/25))))<2, "Minutes incomplètes")
        totals.append(total)
    need(abs(totals[0]-totals[1])<2, "Minutes divergentes")
    return g

def fixture(gid,tip,h,a):
    tip=pd.to_datetime(tip,utc=True)
    return dict(game_id=gid,tip=tip.isoformat(),game_date=str(tip.astimezone(east).date()),
                home_team_id=ident(h),away_team_id=ident(a))

def calendar(teams):
    for suffix in ["scheduleLeagueV2_1.json","scheduleLeagueV2.json",None]:
        try:
            if suffix:
                days=json.loads(get(cdn+"staticData/"+suffix))["leagueSchedule"]["gameDates"]
                seq=((g["gameId"],g["gameDateTimeUTC"],g["homeTeam"]["teamId"],g["awayTeam"]["teamId"],g["gameStatus"],g.get("gameStatusText",""))
                     for d in days for g in d["games"])
            else:
                seq=((g.game_id,g.start_time,g.home_team_id,g.away_team_id,g.status,getattr(g,"status_text",""))
                     for g in dataset("schedule").itertuples())
            schedule={}
            regular=set()
            for gid,tip,h,a,status,label in seq:
                gid=str(gid).zfill(10)
                if gid[:3] not in ("002","004","005","006") or gid[3:5]!=str(year-1)[-2:]:
                    continue
                if re.search("postpon|cancel|ppd|if necessary",str(label),re.I) and str(status)!="3":
                    continue
                state=str(status).lower()
                final=state.startswith("final") or state in ("3","3.0","completed","closed","complete","finished","status_final")
                if str(h) not in teams or str(a) not in teams or pd.isna(tip):
                    need(not final,"Match terminé sans équipes ou date")
                    continue
                if gid.startswith("002"):
                    regular.add(gid)
                f=fixture(gid,tip,h,a)
                if pd.Timestamp(f["tip"])<=now:
                    need(gid not in schedule,"Match en double")
                    schedule[gid]=(f,final)
            need(len(regular)>=800,"Couverture saison insuffisante")
            need(len(schedule)>0 and (any(x[1] for x in schedule.values()) or today.month==10),"Calendrier incomplet")
            return schedule, ("NBA" if suffix else "Billmill")
        except Exception as e:
            print("Calendrier",suffix,e)
    raise RuntimeError("Calendrier non vérifiable")

def box(f,names):
    data=json.loads(get(cdn+"liveData/boxscore/boxscore_"+f["game_id"]+".json"))["game"]
    need(data["gameId"]==f["game_id"] and int(data["gameStatus"])==3,"Non terminé")
    rows=[]; scores=[]
    for key,tid in [("homeTeam",f["home_team_id"]),("awayTeam",f["away_team_id"])]:
        side=data[key]
        need(ident(side["teamId"])==tid,"Équipe inattendue")
        scores.append(count(side["score"]))
        for p in side["players"]:
            pid=ident(p["personId"])
            if p.get("name"):
                names[pid]=p["name"]
            if str(p["played"]).lower() not in ("1","true"):
                continue
            s=p["statistics"]
            m=re.fullmatch(r"PT(?:(\d+)M)?(?:([\d.]+)S)?",s["minutes"])
            minutes=int(m[1] or 0)+float(m[2] or 0)/60
            if minutes>0:
                rows.append(line(pid,tid,minutes,[s[k] for k in ("points","reboundsTotal","assists","threePointersMade","steals","blocks")]))
    return check_game(dict(f,rows=rows,scores=scores,source="NBA"))

def mirror(fixtures):
    p,t,done=[dataset(n) for n in ("player_game_logs","team_game_logs","games")]
    for df in (p,t,done):
        df["game_id"]=df.game_id.astype(str).str.zfill(10)
    points={(g.game_id,ident(g.team_id)):count(g.pts) for g in t.itertuples()}
    valid=set(done.game_id)
    for gid,group in p.groupby("game_id"):
        if gid not in fixtures or gid not in valid:
            continue
        f=fixtures[gid]
        try:
            ids=[f["home_team_id"],f["away_team_id"]]
            rows=[]
            for r in group.to_dict("records"):
                need({ident(r["team_id"]),ident(r["opp_team_id"])}==set(ids),"Adversaire")
                if float(r["min"])>0:
                    rows.append(line(r["player_id"],r["team_id"],float(r["min"]),[r[k] for k in fields]))
            yield check_game(dict(f,rows=rows,scores=[points[gid,i] for i in ids],source="Billmill"))
        except Exception as e:
            print("Rejet miroir",gid,e)

def roster(teams,names):
    def validate(pairs):
        out={}
        for pid,tid in pairs:
            need(tid in teams and pid not in out,"Effectif ambigu")
            out[pid]=tid
        counts=Counter(out.values())
        need(set(counts)==set(teams) and min(counts.values())>=10 and max(counts.values())<=25,"Effectif incomplet")
        return out
    try:
        from nba_api.stats.endpoints import playerindex
        df=playerindex.PlayerIndex(season=f"{year-1}-{str(year)[-2:]}",timeout=12).get_data_frames()[0]
        pairs=[]
        for r in df.itertuples():
            if str(r.TEAM_ID) in teams and str(r.ROSTER_STATUS) in ("1","1.0"):
                pid=ident(r.PERSON_ID)
                names[pid]=f"{r.PLAYER_FIRST_NAME} {r.PLAYER_LAST_NAME}"
                pairs.append((pid,ident(r.TEAM_ID)))
        return validate(pairs),str(today),"NBA PlayerIndex"
    except Exception as e:
        print("PlayerIndex",e)
    df=dataset("rosters_daily")
    dates=pd.to_datetime(df.as_of_date).dt.date
    day=dates.max()
    need(0<=(today-day).days<=2,"Effectifs périmés")
    return validate((ident(r.player_id),ident(r.team_id)) for r in df[dates==day].itertuples()),str(day),"Billmill"

def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":"),sort_keys=True),encoding="utf8")

def main():
    from nba_api.stats.static import players,teams as clubs
    teams={str(r["id"]):[r["abbreviation"],r["full_name"],"Est" if r["abbreviation"] in east_codes else "Ouest"] for r in clubs.get_teams()}
    need(len(teams)==30,"30 équipes attendues")
    names={str(r["id"]):r["full_name"] for r in players.get_players()}
    namesfile=history/"names.json"
    if namesfile.exists():
        names.update(json.loads(namesfile.read_text(encoding="utf8")))
    schedule,cal=calendar(teams)
    current,day,rs=roster(teams,names)
    games={}
    for path in history.glob("*/*.json"):
        g=json.loads(path.read_text(encoding="utf8"))
        games[g["game_id"]]=check_game(g)
    final={k:f for k,(f,ok) in schedule.items() if ok}
    need(all(k in schedule for k in games if k[3:5]==str(year-1)[-2:]),"Régression du calendrier")
    missing=final.keys()-games.keys()
    if len(missing)>12 or cal=="Billmill":
        try:
            for g in mirror(final):
                if games.get(g["game_id"],{}).get("source")!="NBA":
                    games[g["game_id"]]=g
        except Exception as e:
            print("Miroir indisponible",e)
    pending=[]
    for k,(f,ok) in sorted(schedule.items(),reverse=True):
        age=now-pd.Timestamp(f["tip"])
        if not ok and age<timedelta(hours=3):
            continue
        if k in games and age>timedelta(hours=48) and not (today.weekday()==0 and now.hour==12 and age<timedelta(days=10)):
            continue
        try:
            games[k]=box(f,names)
        except Exception as e:
            print("Feuille",k,e)
            if k not in games and (ok or age>timedelta(hours=7)):
                pending.append(k)
                if len(pending)>5:
                    break
        time.sleep(.25)
    if pending:
        for g in mirror({k:final[k] for k in pending if k in final}):
            games[g["game_id"]]=g
    need(not (set(pending)-games.keys()) and final.keys()<=games.keys(),f"Matchs à contrôler {pending}")
    need(games,"Aucune feuille validée")
    fetched=datetime.now(UTC).isoformat()
    ordered=sorted(games.values(),key=lambda g:g["tip"],reverse=True)
    ids=set(current)
    for g in ordered:
        ids.update(p["player_id"] for p in g["rows"])
        save(history/str(2001+int(g["game_id"][3:5]))/(g["game_id"]+".json"),g)
    names={i:names[i] for i in ids if names.get(i)}
    save(namesfile,names)
    save(history/"rosters"/(day+".snapshot"),current)
    meta=dict(fetched=fetched,generated=datetime.now(UTC).isoformat(),day=day,roster=rs,calendar=cal,
              sources=dict(Counter(g["source"] for g in ordered)),missingNames=len(ids)-len(names))
    save(Path("site/data.json"),dict(meta=meta,teams=teams,names=names,current=current,games=ordered))
    print(meta)

if __name__=="__main__":
    main()
