"""Tests for skill retriever module."""


from dumclaw.runtime.skill_retriever import SkillRetriever


class TestSkillRetriever:
    """Tests for SkillRetriever."""

    def test_get_skills_dm_request(self):
        """Test DM-related query returns send_dm skill."""
        retriever = SkillRetriever(config=None)
        skills = retriever.get_skills("send a dm to alice")

        skill_names = [s["name"] for s in skills]
        assert "send_dm" in skill_names

    def test_get_skills_post_request(self):
        """Test post-related query returns post_note skill."""
        retriever = SkillRetriever(config=None)
        skills = retriever.get_skills("post a note to nostr")

        skill_names = [s["name"] for s in skills]
        assert "post_note" in skill_names

    def test_get_skills_reply_request(self):
        """Test reply-related query returns reply_dm skill."""
        retriever = SkillRetriever(config=None)
        skills = retriever.get_skills("reply to that message")

        skill_names = [s["name"] for s in skills]
        assert "reply_dm" in skill_names

    def test_get_skills_list_request(self):
        """Test list request returns all skills with descriptions."""
        retriever = SkillRetriever(config=None)
        skills = retriever.get_skills("list all skills")

        # Should return all skills with descriptions
        assert len(skills) == 3
        for skill in skills:
            assert "description" in skill

    def test_get_skill_names(self):
        """Test get_skill_names returns just names."""
        retriever = SkillRetriever(config=None)
        names = retriever.get_skill_names("send a dm")

        assert isinstance(names, list)
        assert "send_dm" in names

    def test_get_all_skills(self):
        """Test get_all_skills returns all with descriptions."""
        retriever = SkillRetriever(config=None)
        skills = retriever.get_all_skills()

        assert len(skills) == 3
        for skill in skills:
            assert "name" in skill
            assert "description" in skill

    def test_get_system_hint_dm(self):
        """Test system hint for DM query."""
        retriever = SkillRetriever(config=None)
        hint = retriever.get_system_hint("send a dm")

        assert "send_dm" in hint
        assert "Available tools" in hint

    def test_get_system_hint_list(self):
        """Test system hint for list request includes descriptions."""
        retriever = SkillRetriever(config=None)
        hint = retriever.get_system_hint("list skills")

        assert "send encrypted DM" in hint
        assert "post public note" in hint

    def test_is_list_request(self):
        """Test list request detection."""
        retriever = SkillRetriever(config=None)

        assert retriever._is_list_request("list all skills")
        assert retriever._is_list_request("what can you do")
        assert retriever._is_list_request("show me skills")
        assert not retriever._is_list_request("send a dm")

    def test_keyword_retrieve(self):
        """Test keyword retrieval."""
        retriever = SkillRetriever(config=None)
        skills = retriever._keyword_retrieve("send dm to bob")

        skill_names = [s["name"] for s in skills]
        assert "send_dm" in skill_names
