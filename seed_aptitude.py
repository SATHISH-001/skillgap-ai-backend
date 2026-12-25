"""Run once to add starter question sets to Firestore: python seed_aptitude.py"""
from app.services.quiz_service import db


def q(text, options, answer, why):
    return {"q": text, "options": options, "answer": answer, "explanation": why}


SETS = {
    "percentages": ("Quantitative", "Percentages", [
        q("What is 20% of 250?", ["25", "40", "50", "60"], 2, "250 x 0.20 = 50"),
        q("30 is what percent of 120?", ["20%", "25%", "30%", "40%"], 1, "30 / 120 = 25%"),
        q("80 raised by 15% is?", ["92", "95", "90", "88"], 0, "80 x 1.15 = 92")]),
    "ratios": ("Quantitative", "Ratios", [
        q("Split 60 in the ratio 2:3. The larger part is?", ["24", "30", "36", "40"], 2, "60 x 3/5 = 36"),
        q("If a:b = 1:2 and b = 10, what is a?", ["2", "5", "10", "20"], 1, "a is half of b"),
        q("Simplify 18:24.", ["2:3", "3:4", "4:5", "6:7"], 1, "Divide both by 6")]),
    "series": ("Logical reasoning", "Number series", [
        q("2, 6, 12, 20, ?", ["28", "30", "32", "24"], 1, "Differences are 4, 6, 8, 10"),
        q("3, 9, 27, ?", ["54", "72", "81", "90"], 2, "Each term is multiplied by 3")]),
    "synonyms": ("Verbal ability", "Synonyms", [
        q("Synonym of 'abundant'?", ["Scarce", "Plentiful", "Tiny", "Late"], 1, "Abundant means plentiful"),
        q("Synonym of 'rapid'?", ["Quick", "Calm", "Heavy", "Dull"], 0, "Rapid means quick")]),
}

if __name__ == "__main__":
    client = db()
    for sid, (category, topic, questions) in SETS.items():
        client.collection("practice_sets").document(sid).set(
            {"category": category, "topic": topic, "minutes": 10, "questions": questions})
    print(f"Added {len(SETS)} sets")
