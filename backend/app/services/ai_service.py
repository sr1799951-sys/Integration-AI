from ai_engine import KavachEngine


class AIService:
    def __init__(self):
        self.engine = KavachEngine()

    def analyze(self, complaints, transactions):
        result = self.engine.analyze(
            complaints=complaints,
            transactions=transactions,
        )

        return result


ai_service = AIService()