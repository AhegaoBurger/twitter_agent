# Human-in-the-Loop Setup Instructions

## Overview
This feature adds a Telegram-based approval system for all tweets before they're posted to X (Twitter). A human reviewer must approve, reject, or provide feedback on generated content through a Telegram bot interface.

## Installation Steps

### 1. Install Required Dependencies

Add to your `requirements.txt` or `pyproject.toml`:
```bash
python-telegram-bot>=20.0
```

Install the package:
```bash
pip install python-telegram-bot
```

### 2. Create a Telegram Bot

1. Open Telegram and search for `@BotFather`
2. Start a conversation and send `/newbot`
3. Follow the prompts:
   - Choose a name for your bot (e.g., "Cecil DAO Approval Bot")
   - Choose a username (must end in 'bot', e.g., "cecil_dao_approval_bot")
4. BotFather will give you a token like: `1234567890:ABCdefGHIjklMNOpqrsTUVwxyz`
5. Save this token - you'll need it for the `.env` file

### 3. Get Your Telegram User ID

1. Open Telegram and search for `@userinfobot`
2. Start a conversation with it
3. It will reply with your user information including your ID
4. Save this ID number (e.g., `123456789`)

### 4. Configure Environment Variables

Update your `.env` file with the new variables:
```bash
# Human Approval Settings
HUMAN_APPROVAL_ENABLED=true
TELEGRAM_BOT_TOKEN=your_bot_token_from_botfather
TELEGRAM_APPROVED_USER_IDS=your_user_id_here
APPROVAL_TIMEOUT_MINUTES=30
APPROVAL_RETRY_ON_FEEDBACK=true
MAX_APPROVAL_RETRIES=2
```

### 5. Add New Files to Your Project

Create the following files in your project:
- `src/clients/telegram_client.py` (from artifact 1)
- `src/services/approval_service.py` (from artifact 2)

### 6. Update Existing Files

#### Update `src/config/settings.py`:
Add the configuration section from artifact 3 to your existing settings file.

#### Update `src/bot.py`:
Replace your existing bot.py with the modified version from artifact 4, or carefully merge the changes.

### 7. Test the Setup

1. Start your bot:
```bash
python src/main.py
```

2. Open Telegram and start a chat with your bot (search for the username you created)

3. Send `/start` to initialize the conversation

4. The bot should respond with a welcome message if your user ID is approved

## Usage

### For Bot Operators

When the bot generates content that needs to be posted:

1. You'll receive a Telegram message with:
   - The tweet content
   - Post type (news, scheduled, poll, thread, etc.)
   - Character count
   - Any associated URLs or images

2. You have three options:
   - ✅ **Approve**: Posts the tweet immediately
   - ❌ **Reject**: Cancels the tweet
   - ✏️ **Request Edit**: Allows you to provide feedback

3. If you choose "Request Edit":
   - Reply with your feedback or suggested changes
   - The bot will regenerate the content
   - You'll receive a new approval request

### Approval Flow

```mermaid
graph TD
    A[Bot Generates Content] --> B[Send to Telegram]
    B --> C{Human Decision}
    C -->|Approve| D[Post to Twitter]
    C -->|Reject| E[Cancel Post]
    C -->|Edit| F[Request Feedback]
    F --> G[Human Provides Feedback]
    G --> H[Regenerate Content]
    H --> B
    C -->|Timeout| I[Skip Post]
```

## Configuration Options

### HUMAN_APPROVAL_ENABLED
- `true`: All tweets require human approval
- `false`: Tweets post automatically (original behavior)

### TELEGRAM_APPROVED_USER_IDS
- Comma-separated list of Telegram user IDs
- Only these users can approve/reject tweets
- Example: `123456789,987654321,555555555`

### APPROVAL_TIMEOUT_MINUTES
- How long to wait for approval before skipping
- Default: 30 minutes
- Recommended: 30-60 for active monitoring, 120+ for less frequent checks

### APPROVAL_RETRY_ON_FEEDBACK
- `true`: Regenerate content when feedback is provided
- `false`: Skip post if feedback is given (no retry)

## Production Considerations

### 1. Adjust Posting Frequency
Since posts now require manual approval, consider:
- Reducing `CYCLE_INTERVAL_MINUTES` to check less frequently
- Setting specific hours for content generation
- Batching approvals during specific times

### 2. Multiple Approvers
Add multiple user IDs to `TELEGRAM_APPROVED_USER_IDS`:
- Any approved user can handle approvals
- First to respond wins
- Good for team coverage

### 3. Timeout Strategy
Set `APPROVAL_TIMEOUT_MINUTES` based on your availability:
- Short (15-30 min): For active monitoring periods
- Medium (60-120 min): For regular business hours
- Long (240+ min): For overnight/weekend posts

### 4. Monitoring
The bot logs all approval decisions:
- Approved posts
- Rejected posts
- Timeout events
- Feedback received

Check logs regularly:
```bash
tail -f bot.log | grep -E "approval|Approval"
```

## Troubleshooting

### Bot doesn't respond to /start
- Verify your user ID is in `TELEGRAM_APPROVED_USER_IDS`
- Check the bot token is correct
- Ensure the bot is running

### Not receiving approval requests
- Check `HUMAN_APPROVAL_ENABLED=true`
- Verify Telegram bot is running (check logs)
- Ensure your user ID is approved

### Timeouts happening too quickly
- Increase `APPROVAL_TIMEOUT_MINUTES`
- Check system time/timezone settings

### Bot crashes on startup
- Verify all required packages are installed
- Check Telegram bot token is valid
- Ensure all required environment variables are set

## Security Best Practices

1. **Keep bot token secret**: Never commit it to version control
2. **Limit approved users**: Only add trusted team members
3. **Use private chats**: The bot only works in direct messages, not groups
4. **Regular audits**: Review approved user list periodically
5. **Backup approval logs**: Keep records of all approval decisions

## Future Enhancements

Consider these improvements:
- Add approval history database table
- Implement approval analytics dashboard
- Add role-based permissions (viewer vs approver)
- Create approval templates for common responses
- Add image preview in Telegram messages
- Implement approval queuing for batch processing
