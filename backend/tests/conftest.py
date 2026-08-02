import os

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://studybuddy:studybuddy@localhost:55432/studybuddy_test",
)
os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ.setdefault("OPENAI_API_KEY", "test-key")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import SessionLocal, engine, init_db
from app.deps import get_db
from app.main import app
from app.models import Base

EMBED_DIMENSIONS = 1536


@pytest.fixture(scope="session", autouse=True)
def _schema():
    init_db()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture(autouse=True)
def clean_tables():
    """Truncate between tests so each one starts from an empty database."""
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE users, documents, chunks, cards, quiz_attempts, "
                "chat_messages, study_plans, token_usage, signup_attempts "
                "RESTART IDENTITY CASCADE"
            )
        )
    yield


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def stub_embeddings(monkeypatch):
    """Deterministic fake embeddings so tests never call OpenAI.

    Each vector is derived from the text so that similar strings land near each
    other, which is enough to exercise ordering by cosine distance.
    """

    class FakeEmbeddings:
        def embed_documents(self, texts):
            return [self._vector(text) for text in texts]

        def embed_query(self, text):
            return self._vector(text)

        @staticmethod
        def _vector(text):
            vector = [0.0] * EMBED_DIMENSIONS
            for word in text.lower().split():
                vector[hash(word) % EMBED_DIMENSIONS] += 1.0
            norm = sum(value * value for value in vector) ** 0.5
            if norm == 0:
                vector[0] = 1.0
                return vector
            return [value / norm for value in vector]

    fake = FakeEmbeddings()
    for module in ("app.services.ingest", "app.services.rag"):
        monkeypatch.setattr(f"{module}.get_embeddings", lambda: fake)
    return fake


class FakeResponse:
    def __init__(self, content, tokens=120):
        self.content = content
        self.usage_metadata = {"total_tokens": tokens}


@pytest.fixture
def stub_chat(monkeypatch):
    """Install a canned model reply. Returns a setter used by each test."""

    state = {"content": "", "tokens": 120, "calls": []}

    class FakeChatModel:
        def invoke(self, messages):
            state["calls"].append(messages)
            return FakeResponse(state["content"], state["tokens"])

    fake = FakeChatModel()
    for module in ("app.services.rag", "app.services.generate", "app.services.llm"):
        try:
            monkeypatch.setattr(f"{module}.get_chat_model", lambda temperature=0.3: fake)
        except AttributeError:
            pass

    def set_reply(content, tokens=120):
        state["content"] = content
        state["tokens"] = tokens

    set_reply.state = state
    return set_reply


@pytest.fixture
def auth_headers(client):
    """Register a user and return Authorization headers for them."""

    def _register(email="student@example.com", password="correct-horse-1"):
        response = client.post(
            "/api/auth/signup", json={"email": email, "password": password}
        )
        assert response.status_code == 201, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _register


@pytest.fixture
def document(client, auth_headers, stub_embeddings):
    """A ready-to-query document owned by the default user."""
    headers = auth_headers()
    content = "\n\n".join(
        [
            "Photosynthesis converts light energy into chemical energy stored in sugars. "
            "It happens in two linked stages, the light-dependent reactions and the "
            "light-independent reactions, which together take carbon dioxide and water "
            "and produce glucose and oxygen. The overall process underpins almost every "
            "food chain on the planet, because it is the primary route by which energy "
            "from sunlight enters the biosphere in a form other organisms can use. "
            "Understanding the balance of inputs and outputs is the foundation for "
            "everything that follows in this chapter, and is worth committing to memory "
            "before moving on to the individual stages in detail.",
            "Chlorophyll is the pigment that absorbs light in the thylakoid membrane. "
            "It absorbs most strongly in the blue and red parts of the spectrum while "
            "reflecting green, which is why leaves appear green to the eye. Accessory "
            "pigments such as carotenoids broaden the range of wavelengths that can be "
            "captured and also protect the reaction centre from damage caused by excess "
            "light energy. The pigments sit in organised antenna complexes that funnel "
            "absorbed energy toward a single reaction centre, an arrangement that makes "
            "light capture far more efficient than isolated molecules could achieve.",
            "The Calvin cycle fixes carbon dioxide into glucose using ATP and NADPH "
            "produced by the light reactions. The enzyme rubisco attaches carbon dioxide "
            "to a five-carbon sugar, and the resulting molecules are reduced and "
            "rearranged across a series of steps until one three-carbon sugar leaves the "
            "cycle and the starting compound is regenerated. Because rubisco is slow and "
            "can also react with oxygen, this stage is often the rate-limiting step of "
            "the whole process, which is why it receives so much attention in both "
            "agricultural research and exam questions on plant metabolism.",
            "Cellular respiration releases energy from glucose inside mitochondria and "
            "is in many ways the mirror image of photosynthesis. Glycolysis splits "
            "glucose in the cytoplasm, the citric acid cycle strips further electrons in "
            "the mitochondrial matrix, and the electron transport chain uses those "
            "electrons to drive the synthesis of ATP. Comparing the two processes side "
            "by side is a reliable way to check your understanding, since the inputs of "
            "one are broadly the outputs of the other and the same electron carriers "
            "appear in both under different names.",
        ]
    )
    response = client.post(
        "/api/documents",
        files={"file": ("biology.txt", content.encode(), "text/plain")},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json(), headers
