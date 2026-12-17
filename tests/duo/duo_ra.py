"""RetroAchievements in the reel (Dual 0.61 and later): Shantae's real set, RetroAchievements' game 728, as the app shows it.
WSL python3.
  python3 -I duo_ra.py read PAGE.html [OUT]   the set from RetroAchievements' game page as saved from a browser, into
                               set.json (or OUT). -I: the page is downloaded data. Only its props.game is read
  python3 duo_ra.py fetch      RA's pictures for the set into /home/claude/work/duo/ra (Badge/, Images/), as Ra.fetchImages takes them
  python3 duo_ra.py show       the set as the clip has it: counts, and what's unlocked (made up)

/home/claude/work/duo/ra/set.json: what RetroAchievements' public game page says about the set (no account, nothing sent):
  {"game": {"id", "title", "icon", "players", "read", "from"},
   "achievements": [{"id", "title", "desc", "points", "badge", "type", "rarity", "shown", "order"}]}
  type: "", "missable", "progression" or "win_condition"; rarity: the share of players who have it, in %; shown: the page's own
  unlock figure, kept to check against; order: the page's display order; read: the day the page was saved. Which achievements
  are unlocked, and when, is the clip's (made up: the README says so).
The page: RA's site is behind Cloudflare's check, which Claude doesn't pass, so the user saved the game page from a browser
(Dec 10; kept in the Shantae folder's "RA page"). A page saved while logged in also holds the account's name and progress:
read_page never touches them, and nothing from the page but the set goes into set.json.
The pictures come from RA's media host only, by a plain name, and only a PNG under 1 MB is kept (Ra.java's rules)."""
import json, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import duo_rig as rig
RA = rig.WORK + '/ra'
MEDIA = 'https://media.retroachievements.org/'
AGENT = 'ShantaeDual/0.63 (PC; showcase reel)'
B_LOCKED, B_UNLOCKED, B_RECENT = 1, 2, 5                # rc_client.h RC_CLIENT_ACHIEVEMENT_BUCKET_*
TYPES = {'': 0, 'missable': 1, 'progression': 2, 'win_condition': 3}
RECENT = 600                                             # RC_CLIENT_RECENT_UNLOCK_DELAY_SECONDS


TINKERBAT = 15548                                        # "Perform the Advance Dance": the Tinkerbat dance, GBA MODE only
# What the clip's save (duo_film.progress() and the Tinkerbat dance) had unlocked before the clip, and when: (id, days, hours
# before T0). Made up, but only what that save holds or has passed: every town up to Bandit Town (whose Advanced Genies teach
# the Tinkerbat dance), three stones and three talismans (not the Harpy Talon), the four animal dances, the Boot and the Sash,
# 6 hearts (3 Heart Holders), 7 fireflies, squids, and things bought that it still carries. 30 of 47.
BEFORE = [(15554, 20, 3.0), (15549, 20, 2.9), (15538, 19, 4.5), (15352, 19, 4.2), (15537, 18, 3.5), (15550, 18, 2.0),
          (15542, 17, 5.0), (15568, 16, 3.0), (15555, 16, 2.5), (15573, 15, 4.0), (15539, 15, 3.0), (15551, 14, 2.0),
          (15578, 13, 4.0), (15353, 13, 3.5), (15543, 12, 2.0), (15569, 11, 3.0), (15574, 11, 2.0), (15540, 10, 3.0),
          (15562, 9, 2.5), (15552, 8, 4.0), (15355, 8, 3.0), (15544, 7, 2.0), (15541, 6, 3.0), (15570, 5, 4.0),
          (15575, 5, 3.5), (15563, 4, 2.0), (15354, 3, 3.0), (15579, 3, 2.5), (61135, 2, 3.0), (15553, 1, 2.0)]


def load(): return json.load(open(RA + '/set.json'))
def made_up():
    """{id: unlock time (s)} before the clip (BEFORE)"""
    t = rig.T0.timestamp(); return {i: int(t - d * 86400 - h * 3600) for i, d, h in BEFORE}
def plain_name(n): return bool(n) and len(n) <= 32 and re.fullmatch(r'[0-9A-Za-z_-]+', n) is not None


def read_page(src):
    """set.json's contents from the saved game page (the Inertia JSON in its <script type="application/json">). Only
    props.game is read: the page's account part (auth, the player's own progress) and other players' are never looked at."""
    t = open(src, encoding='utf-8', errors='replace').read()
    j = next((json.loads(m.group(1)) for m in re.finditer(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', t, re.S)
              if '"gameAchievementSets"' in m.group(1)), None)
    if j is None: raise SystemExit('no game data in %s: save the game page itself, as "Webpage, complete"' % src)
    g = j['props']['game']
    sets = g['gameAchievementSets']
    if len(sets) != 1: raise SystemExit('%d achievement sets on the page; the clip takes one' % len(sets))
    al = sets[0]['achievementSet']['achievements']

    def name(u, kind):
        m = re.fullmatch(r'https://media\.retroachievements\.org/%s/([0-9A-Za-z_-]+)\.png' % kind, u or '')
        if not m: raise SystemExit('not a picture on RA\'s media host: %r' % (u,))
        return m.group(1)
    players = g['playersTotal']
    return {'game': {'id': g['id'], 'title': g['title'], 'icon': name(g['badgeUrl'], 'Images'), 'players': players,
                     'read': time.strftime('%Y-%m-%d', time.localtime(os.path.getmtime(src))),
                     'from': "RetroAchievements' public game page for game %d, saved by the user" % g['id']},
            'achievements': [{'id': a['id'], 'title': a['title'], 'desc': a['description'], 'points': a['points'],
                              'badge': name(a['badgeUnlockedUrl'], 'Badge'), 'type': a.get('type') or '',
                              'rarity': round(a['unlocksTotal'] * 100.0 / players, 2) if players else 0.0,
                              'shown': a.get('unlockPercentage'), 'order': a['orderColumn']} for a in al]}


def picture(kind, name):
    """the kept file for Badge/<name>.png or Images/<name>.png, or None"""
    if not plain_name(name): return None
    f = os.path.join(RA, kind, name + '.png'); return f if os.path.isfile(f) else None


def fetch_all(s):
    got = 0
    for kind, name in [('Images', s['game']['icon'])] + [('Badge', a['badge']) for a in s['achievements']]:
        if not plain_name(name): raise RuntimeError('not a plain picture name: %r' % name)
        f = os.path.join(RA, kind, name + '.png')
        if os.path.isfile(f): continue
        os.makedirs(os.path.dirname(f), exist_ok=True)
        req = urllib.request.Request(MEDIA + kind + '/' + name + '.png', headers={'User-Agent': AGENT})
        b = urllib.request.urlopen(req, timeout=30).read((1 << 20) + 1)
        if len(b) > 1 << 20 or b[:8] != b'\x89PNG\r\n\x1a\n': raise RuntimeError('%s/%s.png is not a PNG under 1 MB' % (kind, name))
        open(f + '.tmp', 'wb').write(b); os.replace(f + '.tmp', f); got += len(b); time.sleep(0.25)
    return got


def ordered(s): return sorted(s['achievements'], key=lambda a: (a['order'], a['id']))


def listing(s, won, now):
    """ra.c's list (rc_client_create_achievement_list, GROUPING_PROGRESS, one set): unlocked in the last ten minutes first, the
    newest first; then the set's own order, locked and then unlocked. won: {id: unlock time (s)}"""
    al = ordered(s)
    recent = sorted((a for a in al if a['id'] in won and won[a['id']] >= now - RECENT), key=lambda a: -won[a['id']])
    return ([(B_RECENT, a) for a in recent] + [(B_LOCKED, a) for a in al if a['id'] not in won]
            + [(B_UNLOCKED, a) for a in al if a['id'] in won and won[a['id']] < now - RECENT])


def counts(s, won):
    al = s['achievements']; return (sum(1 for a in al if a['id'] in won), len(al),
                                    sum(a['points'] for a in al if a['id'] in won), sum(a['points'] for a in al))


def url(kind, name):
    f = picture(kind, name); return 'file://' + f.replace('%', '%25').replace(' ', '%20').replace('#', '%23') if f else ''


def menu_list(s, won, now):
    """Ra.achievementsJson: the string Host.raList gives the menu"""
    n, total, pts, ptotal = counts(s, won)
    return json.dumps(dict(title=rig.plain(s['game']['title']), icon=url('Images', s['game']['icon']), unlocked=n, total=total, points=pts,
                           pointsTotal=ptotal, unsupported=0, list=[dict(b=b, id=a['id'], pts=a['points'], title=rig.plain(a['title']),
                           desc=rig.plain(a['desc']), prog='', pct=0.0, time=won.get(a['id'], 0), type=TYPES[a['type'] or ''],
                           rarity=round(float(a['rarity']), 2), badge=url('Badge', a['badge'])) for b, a in listing(s, won, now)]))


def menu_info(s, won):
    """MainActivity.raJson with a set loaded (logged in; the name is on no page the clip shows)"""
    n, total, _, _ = counts(s, won)
    return dict(on=True, user='', points='', saved='', state='in', err='', game=rig.plain(s['game']['title']), unlocked=str(n),
                total=str(total), loading=False, noSet=False, gameErr='')


def set_card(s, won):
    """Ra.loadDone's card"""
    n, total, _, _ = counts(s, won)
    return ('RETROACHIEVEMENTS: SOFTCORE', s['game']['title'], '%d of %d achievements unlocked.' % (n, total), picture('Images', s['game']['icon']))


def unlock_card(a):
    """Ra's EV_TRIGGERED card"""
    p = a['points']; return ('ACHIEVEMENT UNLOCKED: %d %s' % (p, 'POINT' if p == 1 else 'POINTS'), a['title'], a['desc'], picture('Badge', a['badge']))


if __name__ == '__main__':
    if sys.argv[1] == 'read':
        out = sys.argv[3] if len(sys.argv) > 3 else RA + '/set.json'
        s = read_page(sys.argv[2]); os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out + '.tmp', 'w', encoding='utf-8') as f: json.dump(s, f, indent=1, ensure_ascii=False)
        os.replace(out + '.tmp', out)
        print('game %d: %d achievements, %d points, %d players (page saved %s) -> %s' % (s['game']['id'], len(s['achievements']),
              sum(a['points'] for a in s['achievements']), s['game']['players'], s['game']['read'], out))
        raise SystemExit
    s = load()
    if sys.argv[1] == 'fetch':
        b = fetch_all(s); print('fetched', b, 'bytes;', len(os.listdir(RA + '/Badge')), 'badges')
    elif sys.argv[1] == 'show':
        print(s['game']['title'], len(s['achievements']), 'achievements', sum(a['points'] for a in s['achievements']), 'points')
        won = made_up(); ids = {a['id'] for a in s['achievements']}
        if set(won) - ids: raise SystemExit('BEFORE names achievements the set lacks: %s' % sorted(set(won) - ids))
        print('before the clip (made up): %d of %d unlocked, %d of %d points' % counts(s, won))
