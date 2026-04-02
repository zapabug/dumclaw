"""Tests for skill_retriever module."""

import pytest

from dumclaw.runtime.skill_retriever import SkillRetriever, cosine_similarity


class TestCosineSimilarity:
    def test_identical_vectors(self):
        a = [1.0, 0.0, 0.0]
        b = [1.0, 0.0, 0.0]
        assert cosine_similarity(a, b) == pytest.approx(1.0)

    def test_orthogonal_vectors(self):
        a = [1.0, 0.0, 0.0]
        b = [0.0, 1.0, 0.0]
        assert cosine_similarity(a, b) == pytest.approx(0.0)

    def test_opposite_vectors(self):
        a = [1.0, 0.0]
        b = [-1.0, 0.0]
        assert cosine_similarity(a, b) == pytest.approx(-1.0)

    def test_zero_vector(self):
        a = [0.0, 0.0]
        b = [1.0, 0.0]
        assert cosine_similarity(a, b) == 0.0


class TestSkillRetriever:
    def setup_method(self):
        self.retriever = SkillRetriever()

    def test_get_all_skills(self):
        skills = self.retriever.get_all_skills()
        assert len(skills) == 3
        assert all("name" in s for s in skills)
        assert all("description" in s for s in skills)

    def test_list_request_returns_all(self):
        messages = [
            "list all skills",
            "what can you do",
            "show me skills",
            "show skills",
        ]
        for msg in messages:
            skills = self.retriever.get_skills(msg)
            assert len(skills) == 3
            assert all("description" in s for s in skills)

    def test_dm_keywords(self):
        messages = ["send dm to alice", "send a message", "dm contact"]
        for msg in messages:
            skills = self.retriever.get_skill_names(msg)
            assert "dm" in skills

    def test_post_keywords(self):
        messages = ["post a note", "publish something", "public post"]
        for msg in messages:
            skills = self.retriever.get_skill_names(msg)
            assert "post" in skills

    def test_reply_keywords(self):
        messages = ["reply to them", "respond back", "answer the dm"]
        for msg in messages:
            skills = self.retriever.get_skill_names(msg)
            assert "reply" in skills

    def test_get_system_hint_format(self):
        hint = self.retriever.get_system_hint("send dm")
        assert "Available actions:" in hint
        assert '"dm"' in hint

    def test_get_system_hint_list_shows_descriptions(self):
        hint = self.retriever.get_system_hint("list all skills")
        assert "Available actions:" in hint
        assert "send encrypted message" in hint

    def test_skill_names_returns_list_of_strings(self):
        names = self.retriever.get_skill_names("send dm")
        assert isinstance(names, list)
        assert all(isinstance(n, str) for n in names)
