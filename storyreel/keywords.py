"""Spoken word -> stock-footage search. When the narrator says 'boat' the picture cuts to a boat."""
import re

KEYS = {
    # sea and ships
    "sea": "ocean waves", "ocean": "ocean waves", "wave": "big ocean waves crashing", "waves": "big ocean waves crashing",
    "boat": "small boat on sea", "boats": "small boat on sea", "rowboat": "rowing boat on sea", "rowed": "rowing boat on sea",
    "row": "rowing boat on sea", "rowing": "rowing boat on sea", "ship": "old sailing ship", "ships": "old sailing ship",
    "vessel": "old sailing ship", "sailors": "sailors on ship deck", "sailor": "sailors on ship deck", "crew": "sailors on ship deck",
    "captain": "ship captain at helm", "lifeboat": "lifeboat on sea", "sails": "ship sails in wind", "sail": "ship sails in wind",
    "deck": "ship deck", "atlantic": "atlantic ocean waves", "pirates": "pirate ship", "sinking": "sinking ship",
    "lighthouse": "lighthouse at night", "keepers": "lighthouse keeper", "keeper": "lighthouse keeper",
    "rock": "waves hitting rocks", "rocks": "waves hitting rocks", "cliff": "cliff above sea", "landing": "waves hitting rocks",
    "storm": "storm clouds lightning", "lightning": "lightning storm", "fog": "thick fog", "mist": "thick fog",
    "water": "water ripples", "dawn": "sunrise over ocean", "sunrise": "sunrise over ocean",
    # rooms and objects
    "door": "old wooden door opening", "doors": "old wooden door opening", "beds": "empty bed dark room", "bed": "empty bed dark room",
    "coat": "coat hanging", "coats": "coat hanging", "lamp": "oil lamp flame", "lamps": "oil lamp flame",
    "clock": "old clock ticking", "table": "empty dining table", "logbook": "old book writing", "log": "old book writing",
    "charts": "old map table", "chart": "old map table", "map": "old map table", "candle": "candle flame dark",
    "empty": "empty room abandoned", "dark": "dark corridor", "letter": "old letter writing", "papers": "old papers desk",
    # people
    "man": "man silhouette", "men": "men silhouette walking", "woman": "woman portrait dark", "women": "woman portrait dark",
    "daughter": "little girl", "girl": "little girl", "child": "little girl", "children": "children playing", "family": "family together",
    "wife": "woman portrait dark", "officer": "military officer", "officers": "military officers", "soldier": "soldier",
    "soldiers": "soldiers marching", "hikers": "hikers in snowy mountains", "hiker": "hikers in snowy mountains",
    "scientists": "scientist walking snow", "survivor": "man silhouette", "authorities": "men in suits",
    "crowd": "crowd of people", "people": "crowd of people", "musicians": "musicians playing",
    "dance": "people dancing", "danced": "people dancing", "dancing": "people dancing", "dancers": "people dancing",
    "danc": "people dancing", "feet": "feet walking", "collapsed": "person collapsing", "exhaustion": "tired exhausted person",
    "died": "candle flame dark", "street": "old european street", "town": "old european town", "streets": "old european street",
    # cold and mountains
    "snow": "snow falling forest", "blizzard": "blizzard snowstorm", "tent": "tent in snow", "footprints": "footprints in snow",
    "mountains": "snowy mountains", "mountain": "snowy mountains", "ural": "snowy mountains", "avalanche": "avalanche snow mountain",
    "wind": "strong wind blowing", "winds": "strong wind blowing", "winter": "snowy forest", "ice": "ice frozen",
    # nature and sky
    "forest": "dark forest", "trees": "trees in forest", "tree": "trees in forest", "siberia": "siberian forest",
    "explosion": "explosion fireball", "exploded": "explosion fireball", "blast": "explosion fireball", "burst": "explosion fireball",
    "fire": "fire flames", "sky": "dramatic sky clouds", "clouds": "dark clouds timelapse", "cloud": "dark clouds timelapse",
    "sunlight": "sun rays through clouds", "sun": "sun rays through clouds", "crater": "huge crater", "asteroid": "meteor in space",
    "meteor": "meteor in space", "comet": "meteor in space", "space": "outer space stars", "night": "night sky stars",
    "glow": "glowing sky night", "light": "light beam night",
    # military and tech
    "missile": "rocket launch", "missiles": "rocket launch", "rocket": "rocket launch", "nuclear": "nuclear explosion",
    "war": "war smoke", "alarm": "red alarm light flashing", "screen": "computer screen glowing", "computer": "old computer screen",
    "radar": "radar screen", "submarine": "submarine underwater", "torpedo": "torpedo underwater", "periscope": "submarine periscope",
    "charges": "underwater explosion", "depth": "underwater explosion", "heat": "sweating man hot", "surface": "submarine surfacing",
    "surfaced": "submarine surfacing", "command": "military control room", "moscow": "red square moscow", "cuba": "havana cuba",
}

_SUFFIX = ("s", "es", "ing", "ed", "d")


def keyword_query(word):
    w = re.sub(r"[^a-z]", "", word.lower())
    if len(w) < 3:
        return None
    if w in KEYS:
        return KEYS[w]
    for suf in _SUFFIX:
        if w.endswith(suf) and w[: -len(suf)] in KEYS:
            return KEYS[w[: -len(suf)]]
    return None
