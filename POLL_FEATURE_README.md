# Twitter Poll Feature for Cecil DAO Bot

This document explains the interactive Twitter poll feature that has been added to the Cecil DAO bot.

## Overview

The poll feature automatically generates and posts weekly Twitter polls about lion conservation topics to engage the community and gather opinions on important conservation issues.

## How It Works

### Scheduling
- Polls are posted **weekly on Wednesdays at 12 PM** (configurable)
- The system checks if 168 hours (7 days) have passed since the last poll
- Only posts during daytime hours (6 AM - 10 PM) to maximize engagement

### Topic Rotation
The bot rotates through predefined conservation topics:
1. "the biggest threat to lion populations"
2. "the most effective conservation strategy" 
3. "community involvement in wildlife protection"
4. "the role of technology in conservation"
5. "wildlife tourism and conservation balance"

### Poll Generation Process
1. **LLM Generation**: The AI generates a poll question and 2-4 answer options
2. **Validation**: Ensures question is under 200 characters and options are under 25 characters each
3. **Posting**: Uses Twitter API v2 to create the poll
4. **Logging**: Records the poll in the database to prevent duplicates

## Technical Implementation

### Files Modified

#### `src/clients/llm_client.py`
- Added `generate_poll_content(topic)` method
- Generates poll questions and options using structured prompts
- Returns formatted poll data with question and options

#### `src/clients/twitter_client.py`
- Added `post_poll(question, options, duration_minutes)` method
- Validates poll options (2-4 options, max 25 chars each)
- Uses tweepy's `create_tweet` with `poll_options` parameter

#### `src/services/content_generator.py`
- Added `create_poll()` method
- Implements weekly scheduling logic
- Rotates through predefined topics based on week number

#### `src/utils.py`
- Added `is_time_for_weekly_post()` utility function
- Handles weekly scheduling with configurable intervals

#### `src/bot.py`
- Updated `_generate_original_content()` to handle polls
- Prioritizes: News → Polls → Scheduled Posts
- Handles poll-specific posting and logging

### Database Integration
- Polls are logged in the existing `posted_content` table
- Content hash prevents duplicate polls
- Stores poll question and options for tracking

## Configuration

### Environment Variables
No additional environment variables are needed. The feature uses existing Twitter API credentials.

### Customization Options

#### Poll Schedule
Modify the poll timing in `content_generator.py`:
```python
poll_hour = 12  # Change to desired hour (24-hour format)
```

#### Poll Topics
Update the topics list in `content_generator.py`:
```python
poll_topics = [
    "your custom topic 1",
    "your custom topic 2",
    # Add more topics as needed
]
```

#### Poll Duration
Change the default poll duration in `twitter_client.py`:
```python
def post_poll(self, question: str, options: List[str], duration_minutes: int = 1440):
    # 1440 minutes = 24 hours (default)
    # Change to desired duration
```

## Testing

Run the test script to validate poll functionality:

```bash
cd posting
python test_poll_feature.py
```

The test script will:
- Test poll content generation
- Validate poll timing logic
- Check poll format validation
- Simulate posting without actually tweeting

## Requirements

### Twitter API Access
- Twitter API v2 access with `tweet.write` permissions
- Poll creation requires elevated access (not available with essential access)

### API Limits
- Twitter allows 25 polls per 24-hour window
- Bot posts maximum 1 poll per week, well within limits

## Usage Examples

### Sample Generated Poll

**Question:** "What's the most urgent action needed for lion conservation in Zimbabwe? 🦁🇿🇼 #CecilDAO $CECIL"

**Options:**
- Habitat protection
- Anti-poaching efforts  
- Community programs
- Research funding

### Poll Analytics
Polls help gather community insights on:
- Priority conservation areas
- Community preferences
- Engagement patterns
- Educational opportunities

## Troubleshooting

### Common Issues

#### Poll Not Posting
1. Check if 7 days have passed since last poll
2. Verify it's Wednesday at 12 PM in configured timezone
3. Ensure Twitter API credentials have poll permissions

#### Invalid Poll Format
1. Question too long (>200 chars) - LLM will retry
2. Options too long (>25 chars) - Validation will catch
3. Wrong number of options - Must be 2-4 options

#### API Errors
1. Rate limiting - Bot waits automatically
2. Permission errors - Check Twitter API access level
3. Network errors - Bot will retry on next cycle

### Debug Mode
Enable debug logging by uncommenting the test line in `utils.py`:
```python
# return True # <-- ADD THIS LINE FOR TESTING
```

## Future Enhancements

### Possible Improvements
1. **Dynamic Topics**: Generate topics based on current events
2. **Poll Analytics**: Track engagement and results
3. **Follow-up Content**: Create posts discussing poll results
4. **Seasonal Topics**: Adjust topics based on conservation calendar
5. **Multi-language**: Support polls in local languages

### Integration Ideas
1. **DAO Governance**: Use polls for DAO decision input
2. **Educational Series**: Create poll series on specific topics
3. **Fundraising**: Polls about funding priorities
4. **Community Building**: Regular "get to know" community polls

## Maintenance

### Regular Tasks
1. Monitor poll engagement metrics
2. Update topic rotation based on community interest  
3. Adjust timing if engagement patterns change
4. Review and refresh poll topics quarterly

### Monitoring
- Check logs for poll generation errors
- Monitor Twitter API usage
- Track community engagement with polls
- Review duplicate content prevention

## Support

For technical issues or feature requests related to the poll feature, check:
1. Bot logs for error messages
2. Twitter API documentation for poll requirements
3. Test script output for validation issues
4. Database logs for posting history