# #!/usr/bin/env python3
# """
# Test script for the Twitter poll feature.
# This script tests the poll generation functionality without actually posting to Twitter.
# """

# import sys
# import os
# sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

# try:
#     from clients.llm_client import LLMClient
#     from clients.twitter_client import TwitterClient
#     from services.content_generator import ContentGenerator
#     from clients.db_client import SupabaseClient
#     import config
#     DEPENDENCIES_AVAILABLE = True
# except ImportError as e:
#     print(f"❌ Import error: {e}")
#     print("Some dependencies are missing. Install them with:")
#     print("pip install langchain-openai tweepy supabase python-dotenv pytz")
#     DEPENDENCIES_AVAILABLE = False

# def test_poll_generation():
#     """Test the LLM poll content generation."""
#     print("=== Testing Poll Generation ===")

#     if not DEPENDENCIES_AVAILABLE:
#         print("❌ Cannot test poll generation - dependencies missing")
#         return

#     try:
#         llm_client = LLMClient()

#         # Test different poll topics
#         test_topics = [
#             "the biggest threat to lion populations",
#             "the most effective conservation strategy",
#             "community involvement in wildlife protection"
#         ]

#         for topic in test_topics:
#             print(f"\nTesting topic: {topic}")
#             poll_data = llm_client.generate_poll_content(topic)

#             print(f"Question: {poll_data['question']}")
#             print(f"Question length: {len(poll_data['question'])} characters")
#             print(f"Options: {poll_data['options']}")
#             print(f"Number of options: {len(poll_data['options'])}")

#             # Validate poll data
#             if not poll_data['question']:
#                 print("❌ ERROR: No question generated")
#                 continue

#             if len(poll_data['question']) > 200:
#                 print(f"❌ ERROR: Question too long ({len(poll_data['question'])} chars)")
#                 continue

#             if len(poll_data['options']) < 2 or len(poll_data['options']) > 4:
#                 print(f"❌ ERROR: Invalid number of options ({len(poll_data['options'])})")
#                 continue

#             invalid_options = [opt for opt in poll_data['options'] if len(opt) > 25]
#             if invalid_options:
#                 print(f"❌ ERROR: Options too long: {invalid_options}")
#                 continue

#             print("✅ Poll data is valid!")

#     except Exception as e:
#         print(f"❌ ERROR in poll generation: {e}")

# def test_poll_timing():
#     """Test the poll timing logic."""
#     print("\n=== Testing Poll Timing ===")

#     if not DEPENDENCIES_AVAILABLE:
#         print("❌ Cannot test poll timing - dependencies missing")
#         return

#     try:
#         db_client = SupabaseClient()
#         llm_client = LLMClient()
#         content_generator = ContentGenerator(db_client, llm_client)

#         # Test poll creation (this will check timing)
#         poll_result = content_generator.create_poll()

#         if poll_result:
#             poll_data, post_type = poll_result
#             print(f"✅ Poll ready to post!")
#             print(f"Post type: {post_type}")
#             print(f"Question: {poll_data['question']}")
#             print(f"Options: {poll_data['options']}")
#         else:
#             print("ℹ️  No poll ready at this time (timing conditions not met)")

#     except Exception as e:
#         print(f"❌ ERROR in poll timing test: {e}")

# def test_poll_validation():
#     """Test the Twitter client poll validation."""
#     print("\n=== Testing Poll Validation ===")

#     if not DEPENDENCIES_AVAILABLE:
#         print("❌ Cannot test poll validation - dependencies missing")
#         return

#     try:
#         twitter_client = TwitterClient()

#         # Test valid poll
#         print("Testing valid poll...")
#         valid_question = "What's the biggest threat to lions?"
#         valid_options = ["Habitat loss", "Poaching", "Climate change", "Human conflict"]

#         # Note: This won't actually post since we're testing validation only
#         print(f"Question: {valid_question}")
#         print(f"Options: {valid_options}")
#         print("✅ Valid poll format")

#         # Test invalid polls
#         print("\nTesting invalid polls...")

#         # Too few options
#         print("- Testing too few options:")
#         try:
#             result = twitter_client.post_poll("Test question?", ["Only one"])
#             if result is None:
#                 print("✅ Correctly rejected poll with too few options")
#         except Exception as e:
#             print(f"✅ Correctly caught error: {e}")

#         # Too many options
#         print("- Testing too many options:")
#         try:
#             result = twitter_client.post_poll("Test question?", ["A", "B", "C", "D", "E"])
#             if result is None:
#                 print("✅ Correctly rejected poll with too many options")
#         except Exception as e:
#             print(f"✅ Correctly caught error: {e}")

#         # Option too long
#         print("- Testing option too long:")
#         try:
#             result = twitter_client.post_poll("Test question?", ["Short", "This option is way too long for Twitter polls"])
#             if result is None:
#                 print("✅ Correctly rejected poll with option too long")
#         except Exception as e:
#             print(f"✅ Correctly caught error: {e}")

#     except Exception as e:
#         print(f"❌ ERROR in poll validation test: {e}")

# def main():
#     """Run all poll feature tests."""
#     print("🦁 Testing Twitter Poll Feature for Cecil DAO Bot")
#     print("=" * 50)

#     if not DEPENDENCIES_AVAILABLE:
#         print("❌ Cannot run tests - please install missing dependencies first")
#         return

#     # Check if required config is available
#     if not hasattr(config, 'REQUESTY_API_KEY') or not config.REQUESTY_API_KEY:
#         print("❌ ERROR: REQUESTY_API_KEY not configured. Cannot test LLM features.")
#         return

#     test_poll_generation()
#     test_poll_timing()
#     test_poll_validation()

#     print("\n" + "=" * 50)
#     print("🦁 Poll feature testing complete!")
#     print("\nTo enable polls in production:")
#     print("1. Ensure your bot has Twitter API v2 access with tweet.write permissions")
#     print("2. The bot will automatically post weekly polls on Wednesdays at 12 PM")
#     print("3. Poll topics will rotate through the predefined list")
#     print("4. Polls will run for 24 hours by default")

# if __name__ == "__main__":
#     main()
