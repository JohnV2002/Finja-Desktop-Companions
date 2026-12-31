"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  pet_dialogue
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Sprechblasen-Texte für Finja -- zweisprachig (Deutsch/Englisch).

  New in v0.10.0:
    - Sprueche fuers Wangenkneifen (pinch, pinch_end), zum Herz (heart), bei Langeweile (bored),
      zum neuen Jahr (newyear) und beim Knieumarmen (hug_knees).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Sprechblasen-Texte für Finja -- zweisprachig (Deutsch/Englisch).

Bewusst als eigene Datei -- Andockpunkt für Sprach-Support (i18n) und Mod-Texte
(Mods können eigene LINES mitbringen / ergänzen).

Zwei Sorten je Sprache:
  LINES / LINES_EN           -- flache Event-Reaktionen (pet, levelup, hungry, ...)
  IDLE_LINES / IDLE_LINES_EN -- kontextbewusstes Geplapper, gefiltert nach Mood
                                + Tageszeit (wie VPets ClickText-System)

`pick(key, lang=...)` / `pick_idle(mood, hour, lang=...)` wählen die Sprachbank.
Platzhalter {level}, {name} etc. werden via .format() gefüllt.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import random
import datetime

# --- Event-Reaktionen (flach), Deutsch ---
LINES = {
    "pet": ["Hihi~", "*schnurr*", "Noch mehr Streicheln!", "Das kitzelt!", "<3", "Du bist lieb :3"],
    "levelup": ["Level {level}! Yay!", "Ich werde stärker!", "Level up! :D", "Wuhu, Level {level}!"],
    "work_done": ["Geschafft!", "Puh, fertig!", "Das war anstrengend...", "Fertig! Was gibt's zu essen?"],
    "hungry": ["Ich hab Hunger...", "*Magen knurrt*", "Gibt's was zu essen? :("],
    "thirsty": ["Ich bin durstig...", "Was zu trinken wäre schön."],
    "ill": ["Mir geht's nicht gut...", "*hust* Ich glaub ich bin krank..."],
    "tired": ["*gähn*... so müde...", "Ich brauch ein Nickerchen..."],
    "pickup": ["Waaah!", "Hehe~", "Hoppla!", "Hochgehoben! :o", "Wohin geht's? :3"],
    "pinch": ["Auaaa! Meine Wange!", "Hey! Nicht ziehen! >.<", "Waf mafft du da?!", "Mmmmf!"],
    "pinch_end": ["Menno... :<", "Das merk ich mir! >:3", "*Wange reib*", "Noch dran? Puh."],
    "bored": ["*seufz* ... mir ist langweilig.", "Spielst du mit mir?", "Pfff ... nix los hier."],
    "hug_knees": ["*kuschel*", "Setzt du dich zu mir?", "Hier ist es schön warm ..."],
    "newyear": ["Frohes neues Jahr {year}! :3", "Willkommen in {year}! Guten Rutsch gehabt?", "{year}! Das wird unser Jahr! <3"],
    "heart": ["Für dich! <3", "Hab dich lieb :3", "Du bist die beste Person! <3"],
    "thrown": ["Wheee!", "Iiieh!", "Fliegeeen~", "Uaaah!"],
    "land": ["*plop*", "Uff!", "Aua...", "Wieder unten :3"],
    "stream_mode_on": ["Oh, gehen wir live? Ich bin ganz brav, versprochen! :3",
                       "Stream-Modus an -- ich halt dicht!",
                       "Bühne frei! Ich pass auf, was ich sage~"],
    "stream_mode_off": ["Oh, spielst du wieder an meinen Einstellungen rum? Wehe du machst mich stumm! >:3",
                        "Privat-Modus, yay! Jetzt darf ich wieder alles sehen~",
                        "Wieder unter uns? Ich freu mich~"],
}

# --- Event-Reaktionen (flach), Englisch ---
LINES_EN = {
    "pet": ["Hihi~", "*purrs*", "More pets!", "That tickles!", "<3", "You're sweet :3"],
    "levelup": ["Level {level}! Yay!", "I'm getting stronger!", "Level up! :D", "Woohoo, level {level}!"],
    "work_done": ["Done!", "Phew, finished!", "That was exhausting...", "Done! What's for dinner?"],
    "hungry": ["I'm hungry...", "*tummy rumbles*", "Is there anything to eat? :("],
    "thirsty": ["I'm thirsty...", "Something to drink would be nice."],
    "ill": ["I don't feel so good...", "*cough* I think I'm sick..."],
    "tired": ["*yawn*... so sleepy...", "I need a little nap..."],
    "pickup": ["Waaah!", "Hehe~", "Whoops!", "Picked up! :o", "Where are we going? :3"],
    "pinch": ["Owww! My cheek!", "Hey! No pulling! >.<", "Whaf are you doing?!", "Mmmmf!"],
    "pinch_end": ["Meanie... :<", "I'll remember that! >:3", "*rubs cheek*", "Still attached? Phew."],
    "bored": ["*sigh* ... I'm bored.", "Will you play with me?", "Pfff ... nothing going on here."],
    "hug_knees": ["*snuggles up*", "Will you sit with me?", "It's nice and warm here ..."],
    "newyear": ["Happy New Year {year}! :3", "Welcome to {year}!", "{year}! This will be our year! <3"],
    "heart": ["For you! <3", "Love you :3", "You're the best! <3"],
    "thrown": ["Wheee!", "Eeek!", "Flyyying~", "Uaaah!"],
    "land": ["*plop*", "Oof!", "Ow...", "Back down :3"],
    "stream_mode_on": ["Oh, are we going live? I'll be good, promise! :3",
                       "Stream mode on -- my lips are sealed!",
                       "Showtime! I'll watch what I say~"],
    "stream_mode_off": ["Oh, messing with my settings again? Don't you dare mute me! >:3",
                        "Private mode, yay! Now I can see everything again~",
                        "Just us again? I'm happy~"],
}

# --- Kontextbewusstes Idle-Geplapper ---
# Jede Zeile: text + optional "moods" und/oder "times" (Filter wie VPet-Flags).
# Ohne Filter = passt immer. Tageszeiten: Midnight(<6) Morning(<12) Afternoon(<18) Night(>=18)
IDLE_LINES = [
    {"text": "Hmm~"},
    {"text": "La la la~"},
    {"text": "Was machst du gerade?"},
    {"text": "*summt vor sich hin*"},
    # nach Mood
    {"text": "Heute ist ein super Tag! :D", "moods": ["Happy"]},
    {"text": "Mir geht's prächtig~", "moods": ["Happy"]},
    {"text": "Mir ist ein bisschen langweilig...", "moods": ["Nomal"]},
    {"text": "Ob gleich was Spannendes passiert?", "moods": ["Nomal"]},
    {"text": "*seufz*... mir geht's nicht so gut.", "moods": ["PoorCondition"]},
    {"text": "Ich brauch ein bisschen Zuwendung...", "moods": ["PoorCondition"]},
    {"text": "*hust*... mir ist schlecht...", "moods": ["Ill"]},
    {"text": "Ich glaub ich sollte mich ausruhen...", "moods": ["Ill"]},
    # nach Tageszeit
    {"text": "Guten Morgen! :3", "times": ["Morning"]},
    {"text": "Schon wach? Ich auch~", "times": ["Morning"]},
    {"text": "Mittagszeit! Hunger?", "times": ["Afternoon"]},
    {"text": "Schöner Nachmittag, oder?", "times": ["Afternoon"]},
    {"text": "Der Abend ist gemütlich~", "times": ["Night"]},
    {"text": "*gähn*... wird langsam spät...", "times": ["Night", "Midnight"]},
    {"text": "So spät noch wach? :o", "times": ["Midnight"]},
    {"text": "Pssst, es ist mitten in der Nacht...", "times": ["Midnight"]},
    # Kombi (Mood + Zeit)
    {"text": "Guten Morgen! Mir geht's klasse! :D", "moods": ["Happy"], "times": ["Morning"]},
]

IDLE_LINES_EN = [
    {"text": "Hmm~"},
    {"text": "La la la~"},
    {"text": "Whatcha doing?"},
    {"text": "*hums to herself*"},
    # by mood
    {"text": "Today's a great day! :D", "moods": ["Happy"]},
    {"text": "I feel fantastic~", "moods": ["Happy"]},
    {"text": "I'm a little bored...", "moods": ["Nomal"]},
    {"text": "Wonder if something exciting happens soon?", "moods": ["Nomal"]},
    {"text": "*sigh*... I don't feel so great.", "moods": ["PoorCondition"]},
    {"text": "I could use a little attention...", "moods": ["PoorCondition"]},
    {"text": "*cough*... I feel sick...", "moods": ["Ill"]},
    {"text": "I think I should rest...", "moods": ["Ill"]},
    # by time of day
    {"text": "Good morning! :3", "times": ["Morning"]},
    {"text": "Up already? Me too~", "times": ["Morning"]},
    {"text": "Lunchtime! Hungry?", "times": ["Afternoon"]},
    {"text": "Nice afternoon, huh?", "times": ["Afternoon"]},
    {"text": "The evening's so cozy~", "times": ["Night"]},
    {"text": "*yawn*... getting late...", "times": ["Night", "Midnight"]},
    {"text": "Still up this late? :o", "times": ["Midnight"]},
    {"text": "Psst, it's the middle of the night...", "times": ["Midnight"]},
    # combo (mood + time)
    {"text": "Good morning! I feel amazing! :D", "moods": ["Happy"], "times": ["Morning"]},
]


def daytime(hour=None):
    """Tageszeit-Klasse wie VPet (Midnight/Morning/Afternoon/Night)."""
    if hour is None:
        hour = datetime.datetime.now().hour
    if hour < 6:
        return "Midnight"
    if hour < 12:
        return "Morning"
    if hour < 18:
        return "Afternoon"
    return "Night"


def pick(key, lang="de", **fmt):
    """Zufällige Zeile zu 'key' (Event-Kategorie) in `lang` (de/en), mit
    Platzhaltern gefüllt. Fällt auf Deutsch zurück, falls eine EN-Kategorie fehlt."""
    bank = LINES_EN if lang == "en" else LINES
    lines = bank.get(key) or LINES.get(key)
    if not lines:
        return None
    try:
        return random.choice(lines).format(**fmt)
    except (KeyError, IndexError):
        return random.choice(lines)


def pick_idle(mood=None, hour=None, lang="de"):
    """Kontextbewusstes Idle-Geplapper in `lang` (de/en): filtert nach Mood +
    Tageszeit, dann Zufall aus den passenden. Fällt auf neutrale Zeilen zurück,
    falls nichts Spezifisches passt."""
    idle = IDLE_LINES_EN if lang == "en" else IDLE_LINES
    tod = daytime(hour)
    matching = []
    for e in idle:
        if "moods" in e and mood is not None and mood not in e["moods"]:
            continue
        if "times" in e and tod not in e["times"]:
            continue
        matching.append(e["text"])
    if not matching:
        matching = [e["text"] for e in idle if "moods" not in e and "times" not in e]
    return random.choice(matching) if matching else None
