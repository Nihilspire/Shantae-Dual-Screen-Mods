"""The showcase reel's clips, in order, and the title card's words.
10 Dec 2026, Dual 0.63: every main feature (the user: "Make a new sizzle, making sure all main features are covered"), the app's
own first, then the Link screen. Each clip: its number, the function in duo_film.py that films it, the words in the band."""
APP = 'Shantae Dual'
SUBTITLE = 'a second screen for Sequin Land'
REEL = [('01', 'wide', 'WIDE VIEW, on and off'),
        ('02', 'follow', 'A map that follows you'),
        ('03', 'states', 'Save states, with pictures'),
        ('04', 'launch', 'Pick up where you left off'),
        ('05', 'tour', 'A tour of every button'),
        ('06', 'fast', 'Fast-forward at a tap'),
        ('07', 'sizes', 'Three sizes, easy to tap'),
        ('08', 'onescreen', 'Two screens, or one'),
        ('09', 'items', "What's left to collect"),
        ('10', 'doors', 'Every door and way out'),
        ('11', 'dusk', 'Dusk falls on both screens'),
        ('12', 'caravan', 'Where the caravan is tonight'),
        ('13', 'boss', 'Every boss has a bar'),
        ('14', 'equip', 'Tap an item to equip it'),
        ('15', 'gear', 'Her gear, as you buy it'),
        ('16', 'dances', 'Every dance on Select'),
        ('17', 'auto', 'Tap a dance, she dances it'),
        ('18', 'meet', 'Meet them, light them up'),
        ('19', 'hints', 'Hints for the missing ones'),
        ('20', 'story', 'A hint for the next step'),
        ('21', 'ra', 'RetroAchievements, built in'),      # added once the user saved the set's RetroAchievements page (duo_ra.py)
        ('22', 'ending', 'Sign your ending')]
TITLES = {k: t for k, f, t in REEL}
FUNCS = {k: f for k, f, t in REEL}
EXTRA = {}                                                 # clips made on their own, outside the reel (none this time)
