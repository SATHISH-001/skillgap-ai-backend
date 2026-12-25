from app.services import quiz_service as quiz


def test_accuracy_counts_unanswered():
    a = {"questions": [{"answer": 0}] * 10, "answers": {**{str(i): 0 for i in range(8)}, "8": 1}}
    assert quiz._grade(a) == {"correct": 8, "incorrect": 1, "unanswered": 1, "accuracy": 80}


def test_key_hidden_until_submitted():
    a = {"topic": "t", "questions": [{"q": "q", "options": ["a"], "answer": 0, "explanation": "e"}],
         "answers": {}, "deadline": 0, "result": None}
    assert "answer" not in quiz._view("x", a)["questions"][0]
