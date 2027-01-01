import unittest,json
from unittest.mock import patch
import build as b

class Checks(unittest.TestCase):
    def test_dd_td(self):
        for stats,expected in [([30,1,1,10,0,0],(0,0)),([2,10,3,0,10,1],(1,0)),([10,1,12,0,1,10],(1,1))]:
            r=b.line(1,1,1,stats)
            self.assertEqual((r["dd2"],r["td3"]),expected)

    def test_invalid(self):
        for m,v in [(0,2),(5,-1),(5,None)]:
            with self.assertRaises((ValueError,TypeError)):
                b.line(1,1,m,[v,0,0,0,0,0])

    def test_official(self):
        f=b.fixture('0022600001','2026-12-01T01:00Z',1,2)
        self.assertEqual(f['game_date'],'2026-11-30')
        game=dict(gameId=f['game_id'],gameStatus=3)
        for t,side in enumerate(['homeTeam','awayTeam'],1):
            ps=[dict(personId=t*10+i,played='1',statistics=dict(minutes='PT48M00.00S',points=20+t,assists=0,reboundsTotal=2,threePointersMade=2,steals=0,blocks=1)) for i in range(5)]
            ps.append(dict(personId=t*10+5,played='0'))
            game[side]=dict(teamId=t,score=5*(20+t),players=ps)
        with patch.object(b,'get',return_value=json.dumps(dict(game=game))):
            g=b.box(f,{})
        self.assertEqual(len(g['rows']),10)
        g['scores'][0]+=1
        with self.assertRaises(ValueError): b.check_game(g)
        g['scores'][0]-=1
        g['rows'][1]['player_id']=g['rows'][0]['player_id']
        with self.assertRaises(ValueError): b.check_game(g)
