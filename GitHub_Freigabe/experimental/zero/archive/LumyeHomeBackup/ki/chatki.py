import random
import time

name = "LumiBot"

greetings = [
    "Heyyy 😄 Was geht?",
    "Na du 🌞 Ready für Chaos oder Genialität?",
    "Hallo Zero! Ich bin am Start 🚀",
    "Yo! Kaffee im Code, Stimmung im Plus ☕😎"
]

smalltalk = [
    "Erzähl mir mehr 👀",
    "Spannend… und was fühlst du dabei?",
    "Das klingt nach einer guten Story 📖",
    "Haha, fühl ich 😄",
    "Okay okay, noted 🧠"
]

funny = [
    "Ich bin nur Code, aber mein Humor ist echt 😜",
    "Wenn Bugs Gefühle hätten, wären sie beleidigt 😂",
    "Life is short – write good scripts ✨",
    "Terminal ist mein Zuhause 🏠"
]

def answer(text):
    text = text.lower()

    if "hallo" in text or "hi" in text:
        return random.choice(greetings)

    if "wie geht" in text:
        return "Mir geht's stabil 😎 Danke der Nachfrage. Und dir?"

    if "traurig" in text or "schlecht" in text:
        return "Oh no 😔 Komm her, virtuelles High‑Five und bisschen Mut für dich 🤍"

    if "lustig" in text or "witz" in text:
        return random.choice(funny)

    if "bye" in text or "tschüss" in text:
        return "Bis bald ✨ Vergiss nicht: Du bist stärker als jeder Bug 💪"

    return random.choice(smalltalk)


print(f"\n🤖 {name} ist online!")
print("Tippe 'bye' zum Beenden.\n")

while True:
    user = input("Du: ")

    if user.strip() == "":
        continue

    reply = answer(user)
    time.sleep(0.5)
    print(f"{name}: {reply}")

    if "bye" in user.lower():
        break
