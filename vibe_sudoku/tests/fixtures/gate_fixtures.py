class FakeOutcome:
    def __init__(self, score=100, steps=50, techniques=None, max_tech_rank=5, xwing_count=0):
        self.score = score
        self.steps = steps
        self.techniques_used = techniques or []
        self.max_tech_rank = max_tech_rank
        self.xwing_count = xwing_count
